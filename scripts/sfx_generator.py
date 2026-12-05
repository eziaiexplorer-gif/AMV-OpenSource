#!/usr/bin/env python3
"""
Procedural 44.1kHz WAV Sound Effects Synthesizer & Timeline Audio Mixer (`sfx_generator.py` v5.1.0)
Fixes AMV-02:
1. Generates individual procedural WAV sound effects (`spring_pop.wav`, `whoosh_pan.wav`, `xray_scan_hum.wav`,
   `odometer_tick.wav`, `verdict_chime.wav`) in `assets/sfx/`.
2. Builds a full-duration synchronized master audio track (`assets/audio/master_mix.wav`) matching `timeline.durationSeconds`,
   sequencing SFX cues on every round start, metric reveal, cutaway scan, and verdict, mixed with a warm harmonic
   ambient studio bed and any per-scene voiceover audio (`scene["audioFile"]` via FFmpeg if present), normalized to `-14 LUFS`!
"""

import argparse
from array import array
import json
import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List

from professional_sound import PROFILES as PROFESSIONAL_PROFILES


VERSION = "5.1.0"
SAMPLE_RATE = 44100


def write_wav(path: Path, samples: List[float]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        block_size = SAMPLE_RATE
        for offset in range(0, len(samples), block_size):
            block = samples[offset:offset + block_size]
            clamped = [max(-32767, min(32767, int(s * 32767))) for s in block]
            wf.writeframesraw(struct.pack(f"<{len(clamped)}h", *clamped))


def synth_spring_pop(duration: float = 0.18) -> List[float]:
    n = int(SAMPLE_RATE * duration)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / duration
        freq = 180 + 420 * math.exp(-p * 6.5)
        env = math.sin(p * math.pi) * math.exp(-p * 4.2)
        val = 0.55 * env * (math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(4 * math.pi * freq * t))
        out.append(val)
    return out


def synth_whoosh_pan(duration: float = 0.36) -> List[float]:
    n = int(SAMPLE_RATE * duration)
    out = []
    rng = random.Random(42)
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / duration
        env = math.sin(p * math.pi) ** 1.8
        alpha = 0.04 + 0.22 * math.sin(p * math.pi)
        noise = rng.uniform(-1.0, 1.0)
        lp = lp + alpha * (noise - lp)
        tone = math.sin(2 * math.pi * (110 + 190 * math.sin(p * math.pi)) * t) * 0.25
        out.append(0.6 * env * (lp + tone))
    return out


def synth_xray_scan(duration: float = 0.65) -> List[float]:
    n = int(SAMPLE_RATE * duration)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / duration
        env = math.sin(p * math.pi)
        f1 = 220 + 60 * math.sin(2 * math.pi * 6.0 * t)
        f2 = 442 + 120 * p
        val = 0.38 * env * (0.6 * math.sin(2 * math.pi * f1 * t) + 0.4 * math.sin(2 * math.pi * f2 * t))
        out.append(val)
    return out


def synth_odometer_tick(duration: float = 0.45) -> List[float]:
    n = int(SAMPLE_RATE * duration)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        tick_phase = (t * 22.0) % 1.0
        env = math.exp(-tick_phase * 28.0) * (1.0 - 0.4 * (t / duration))
        val = 0.45 * env * math.sin(2 * math.pi * 1250 * t)
        out.append(val)
    return out


def synth_verdict_chime(duration: float = 0.85) -> List[float]:
    n = int(SAMPLE_RATE * duration)
    freqs = [523.25, 659.25, 783.99, 1174.66]
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / duration
        env = (1.0 - math.exp(-t * 45.0)) * math.exp(-p * 3.6)
        chord = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
        out.append(0.55 * env * chord)
    return out


def overlay_samples(master: List[float], clip: List[float], start_sec: float, gain: float = 1.0):
    start_idx = max(0, int(round(start_sec * SAMPLE_RATE)))
    for i, s in enumerate(clip):
        idx = start_idx + i
        if idx >= len(master):
            break
        master[idx] += s * gain


AUDIO_PROFILES = ("auto", "studio", "minimal", "rhythmic", "procedural", "silent", *PROFESSIONAL_PROFILES)


def uses_professional_audio(profile):
    return profile == "silent" or profile in PROFESSIONAL_PROFILES


def selected_audio_profile(timeline):
    chosen = timeline.get("audioProfile", "auto")
    if chosen not in AUDIO_PROFILES:
        raise ValueError(f"Unknown audio profile '{chosen}'. Choose {', '.join(AUDIO_PROFILES)}.")
    if chosen not in ("auto", "procedural"):
        return chosen
    return "rhythmic" if timeline.get("stylePreset") == "D4" and timeline.get("audioMode") == "sfx" else "studio"


def mix_action_comparison(command, filters, labels, duration, out_wav, temp):
    """Master wet and dry exports with one linear gain and the same underlying dialogue."""
    from media_tools import run_filter_graph, run_media
    from sound_design import CEILING, RATE, TARGET, measure

    def mix_filter(inputs):
        return ("".join(inputs) + f"amix=inputs={len(inputs)}:duration=longest:normalize=0:dropout_transition=0,"
                f"apad=whole_dur={duration:.9f},atrim=duration={duration:.9f}")

    filters.extend([mix_filter(labels[:-1])+"[base]", "[base]asplit=2[forwet][dry]",
                    mix_filter(["[forwet]", labels[-1]])+"[wet]"])
    graph = temp / "mix.txt"
    graph.write_text(";\n".join(filters), encoding="utf-8")
    wet, dry = temp / "wet.wav", temp / "dry.wav"
    run_filter_graph(command + ["-filter_complex_threads", "1", "-map", "[wet]", "-c:a", "pcm_f32le", str(wet),
                               "-map", "[dry]", "-c:a", "pcm_f32le", str(dry)], graph)
    wet_level, dry_level = measure(wet), measure(dry)
    peak = max(peak for peak in (wet_level["truePeakDbtp"], dry_level["truePeakDbtp"]) if peak is not None)
    boost = TARGET - wet_level["lufs"] if wet_level["lufs"] is not None else 0
    gain = min(24, boost, CEILING-peak)
    off = out_wav.with_name("sfx_off.wav")
    for raw, output in ((wet, out_wav), (dry, off)):
        run_media(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(raw), "-af", f"volume={gain:.8f}dB",
                   "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(output)])
    return {"sfxOffFile": off.name, "sharedOutputGainDb": gain, "masterCeilingDbtp": CEILING,
            "targetLufs": TARGET, "measurement": {"on": measure(out_wav), "off": measure(off)}}


def build_master_audio_track(
    timeline: Dict[str, Any],
    out_wav: Path,
    sfx_samples: Dict[str, List[float]],
) -> str:
    """
    Synthesizes a complete full-duration master audio track (`master_mix.wav`) aligned to `timeline`
    and normalizes loudness to -14 LUFS (via FFmpeg `loudnorm` if available, plus RMS target scaling).
    """
    duration_sec = float(timeline.get("durationSeconds", 40.0))
    fps = float(timeline.get("fps", 60.0))
    total_samples = max(SAMPLE_RATE, int(round(duration_sec * SAMPLE_RATE)))

    # 1. Warm subtle ambient studio pad bed so the audio stream is continuous and broadcast-clean
    master = array("d", [0.0]) * total_samples
    profile = selected_audio_profile(timeline)
    original = timeline.get("audioMode") == "original"
    authored_sfx = timeline.get("talkingHead", {}).get("shotPlan", {}).get("sfx", [])
    action_comparison = original and any(shot.get("source") == "authored-action" for shot in authored_sfx)
    automatic_bed = not original or timeline.get("audioProfile", "auto") != "auto"
    for i in range(total_samples if automatic_bed else 0):
        t = i / SAMPLE_RATE
        pad = (
            0.045 * math.sin(2 * math.pi * 110.0 * t)
            + 0.030 * math.sin(2 * math.pi * 164.81 * t)
            + 0.020 * math.sin(2 * math.pi * 220.0 * t)
        )
        # Subtle rhythmic pulse every 0.5s (120 BPM)
        beat_phase = (t * 2.0) % 1.0
        if profile == "rhythmic":
            phase_seconds = beat_phase / 2.0
            thump = .22 * math.exp(-phase_seconds * 25.0) * math.sin(2 * math.pi * 68.0 * phase_seconds)
            master[i] = pad * .48 + thump
        elif profile == "studio":
            pulse = 0.04 * math.exp(-beat_phase * 12.0) * math.sin(2 * math.pi * 65.4 * t)
            master[i] = pad + pulse
        else:
            master[i] = pad

    # 2. Sequence SFX cues at exact frame timestamps per scene
    scenes = timeline.get("scenes", [])
    for idx, sc in enumerate(scenes if automatic_bed and not action_comparison else []):
        start_sec = float(sc.get("startFrame", idx * 600)) / fps
        if profile != "minimal":
            overlay_samples(master, sfx_samples["whoosh_pan"], max(0.0, start_sec - 0.05), gain=0.75)
            overlay_samples(master, sfx_samples["spring_pop"], start_sec + 0.12, gain=0.80)
            overlay_samples(master, sfx_samples["odometer_tick"], start_sec + 0.35, gain=0.65)
        for cue in sc.get("visualPlan", {}).get("cues", []):
            sound = {"cutaway": "xray_scan_hum", "reject": "whoosh_pan", "grow": "spring_pop", "flow": "odometer_tick"}.get(cue["action"])
            if sound:
                overlay_samples(master, sfx_samples[sound], cue["frame"] / fps,
                                gain=.35 if profile == "minimal" else .5)
        if idx == len(scenes) - 1 and profile != "minimal":
            overlay_samples(master, sfx_samples["verdict_chime"], start_sec + 0.50, gain=0.85)

    # 3. RMS normalization to target ~ -14 LUFS equivalent before writing PCM WAV
    sum_sq = sum(s * s for s in master) / max(1, len(master))
    rms = math.sqrt(sum_sq)
    target_rms = 0.18  # approx -14.8 dBFS RMS
    if rms > 1e-6:
        scale = min(3.5, target_rms / rms)
        for index, sample in enumerate(master):
            master[index] = max(-0.96, min(0.96, sample * scale))

    raw_wav = out_wav.parent / "master_raw.wav"
    write_wav(raw_wav, master)

    # Mix every narration clip at its actual scene offset. Missing sources and
    # failed normalization are fatal; they must never become a successful SFX-only export.
    from media_tools import require_media_tools, run_filter_graph, probe_media, resolve_asset, require_audio_signal
    import tempfile
    require_media_tools()
    rate = SAMPLE_RATE
    if action_comparison:
        from sound_design import RATE, frame_sample
        rate = RATE
    channel_layout = "aformat=channel_layouts=stereo," if action_comparison else ""
    project_dir = out_wav.parent.parent.parent
    tracks = []
    if timeline.get("sourceVideo"):
        tracks.append((timeline["sourceVideo"]["file"], 0.0))
    for scene in scenes:
        if scene.get("audioFile"):
            tracks.append((scene["audioFile"], scene["startFrame"] / fps))
        elif timeline.get("audioMode") == "narration":
            raise ValueError("Narration mode requires audio for every scene.")
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(raw_wav)]
    bed_format = f"aresample={rate},{channel_layout}" if action_comparison else ""
    filters = [f"[0:a]{bed_format}volume={0.10 if tracks else 1.0}[bed]"]
    labels = ["[bed]"]
    manifest = []
    for index, (asset, offset) in enumerate(tracks, 1):
        source = resolve_asset(project_dir, asset)
        meta = probe_media(source)
        if not meta["audio"]:
            raise ValueError(f"Narration source has no audio: {asset}")
        require_audio_signal(source)
        if offset + meta["duration"] > duration_sec + max(0.1, 2 / fps):
            raise ValueError(f"Audio extends beyond timeline: {asset}")
        command += ["-i", str(source)]
        delay = round(offset * rate)
        filters.append(f"[{index}:a]aresample={rate},{channel_layout}asetpts=PTS-STARTPTS,adelay={delay}S:all=1[vo{index}]")
        labels.append(f"[vo{index}]")
        manifest.append({"file": str(asset), "offsetSeconds": offset, "durationSeconds": meta["duration"]})
    for index, shot in enumerate(authored_sfx, len(tracks) + 1):
        source = resolve_asset(project_dir, shot["file"])
        command += ["-i", str(source)]
        start = shot["offsetFrame"] / fps
        duration = (shot["endFrame"] - shot["startFrame"]) / fps
        delay = round(shot["startFrame"] / fps * rate)
        if shot.get("source") == "authored-action" and action_comparison:
            delay = frame_sample(shot["startFrame"], int(fps))
            offset_sample = frame_sample(shot["offsetFrame"], int(fps))
            count = frame_sample(shot["endFrame"], int(fps)) - delay
            edge = min(rate//250, count//2)  # 4 ms at a cut through a continuous texture.
            clip = (f"atrim=start_sample={offset_sample}:end_sample={offset_sample+count},asetpts=PTS-STARTPTS,"
                    f"afade=t=in:ns={edge},afade=t=out:ss={count-edge}:ns={edge}")
            filters.append(f"[{index}:a]{clip},volume={shot['gain']},adelay={delay}S:all=1[sfx{index}]")
        else:
            filters.append(f"[{index}:a]atrim=start={start:.9f}:duration={duration:.9f},asetpts=PTS-STARTPTS,"
                           f"aresample={rate},volume={shot['gain']},adelay={delay}S:all=1[sfx{index}]")
        labels.append(f"[sfx{index}]")
    if original and authored_sfx:
        # Derive the sidechain from the actual edited recording. Duck only the effects bus.
        # Delayed cue streams can arrive as differently sized blocks. Keep both
        # sidechain inputs alive on the same clock until the delivery boundary.
        count = round(duration_sec * rate)
        blocks = f"apad=whole_len={count},atrim=end_sample={count},asetnsamples=n=1024:p=1"
        filters.append("[vo1]asplit=2[original][voicekey]")
        filters.append(f"[voicekey]{blocks}[detector]")
        effect_labels = labels[-len(authored_sfx):]
        filters.append("".join(effect_labels) + f"amix=inputs={len(effect_labels)}:normalize=0,{blocks}[effects]")
        balance = timeline["talkingHead"]["shotPlan"].get("dialogueMix", {})
        duck = balance.get("duckMix", 1)
        trim = balance.get("sfxTrimDb", 0)
        filters.append(f"[effects][detector]sidechaincompress=threshold=0.025:ratio=5:attack=12:release=180:"
                       f"mix={duck},volume={trim}dB[ducked]")
        labels = ["[bed]", "[original]", "[ducked]"]
    try:
        comparison = {}
        with tempfile.TemporaryDirectory(prefix="amv-mix-", dir=out_wav.parent) as tmp:
            if action_comparison:
                comparison = mix_action_comparison(command, filters, labels, duration_sec, out_wav, Path(tmp))
                encoded = out_wav
            else:
                filters.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0:dropout_transition=0,"
                               f"apad=whole_dur={duration_sec:.9f},atrim=duration={duration_sec:.9f},"
                               "loudnorm=I=-14:TP=-1.5:LRA=11[mix]")
                graph, encoded = Path(tmp) / "mix.txt", Path(tmp) / "mix.wav"
                graph.write_text(";\n".join(filters), encoding="utf-8")
                run_filter_graph(command + ["-filter_complex_threads", "1", "-map", "[mix]",
                                            "-ar", str(rate), "-ac", "2", str(encoded)], graph)
            meta = probe_media(encoded)
            if not meta["audio"] or abs(meta["duration"] - duration_sec) > 0.03:
                raise RuntimeError("Master audio duration does not match the timeline.")
            if encoded != out_wav:
                encoded.replace(out_wav)
        (out_wav.parent / "mix_manifest.json").write_text(json.dumps({
            "audioMode": timeline.get("audioMode", "sfx"), "audioProfile": profile, "durationSeconds": duration_sec,
            "narrationTracks": manifest, "shotSfx": authored_sfx, "normalizedLufs": -14,
            "automaticBed": automatic_bed, "speechSidechain": bool(original and authored_sfx),
            **({"dialogueMix": balance} if original and authored_sfx and balance else {}),
            **({"comparison": comparison} if comparison else {}),
        }, indent=2), encoding="utf-8")
    finally:
        raw_wav.unlink(missing_ok=True)
    return str(out_wav)


def generate_sfx_pack(out_dir: Path, timeline: Dict[str, Any] = None, master_wav_path: Path = None, sound_plan=None, *, sound_library=None, sound_events=None) -> Dict[str, Any]:
    if timeline is not None and uses_professional_audio(timeline.get("audioProfile", "auto")):
        from professional_sound import production_score
        if sound_plan is not None:
            raise ValueError("Choose a legacy sound plan or a professional event sheet.")
        target = master_wav_path or (out_dir.parent / "audio" / "master_mix.wav")
        return {"sfxFiles": {}, "masterAudioFile": production_score(
            timeline, target, timeline["audioProfile"], manifest=sound_library, event_file=sound_events)}
    if sound_library is not None or sound_events is not None:
        raise ValueError("--sound-library and --sound-events require a professional audio profile.")
    if sound_plan is not None:
        from sound_design import mix_sound_plan
        if timeline is None:
            raise ValueError('A sound plan requires a retimed timeline.')
        target = master_wav_path or (out_dir.parent / 'audio' / 'master_mix.wav')
        return {'sfxFiles': {}, 'masterAudioFile': mix_sound_plan(timeline, sound_plan, target)}
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx_samples = {
        "spring_pop": synth_spring_pop(),
        "whoosh_pan": synth_whoosh_pan(),
        "xray_scan_hum": synth_xray_scan(),
        "odometer_tick": synth_odometer_tick(),
        "verdict_chime": synth_verdict_chime(),
    }
    saved = {}
    for name, samples in sfx_samples.items():
        wav_path = out_dir / f"{name}.wav"
        write_wav(wav_path, samples)
        saved[name] = str(wav_path)

    master_out = None
    if timeline is not None:
        target_master = master_wav_path or (out_dir.parent / "audio" / "master_mix.wav")
        master_out = build_master_audio_track(timeline, target_master, sfx_samples)

    return {"sfxFiles": saved, "masterAudioFile": master_out}


def main():
    parser = argparse.ArgumentParser(description="Procedural WAV SFX Generator & Master Audio Mixer (v5.1.0)")
    parser.add_argument("--out-dir", default="assets/sfx", help="Output directory for generated .wav SFX files")
    parser.add_argument("--timeline", default="src/timeline.json", help="Optional timeline.json to build synchronized master_mix.wav")
    parser.add_argument("--master-out", default="assets/audio/master_mix.wav", help="Output path for full-duration master audio mix")
    args = parser.parse_args()

    tl_path = Path(args.timeline)
    tl_data = json.loads(tl_path.read_text(encoding="utf-8")) if tl_path.exists() else {"durationSeconds": 40.0, "fps": 60, "scenes": []}
    res = generate_sfx_pack(Path(args.out_dir), timeline=tl_data, master_wav_path=Path(args.master_out))
    print(json.dumps({"version": VERSION, "status": "SFX_AND_MASTER_AUDIO_READY", **res}, indent=2))


if __name__ == "__main__":
    main()
