"""Opt-in image matting on the edited video clock using local ONNX Runtime."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from media_tools import probe_media, run_media


def model_size(width, height):
    short, long = min(width, height), max(width, height)
    scale = 512 / short if long < 512 or short > 512 else 1
    return max(32, int(width * scale) // 32 * 32), max(32, int(height * scale) // 32 * 32)


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def presentation_times(path):
    # MP4 with B-frames can store packets in decode order.
    result = run_media(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_packets",
                        "-show_entries", "packet=pts_time", "-of", "json", str(path)])
    return sorted(float(p["pts_time"]) for p in json.loads(result.stdout)["packets"])


def window_frames(window, fps, count):
    if (not isinstance(window, (list, tuple)) or len(window) != 2 or
            not all(type(t) in (int, float) and math.isfinite(t) for t in window) or
            not 0 <= window[0] < window[1] <= count / fps + 1e-7):
        raise ValueError("Matte window must lie within the edited video in seconds.")
    return math.floor(window[0]*fps + 1e-8), min(count, math.ceil(window[1]*fps - 1e-8))


def verify_mask_clock(source, mask, count, source_start=None):
    original, matte = presentation_times(source), presentation_times(mask)
    if source_start is not None:
        subset = original[source_start:source_start+count]
        original = [pts - subset[0] for pts in subset]
    # VP9 WebM stores timestamps at millisecond precision, even at 60000/1001.
    if len(original) != count or len(matte) != count or any(
            abs(a-b) > .00101 for a, b in zip(original, matte)):
        raise RuntimeError("MODNet mask frame presentation times differ from the edited video.")


def stabilize_alpha(alpha, image, previous):
    import numpy as np
    if previous is None:
        return alpha
    last_alpha, last_image = previous
    difference = np.abs(image.astype(np.int16) - last_image).max(axis=2)
    # Only damp ambiguous, nearly stationary edges. A moving hand, a cut
    # or a large change of alpha must use the current observation immediately.
    weight = .4 * np.clip(1-difference/16, 0, 1) * np.clip(1-np.abs(alpha-last_alpha)/.12, 0, 1)
    weight *= (alpha > .02) & (alpha < .98)
    return (alpha + weight*(last_alpha-alpha)).astype(np.float32)


def build_mask(source, destination, *, stable=False, cuts=(), window=None):
    worker = os.environ.get("AMV_MODNET_PYTHON", sys.executable)
    result = subprocess.run([worker, str(Path(__file__).resolve()), str(source), str(destination),
                             *(["--stable", "--cuts", json.dumps(cuts)] if stable else []),
                             *(["--window", *map(str, window)] if window is not None else [])],
                            capture_output=True, text=True, timeout=3600)
    if result.returncode:
        details = result.stderr.strip().splitlines()
        raise RuntimeError(f"MODNet worker exited {result.returncode}. " + (details[-1] if details else ""))
    return json.loads(result.stdout)


def worker(source, destination, *, stable=False, cuts=(), window=None):
    model = Path(os.environ.get("AMV_MODNET_MODEL", ""))
    expected = os.environ.get("AMV_MODNET_SHA256", "").lower()
    if not model.is_file() or not expected or file_sha256(model) != expected:
        raise ValueError("Set AMV_MODNET_MODEL and AMV_MODNET_SHA256 to a matching local ONNX file.")
    import numpy as np
    import onnxruntime as ort

    media = probe_media(source)
    wanted_frames = int(media["video"].get("nb_frames") or 0)
    if not wanted_frames:
        raise ValueError("MODNet needs an edited video with a known frame count.")
    width, height = media["width"], media["height"]
    sw, sh = model_size(width, height)
    fps = media["video"]["avg_frame_rate"]
    start, stop = (0, wanted_frames) if window is None else window_frames(window, media["fps"], wanted_frames)
    trim = "" if window is None else f"trim=start_frame={start}:end_frame={stop},"
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    inputs, outputs = session.get_inputs(), session.get_outputs()
    if len(inputs) != 1 or len(outputs) != 1 or any(m.type != "tensor(float)" for m in (*inputs, *outputs)):
        raise ValueError("Expected a MODNet float32 portrait model with one input and one alpha output.")

    resets = {round(t * media["fps"]) for t in cuts}
    frames = 0
    previous = None
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix="amv-modnet-") as td:
        mask = Path(td) / "alpha.webm"
        with subprocess.Popen(
                ["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", str(source),
                 "-map", "0:v:0", "-filter_threads", "1", "-vf", f"{trim}scale={sw}:{sh}:flags=area",
                 "-an", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-"],
                stdout=subprocess.PIPE) as reader, subprocess.Popen(
                ["ffmpeg", "-v", "error", "-nostdin", "-f", "rawvideo", "-pixel_format", "gray",
                 "-video_size", f"{sw}x{sh}", "-framerate", fps, "-i", "-", "-filter_threads", "1",
                 "-vf", f"scale={width}:{height}:flags=area:in_range=full:out_range=full",
                 "-c:v", "libvpx-vp9", "-lossless", "1", "-deadline", "realtime", "-cpu-used", "6",
                 "-threads", "2", "-color_range", "pc", "-pix_fmt", "yuv420p", str(mask)], stdin=subprocess.PIPE) as writer:
            try:
                while data := reader.stdout.read(sw * sh * 3):
                    if len(data) != sw * sh * 3:
                        raise RuntimeError("Incomplete MODNet input frame.")
                    image = np.frombuffer(data, dtype=np.uint8).reshape(sh, sw, 3)
                    tensor = np.ascontiguousarray(image.transpose(2, 0, 1)[None], dtype=np.float32)
                    tensor = tensor / np.float32(127.5) - 1
                    alpha, = session.run([outputs[0].name], {inputs[0].name: tensor})
                    if (alpha.shape != (1, 1, sh, sw) or not np.isfinite(alpha).all() or
                            alpha.min() < -1e-5 or alpha.max() > 1.00001):
                        raise ValueError("MODNet produced an invalid alpha plane.")
                    plane = alpha[0, 0]
                    if stable:
                        plane = stabilize_alpha(plane, image, None if start+frames in resets else previous)
                        previous = (plane, image)
                    writer.stdin.write(np.rint(np.clip(plane, 0, 1) * 255).astype(np.uint8).tobytes())
                    frames += 1
            finally:
                reader.stdout.close()
                writer.stdin.close()
            if reader.wait() or writer.wait() or frames != stop-start:
                raise RuntimeError(f"MODNet mask does not cover the requested interval ({frames}/{stop-start} frames).")
        recorded = probe_media(mask)
        if (recorded["width"], recorded["height"]) != (width, height):
            raise RuntimeError("MODNet mask dimensions or frame rate differ from the edited video.")
        verify_mask_clock(source, mask, frames, start if window is not None else None)
        mask.replace(destination)

    return dict(backend="modnet-onnx", provider="CPUExecutionProvider", modelSha256=expected,
                encoding="vp9-lossless", timebase="edited", fps=media["fps"], frames=frames,
                **({"sourceStartFrame": start} if window is not None else {}),
                refinement="modnet-stable" if stable else "modnet-frame-local")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--stable", action="store_true")
    parser.add_argument("--cuts", type=json.loads, default=[])
    parser.add_argument("--window", type=float, nargs=2, metavar=("START", "END"))
    args = parser.parse_args()
    print(json.dumps(worker(args.source, args.destination, stable=args.stable, cuts=args.cuts, window=args.window)))
