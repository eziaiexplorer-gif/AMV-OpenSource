#!/usr/bin/env python3
"""FFmpeg speech-interval editing with continuous, measured pose tracking.

MediaPipe supplies face detections and hand landmarks on every decoded frame;
OpenCV-only mode supplies faces. A transcript selects layouts, never fake poses.
"""

import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "5.1.0"
CUT_STYLES = ("standard", "natural")


def probe_video_file(video_path: Path) -> Dict[str, Any]:
    from media_tools import probe_media
    meta = probe_media(video_path)
    if not meta["video"]:
        raise ValueError(f"Input contains no video stream: {video_path}")
    return meta


def speech_intervals(duration, silence_log, breath_pad=0.08, protected=()):
    """Build the complete complement of silence, including leading/trailing silence."""
    events = re.findall(r"silence_(start|end):\s*([0-9.]+)", silence_log)
    silences, open_start = [], None
    for kind, value in events:
        value = min(duration, max(0.0, float(value)))
        if kind == "start":
            open_start = value
        elif open_start is not None:
            silences.append((open_start, value))
            open_start = None
    if open_start is not None:
        silences.append((open_start, duration))
    return speech_from_silences(duration, silences, breath_pad, protected), len(silences)


def speech_from_silences(duration, silences, breath_pad, protected=()):
    speech, cursor = [], 0.0
    for start, end in silences:
        if start > cursor:
            speech.append((max(0, cursor - breath_pad), min(duration, start + breath_pad)))
        cursor = max(cursor, end)
    if cursor < duration:
        speech.append((max(0, cursor - breath_pad), duration))
    merged = []
    if speech:
        for word in protected:
            start, end = float(word["start"]), float(word["end"])
            if end <= start or start >= duration or end <= 0:
                continue
            # A collapsed ASR interval locates a word without bounding its sound.
            # Preserve the surrounding audio without changing the caption timing.
            pad = max(.22, breath_pad) if end - start < .06 else 0
            speech.append((max(0, start - pad), min(duration, end + pad)))
    for start, end in sorted(speech):
        if end - start < 0.01:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def run_ffmpeg_silence_removal_and_loudnorm(
    input_video: Path, output_video: Path, silence_db: int = -35,
    min_silence_sec: float = 0.35, breath_pad_sec: float = 0.08, protected_words=(), cut_style="standard",
    tone_map="legacy", color_grade="none",
) -> Dict[str, Any]:
    from media_tools import require_media_tools, run_media, probe_media
    import tempfile
    from talking_head_color import color_pipeline
    require_media_tools()
    if cut_style not in CUT_STYLES:
        raise ValueError("Choose a standard or natural talking-head cut.")
    if cut_style == "natural":
        min_silence_sec, breath_pad_sec = .8, .16
    meta = probe_video_file(input_video)
    if not meta["audio"]:
        raise ValueError("Talking-head input needs an audio stream; no speech can be edited from a silent video.")
    detection = run_media([
        "ffmpeg", "-hide_banner", "-nostdin", "-i", str(input_video), "-vn",
        "-af", f"silencedetect=noise={silence_db}dB:d={min_silence_sec}", "-f", "null", "-"
    ])
    segments, silence_count = speech_intervals(meta["duration"], detection.stderr, breath_pad_sec, protected_words)
    if not segments:
        raise ValueError("Input contains only silence; no speech segments remain.")
    quantized = []
    for start, end in segments:
        start = math.floor(start * meta["fps"]) / meta["fps"]
        end = min(meta["duration"], math.ceil(end * meta["fps"]) / meta["fps"])
        if quantized and start <= quantized[-1][1]:
            quantized[-1] = (quantized[-1][0], end)
        else:
            quantized.append((start, end))
    segments = quantized
    output_video.parent.mkdir(parents=True, exist_ok=True)
    transfer = meta["video"].get("color_transfer")
    hdr = transfer in ("arib-std-b67", "smpte2084")
    color_filters, color_report = color_pipeline(transfer, tone_map, color_grade)
    video_label = "plate" if color_filters else "v"
    # A filter script avoids command-line length limits and includes EVERY segment.
    filters, labels, time_map, cursor = [], [], [], 0.0
    for index, (start, end) in enumerate(segments):
        filters.extend([
            f"[0:v]trim=start={start:.9f}:end={end:.9f},setpts=PTS-STARTPTS[v{index}]",
            f"[0:a]atrim=start={start:.9f}:end={end:.9f},asetpts=PTS-STARTPTS[a{index}]",
        ])
        labels.append(f"[v{index}][a{index}]")
        time_map.append({"sourceStart": start, "sourceEnd": end,
                         "outputStart": cursor, "outputEnd": cursor + end - start})
        cursor += end - start
    filters.append("".join(labels) + f"concat=n={len(segments)}:v=1:a=1[{video_label}][rawa]")
    color_tags = []
    if color_filters:
        filters.append("[plate]" + ",".join(color_filters) + "[v]")
    if hdr:
        color_tags = ["-colorspace", "bt709", "-color_primaries", "bt709",
                      "-color_trc", "bt709", "-color_range", "tv"]
    filters.append("[rawa]loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    with tempfile.TemporaryDirectory(prefix="amv-edit-", dir=output_video.parent) as tmp:
        graph = Path(tmp) / "filters.txt"
        graph.write_text(";\n".join(filters), encoding="utf-8")
        encoded = Path(tmp) / "edited.mp4"
        run_media([
            "ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(input_video),
            "-filter_complex_threads", "1", "-filter_complex_script", str(graph),
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-threads", "2",
            "-r", str(meta["fps"]), "-fps_mode", "cfr",
            "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "18", *color_tags,
            "-c:a", "aac", "-b:a", "192k", str(encoded)
        ])
        edited = probe_media(encoded)
        video_frames = int(edited["video"].get("nb_frames") or 0) if edited["video"] else 0
        video_duration = video_frames / edited["fps"] if video_frames else edited["duration"]
        tolerance = max(0.12, 2 / meta["fps"])
        if not edited["video"] or not edited["audio"] or abs(video_duration - cursor) > tolerance:
            raise RuntimeError("Edited output is incomplete or has an unexpected duration.")
        encoded.replace(output_video)
    return {"status": "FFMPEG_EDITED_AND_NORMALIZED", "inputVideo": str(input_video),
            "outputVideo": str(output_video), "silenceIntervalsDetected": silence_count,
            "cutStyle": cut_style, "minimumSilenceSeconds": min_silence_sec, "breathPadSeconds": breath_pad_sec,
            "speechSegmentsKept": segments, "timeMap": time_map,
            "durationSeconds": video_duration, "loudnormTargetLufs": -14.0,
            **color_report}


def extract_clean_hook_keywords(sentence: str) -> Dict[str, str]:
    words = [re.sub(r"[^\w%Rp.,]", "", w) for w in sentence.split() if w]
    words = [w for w in words if w]
    if len(words) <= 3:
        return {"primarySans": " ".join(words).upper(), "italicAccent": ""}
    return {
        "primarySans": " ".join(words[:3]).upper(),
        "italicAccent": " ".join(words[3:5]),
    }


def apply_direction(decision, direction):
    decision["direction"] = direction
    decision["mode"] = {"flow": "TH-EditorialSplit", "phrase": "TH-Roto"}.get(direction["treatment"], "TH-Clean")
    decision["cameraPunchSpring"] = {"scale": direction["scale"], "stiffness": 240, "damping": 20}
    title = " → ".join(direction["labels"])
    decision["aboveHeadHook"] = {"primarySansText": title, "italicAccentText": ""}


def choreograph_talking_head_modes(
    transcript: str,
    duration_sec: float = 40.0,
    fps: int = 60,
    input_video: Optional[Path] = None,
    edited_video_out: Optional[Path] = None,
    tracking_backend: str = "auto",
    tracking_python: Optional[str] = None,
    foreground_mask: Optional[Path] = None,
    protected_words=(),
    cut_style="standard",
    matte_profile="selfie",
    tone_map="legacy",
    color_grade="none",
    reviewed_tracking=None,
    pose_framing=False,
) -> Dict[str, Any]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", transcript.strip()) if s.strip()]
    if not sentences:
        raise ValueError("Supply a transcript; spoken content must not be invented.")
    if input_video and not input_video.is_file():
        raise ValueError("Input footage does not exist.")

    ffmpeg_report = None
    from continuous_tracking import track_video, observed_pose, compact_tracking, load_reviewed_tracking
    from talking_head_shots import direct_beat
    tracking = {"backend": "none", "frames": [], "warnings": [], "processedFrames": 0, "handSupport": False}
    if input_video and input_video.exists():
        meta = probe_video_file(input_video)
        target_edited = edited_video_out or Path("out/talking_head_edited.mp4")
        ffmpeg_report = run_ffmpeg_silence_removal_and_loudnorm(
            input_video, target_edited, protected_words=protected_words, cut_style=cut_style,
            **({"tone_map": tone_map, "color_grade": color_grade} if (tone_map, color_grade) != ("legacy","none") else {}))
        duration_sec = ffmpeg_report["durationSeconds"]
        if reviewed_tracking is not None:
            if foreground_mask:
                raise ValueError("Reuse reviewed pose with a separate MODNet matte or without a matte.")
            tracking = load_reviewed_tracking(reviewed_tracking, target_edited, tracking_backend)
        else:
            tracking = track_video(target_edited, tracking_backend, tracking_python, foreground_mask=foreground_mask,
                                   **({"cut_times": [segment["outputStart"] for segment in ffmpeg_report["timeMap"][1:]]} if matte_profile == "pose-flow" or pose_framing else {}),
                                   **({"pose_framing": True} if pose_framing else {}),
                                   **({"matte_profile": matte_profile} if matte_profile != "selfie" else {}))

    total_frames = math.ceil(duration_sec * fps - 1e-7)
    if total_frames < len(sentences):
        raise ValueError("Too many transcript sentences for the video duration.")
    counts = [len(sentence.split()) for sentence in sentences]
    total_words = sum(counts)
    start = spoken = 0
    decisions: List[Dict[str, Any]] = []

    for idx, (sent, count) in enumerate(zip(sentences, counts)):
        spoken += count
        remaining = len(sentences) - idx - 1
        end = min(total_frames - remaining, max(start + 1, total_frames * spoken // total_words))
        direction = direct_beat(dict(narration=sent, startFrame=start, endFrame=end,
                                     captionTiming="estimated"), fps)
        decisions.append({"segmentIndex": idx + 1, "startFrame": start, "endFrame": end,
                          "spokenText": sent, **observed_pose(tracking, start/fps, end/fps)})
        apply_direction(decisions[-1], direction)
        start = end

    return {
        "version": VERSION,
        "status": "TALKING_HEAD_EDL_READY",
        "trackingMode": tracking["backend"],
        "tracking": compact_tracking(tracking),
        "fps": fps,
        "ffmpegProcessing": ffmpeg_report,
        "editDecisions": decisions,
    }


def main():
    parser = argparse.ArgumentParser(description="Smart Talking-Head Video Editor & OpenCV/FFmpeg Processor (v5.1.0)")
    parser.add_argument("--input-video", help="Optional path to input .mp4 talking-head video for FFmpeg silence removal & OpenCV face/hand tracking")
    parser.add_argument("--output-video", default="out/talking_head_edited.mp4", help="Output path for edited .mp4 video")
    parser.add_argument("--transcript", default="", help="Transcript text to choreograph into Talking-Head modes")
    parser.add_argument("--duration", type=float, default=40.0, help="Total duration in seconds (overridden by video duration if --input-video is set)")
    parser.add_argument("--tracking", choices=["auto", "mediapipe", "opencv", "none"], default="auto")
    parser.add_argument("--tracking-python", default=None)
    parser.add_argument("--out", default="src/edit_decisions.json", help="Output EDL JSON path")
    args = parser.parse_args()

    in_vid = Path(args.input_video) if args.input_video else None
    edl = choreograph_talking_head_modes(
        args.transcript,
        duration_sec=args.duration,
        input_video=in_vid,
        edited_video_out=Path(args.output_video),
        tracking_backend=args.tracking, tracking_python=args.tracking_python,
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(edl, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(edl, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
