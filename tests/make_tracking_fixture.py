"""Create a controlled moving-face/lost-detection fixture from a local image.

Run with the optional tracking environment. The image is never downloaded by
the test suite; public fixture sources and hashes are in the Priority 2 report.
"""
import argparse
import math
from pathlib import Path


def make_face_fixture(image_file, output):
    import cv2
    import numpy as np
    source = cv2.imread(str(image_file))
    if source is None:
        raise ValueError('Cannot read the face image.')
    source = cv2.resize(source,(448,448))
    destination = Path(output)
    destination.parent.mkdir(parents=True,exist_ok=True)
    writer = cv2.VideoWriter(str(destination),cv2.VideoWriter_fourcc(*'mp4v'),30,(640,640))
    if not writer.isOpened():
        raise RuntimeError('Cannot open the fixture encoder.')
    try:
        for i in range(120):
            frame = np.zeros((640,640,3),dtype=np.uint8)
            if i<90:
                x=round(90+75*math.sin(i/89*math.pi*2))
                y=round(85+25*math.cos(i/89*math.pi*2))
                frame[y:y+448,x:x+448]=source
            writer.write(frame)
    finally:
        writer.release()
    return destination


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--face-image',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    print(make_face_fixture(args.face_image,args.out))
