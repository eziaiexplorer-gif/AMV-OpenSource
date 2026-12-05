"""Generate an original talking-head test plate with a drawn face and a tone."""

from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np


WIDTH, HEIGHT, FPS, SECONDS = 640, 360, 30, 2


def draw(frame):
    picture = np.full((HEIGHT, WIDTH, 3), (49, 30, 24), dtype=np.uint8)
    x = 320 + round(12 * np.sin(frame / 15))
    cv2.circle(picture, (x, 142), 67, (151, 194, 228), -1, cv2.LINE_AA)
    cv2.ellipse(picture, (x, 365), (128, 131), 0, 0, 360, (142, 103, 67), -1, cv2.LINE_AA)
    for offset in (-23, 23):
        cv2.circle(picture, (x + offset, 132), 5, (62, 34, 21), -1, cv2.LINE_AA)
    cv2.ellipse(picture, (x, 166), (14, 4 + frame % 7), 0, 0, 360, (73, 47, 30), -1, cv2.LINE_AA)
    return picture.tobytes()


def main():
    output = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="amv-plate-") as directory:
        raw = Path(directory) / "frames.bgr"
        with raw.open("wb") as frames:
            for frame in range(FPS * SECONDS):
                frames.write(draw(frame))
        subprocess.run([
            "ffmpeg", "-nostdin", "-n", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", str(raw),
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
            "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(output),
        ], check=True)


if __name__ == "__main__":
    main()
