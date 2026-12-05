"""Compare private reference and candidate frames displayed at editor-chosen beats."""
import argparse
from bisect import bisect_right
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 246, 382
TILE_BYTES = WIDTH * HEIGHT * 3


def extract(source, times):
    """Resolve displayed PTS before decoding. This also works on variable-rate video."""
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
        "-show_entries", "stream=time_base,duration_ts:frame=best_effort_timestamp,pkt_duration,duration",
        "-of", "json", str(source),
    ])
    meta = json.loads(probe)
    stream = meta["streams"][0]
    numerator, denominator = map(int, stream["time_base"].split("/"))
    tick = numerator / denominator
    frames = meta["frames"]
    pts = [int(frame["best_effort_timestamp"]) for frame in frames]
    first = pts[0]
    starts = [(p - first) * tick for p in pts]
    last_duration = frames[-1].get("duration") or frames[-1].get("pkt_duration")
    end = starts[-1] + int(last_duration) * tick if last_duration else int(stream["duration_ts"]) * tick
    if any(time >= end for time in times):
        raise ValueError(f"A beat falls outside {source.name} ({end:.3f} s)")
    indices = [bisect_right(starts, t + 1e-9) - 1 for t in times]
    unique = sorted(set(indices))
    select = "+".join(f"eq(n,{index})" for index in unique)
    filters = (f"select='{select}',scale={WIDTH}:320:force_original_aspect_ratio=decrease,"
               f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(320-ih)/2:color=0x17191c,setsar=1")
    data = subprocess.check_output([
        "ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "2", "-i", str(source),
        "-map", "0:v:0", "-vf", filters, "-vsync", "0", "-frames:v", str(len(unique)),
        "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ])
    if len(data) != TILE_BYTES * len(unique):
        raise ValueError(f"Could not decode every requested frame in {source.name}")
    images = {index: data[i*TILE_BYTES:(i+1)*TILE_BYTES] for i, index in enumerate(unique)}
    return [(images[index], index, starts[index]) for index in indices]


def make_sheet(reference, candidate, beats, out):
    if out.resolve().is_relative_to(ROOT) or out.suffix.lower() not in {".jpg", ".jpeg"}:
        raise ValueError("Choose a private JPEG output outside the repository")
    if not isinstance(beats, list) or not 1 <= len(beats) <= 12:
        raise ValueError("Provide 1–12 paired beats")
    for beat in beats:
        label = beat.get("label") if isinstance(beat, dict) else None
        if not isinstance(label, str) or not label.strip() or not label.isprintable():
            raise ValueError("Each beat needs a printable label")
        for key in ("reference", "candidate"):
            time = beat.get(key)
            if type(time) not in (int, float) or not math.isfinite(time) or time < 0:
                raise ValueError(f"Invalid {key} timestamp for {label}")
    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory)
        shutil.copyfile(ROOT / "scripts/studio_fonts/SpaceGrotesk.ttf", staging / "caption.ttf")
        rows, draw = [], []
        for row, (key, source, short) in enumerate([("reference", reference, "REF"), ("candidate", candidate, "AMV")]):
            tiles = extract(source, [b[key] for b in beats])
            for col, (_, index, pts) in enumerate(tiles):
                caption = staging / f"{row}-{col}.txt"
                caption.write_text(f"{short} · {beats[col]['label']}\nf{index} · {pts:.3f} s", encoding="utf-8")
                draw.append(f"drawtext=fontfile=caption.ttf:fontsize=16:fontcolor=white:"
                            f"x={col*WIDTH+10}:y={row*HEIGHT+331}:expansion=none:textfile={caption.name}")
            stride = WIDTH * 3
            rows.extend(b"".join(img[y*stride:(y+1)*stride] for img, _, _ in tiles) for y in range(HEIGHT))
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
            "-video_size", f"{WIDTH*len(beats)}x{HEIGHT*2}", "-i", "pipe:0", "-vf", ",".join(draw),
            "-frames:v", "1", "-threads", "1", "-q:v", "3", "-y", str(out.resolve()),
        ], input=b"".join(rows), cwd=staging, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ["reference", "candidate", "beats", "out"]:
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    try:
        make_sheet(args.reference, args.candidate, json.loads(args.beats.read_text()), args.out)
    except (OSError, KeyError, IndexError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
