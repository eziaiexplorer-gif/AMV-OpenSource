"""Rescore a locked picture and verify encoded video and timestamps before publishing."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from professional_sound import PROFILES, production_score
from sound_design import ffmpeg, measure
from sound_library import file_digest


def probe(path, *args):
    return subprocess.check_output(["ffprobe", "-v", "error", *args, str(path)])


def picture(path):
    info = json.loads(probe(path, "-select_streams", "v:0", "-show_streams", "-of", "json"))["streams"][0]
    packets = probe(path, "-select_streams", "v:0", "-show_packets", "-show_data_hash", "sha256",
                    "-show_entries", "packet=pts,dts,duration,size,flags,data_hash", "-of", "compact=p=0")
    return dict(frames=int(info["nb_frames"]), duration=float(info["duration"]), fps=info["avg_frame_rate"],
                timeBase=info["time_base"], zeroBased=float(info.get("start_time", 0)) == 0,
                width=info["width"], height=info["height"], codec=info["codec_name"],
                packetCount=len(packets.splitlines()), packetTimingAndPayloadSha256=hashlib.sha256(packets).hexdigest())


def remux(source, wav, output, *, expected=None):
    output = Path(output).resolve()
    if output.exists():
        raise ValueError(f"Output already exists: {output.name}. Use a separate review file.")
    source_picture = expected or picture(source)
    if not source_picture["zeroBased"] or source_picture["packetCount"] != source_picture["frames"]:
        raise ValueError("Expected a zero-based MP4 picture with one video packet per reported frame.")
    audio = json.loads(probe(wav, "-select_streams", "a:0", "-show_streams", "-of", "json"))["streams"][0]
    if abs(float(audio["duration"]) - source_picture["duration"]) > 1 / float(Fraction(source_picture["fps"])):
        raise ValueError("Replacement audio duration disagrees with the picture clock.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".remux-") as directory:
        pending = Path(directory) / "review.mp4"
        tick = Fraction(source_picture["timeBase"])
        ffmpeg(["-v", "error", "-xerror", "-i", str(source), "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0",
                "-map_metadata", "0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                "-video_track_timescale", str(tick.denominator), "-movflags", "+faststart", str(pending)])
        if picture(pending) != source_picture:
            raise ValueError("Encoded video or timestamps changed during remux.")
        ffmpeg(["-v", "error", "-xerror", "-threads", "2", "-i", str(pending), "-f", "null", "-"])
        metadata = json.loads(probe(pending, "-select_streams", "a:0", "-show_streams", "-of", "json"))["streams"][0]
        if abs(float(metadata["start_time"])) > .001 or abs(float(metadata["duration"]) - source_picture["duration"]) > .025:
            raise ValueError("Encoded audio lead or duration diverges from picture.")
        measurement = measure(pending)
        if measurement["truePeakDbtp"] is not None and measurement["truePeakDbtp"] > -1:
            raise ValueError("Encoded audio violates the -1 dBTP review ceiling.")
        result = dict(video=source_picture, audio=dict(rate=int(metadata["sample_rate"]), channels=metadata["channels"],
                      duration=float(metadata["duration"]), start=float(metadata["start_time"]), **measurement),
                      fullDecode=True, sha256=file_digest(pending))
        # Atomic and non-overwriting, including if another worker published first.
        os.link(pending, output)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--work", type=Path, required=True, help="Private stem and mix report directory")
    parser.add_argument("--profile", choices=(*PROFILES, "silent"), required=True)
    parser.add_argument("--library", type=Path)
    parser.add_argument("--events", type=Path)
    parser.add_argument("--base-audio", type=Path, help="Separate clean dialogue or music already aligned to the picture")
    parser.add_argument("--music", type=Path, help="Optional separate, licensed score aligned to the picture")
    parser.add_argument("--music-gain-db", type=float, default=0, help="Attenuate the supplied score by 0 to 40 dB")
    parser.add_argument("--sfx-off", type=Path, help="Optional same-picture export with the effects bus muted")
    args = parser.parse_args()
    info = picture(args.source)
    rate = Fraction(info["fps"])
    if abs(info["frames"] / rate - info["duration"]) > .0001:
        parser.error("Audio frame cues need a constant-rate picture.")
    timeline = dict(fps=rate, totalFrames=info["frames"], audioMode="sfx",
                    scenes=[dict(round=1, startFrame=0, endFrame=info["frames"])])
    master = args.work / "master_mix.wav"
    production_score(timeline, master, args.profile, manifest=args.library, event_file=args.events, base_audio=args.base_audio, music=args.music,
                     music_gain_db=args.music_gain_db)
    report = {"master": remux(args.source, master, args.output, expected=info)}
    if args.sfx_off:
        report["sfxOff"] = remux(args.source, args.work / "sfx_off.wav", args.sfx_off, expected=info)
    (args.work / "remux.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
