"""Strict media inspection shared by production, editing, and audio mixing."""
import json
import math
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path


def run_media(command, timeout=600):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{command[0]} failed: {result.stderr[-1800:]}")
    return result


def run_filter_graph(command, graph):
    """Read a prepared filtergraph using the existing FFmpeg 5+ contract."""
    index = command.index("-map")
    return run_media([*command[:index], "-filter_complex_script", str(graph), *command[index:]])


def require_media_tools():
    for name in ("ffmpeg", "ffprobe"):
        if not shutil.which(name):
            raise RuntimeError(f"{name} is required; install FFmpeg before producing media.")


def require_audio_signal(filename):
    result = run_media(['ffmpeg', '-hide_banner', '-nostdin', '-i', str(filename),
                        '-vn', '-af', 'volumedetect', '-f', 'null', '-'])
    match = re.search(r'max_volume:\s*(-?inf|[-\d.]+)\s*dB', result.stderr)
    if not match or not math.isfinite(float(match.group(1))) or float(match.group(1)) <= -90:
        raise ValueError(f"Audio is silent or below the measurable signal floor: {filename}")


def probe_media(filename):
    path = Path(filename)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Media file is missing or empty: {path}")
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe is required to validate media.")
    data = json.loads(run_media([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ], timeout=60).stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    durations = [float(s["duration"]) for s in streams if s.get("duration") not in (None, "N/A")]
    duration = float(data.get("format", {}).get("duration") or max(durations, default=0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"Media has no positive duration: {path}")
    fps = 0
    if video:
        for rate in (video.get("avg_frame_rate"), video.get("r_frame_rate")):
            try:
                candidate = float(Fraction(rate))
                if math.isfinite(candidate) and candidate > 0:
                    fps = candidate
                    break
            except (TypeError, ValueError, ZeroDivisionError):
                continue
        if not fps:
            raise ValueError(f"Video has no usable frame rate: {path}")
    return {"duration": duration, "video": video, "audio": audio,
            "width": int(video.get("width", 0)) if video else 0,
            "height": int(video.get("height", 0)) if video else 0,
            "fps": fps,
            "streams": streams}


def resolve_asset(project_dir, asset):
    root = Path(project_dir).resolve()
    path = Path(asset)
    path = path.resolve() if path.is_absolute() else (root / path).resolve()
    if path != root and root not in path.parents:
        raise ValueError(f"Asset must be inside the project: {asset}")
    return path
