"""Continuous position tracking with explicit availability and missing detections.

MediaPipe observes face boxes and 21 hand landmarks. OpenCV-only mode observes
faces and optical flow, and never pretends to recognize hands from frame motion.
"""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from media_tools import probe_media


GESTURE_HOLD_SECONDS = .065


def gesture_events(frames, fps):
    """Compact continuous observations. Missing hands close an event immediately."""
    active, events = {}, []
    period = 1 / fps
    for sample in frames:
        time = sample["time"]
        hands = {h["id"]: h for h in sample["hands"] if
                 sum(other["id"] == h["id"] for other in sample["hands"]) == 1}
        observed = {}
        opens = [name for name, h in hands.items() if h["gesture"] == "OPEN_PALM"]
        if len(opens) == 2 and abs(hands[opens[0]]["palm"][0] - hands[opens[1]]["palm"][0]) >= .18:
            observed[("TWO_HAND_SPREAD", *sorted(opens))] = ("palm", .14)
        for name, h in hands.items():
            pose = h["gesture"]
            if pose in ("POINT_UP", "POINT_SIDE", "OPEN_PALM"):
                observed[(pose, name)] = ("palm" if pose == "OPEN_PALM" else "indexTip", GESTURE_HOLD_SECONDS)
            dx, dy = h.get("palmVelocity", [0, 0])
            if pose == "OPEN_PALM" and abs(dx) > max(.65, abs(dy) * 1.5):
                observed[("SWIPE_RIGHT" if dx > 0 else "SWIPE_LEFT", name)] = ("palm", .09)
            if pose == "OPEN_PALM" and dy > max(.55, abs(dx) * 1.6):
                observed[("DOWNWARD_CHOP", name)] = ("palm", .09)
        for key, event in list(active.items()):
            if key not in observed or time > event["end"] + period * .7:
                if event["end"] - event["onset"] + 1e-6 >= event.pop("hold"):
                    events.append(event)
                del active[key]
        for key, (anchor, hold) in observed.items():
            if key not in active:
                active[key] = dict(type=key[0], hands=list(key[1:]), anchor=anchor, onset=time, hold=hold,
                                   source="mediapipe-landmark-geometry", status="stable")
            active[key]["end"] = round(time + period, 6)
    for event in active.values():
        if event["end"] - event["onset"] + 1e-6 >= event.pop("hold"):
            events.append(event)
    events.sort(key=lambda event: (event["onset"], event["type"], event["hands"]))
    for index, event in enumerate(events, 1):
        event["id"] = f"gesture-{index:03d}"
    return events


def clamp(value):
    return max(0.0, min(1.0, float(value)))


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def landmark_gesture(points):
    """Geometric labels describe observed finger configuration, not intent."""
    if len(points) != 21 or not all(math.isfinite(v) for p in points for v in p):
        return 'UNKNOWN'
    wrist = points[0]
    extended = [distance(points[tip], wrist) > distance(points[pip], wrist) * 1.12
                for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))]
    if extended[0] and not any(extended[1:]):
        dx, dy = points[8][0] - points[5][0], points[8][1] - points[5][1]
        if abs(dy) >= abs(dx) * .7:
            return 'POINT_UP' if dy < 0 else 'POINT_DOWN'
        return 'POINT_SIDE'
    if sum(extended) >= 3:
        return 'OPEN_PALM'
    if not any(extended):
        return 'FIST'
    return 'UNKNOWN'


def normalized_head(box, confidence, origin='detected'):
    x, y, w, h = box
    x2, y2 = clamp(x+w), clamp(y+h)
    x, y = clamp(x), clamp(y)
    w, h = x2-x, y2-y
    if w <= 0 or h <= 0:
        return None
    return {'box': [round(v, 5) for v in (x, y, w, h)],
            'center': [round(x+w/2, 5), round(y+h/2, 5)],
            'crown': [round(x+w/2, 5), round(max(0, y-h*.2), 5)],
            'confidence': round(float(confidence), 4) if confidence is not None else None, 'origin': origin}


def smooth_head(current, previous, alpha=.55):
    if not current or not previous or distance(current['center'], previous['center']) > .3:
        return current
    box = [a*alpha+b*(1-alpha) for a, b in zip(current['box'], previous['box'])]
    return normalized_head(box, current['confidence'], current['origin'])


def load_reviewed_tracking(path, video, requested_backend):
    """Reuse a reviewed pose recording only for the exact edited plate."""
    import hashlib
    import json
    from pathlib import Path
    from media_tools import probe_media

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or (data.get("version"), data.get("timebase"), data.get("coordinateSystem")) != (
        1, "edited", "normalized-video"
    ):
        raise ValueError("Reviewed tracking needs a version 1 edited-clock normalized-video recording.")
    backend = data.get("backend")
    if backend not in ("mediapipe", "opencv") or requested_backend not in ("auto", backend):
        raise ValueError("Reviewed tracking backend does not match the requested tracking.")
    with Path(video).open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if data.get("mediaDigest") != digest:
        raise ValueError("Reviewed tracking digest differs from the edited video. Reuse the matching cut or track again.")
    info = probe_media(video)
    fps = info["fps"]
    if (data.get("width"), data.get("height"), data.get("sourceFps")) != (info["width"], info["height"], fps):
        raise ValueError("Reviewed tracking does not match the edited video dimensions or frame rate.")
    frames = data.get("frames")
    expected = info["video"].get("nb_frames")
    if (not isinstance(frames, list) or not frames or data.get("processedFrames") != len(frames)
            or (str(expected).isdigit() and len(frames) != int(expected))):
        raise ValueError("Reviewed tracking has incomplete frame coverage.")
    if any(not isinstance(frame, dict) or not isinstance(frame.get("hands"), list)
           or not isinstance(frame.get("time"), (int, float))
           or not abs(frame["time"] - index / fps) <= 1e-5 for index, frame in enumerate(frames)):
        raise ValueError("Reviewed tracking samples do not follow the edited frame clock.")
    if not isinstance(data.get("gestureEvents"), list) or not isinstance(data.get("warnings"), list):
        raise ValueError("Reviewed tracking is missing its event or warning records.")
    return data


def compact_tracking(result):
    compact = {key: value for key, value in result.items() if key != 'frames'}
    compact['frames'] = []
    for sample in result['frames']:
        hands = [{k: v for k, v in hand.items() if k != 'landmarks'} for hand in sample['hands']]
        compact['frames'].append({'time': sample['time'], 'head': sample['head'], 'hands': hands,
                                  **({'torso': sample['torso']} if 'torso' in sample else {})})
    return compact


def torso_landmarks(pose):
    if not pose:
        return None
    shoulders = [pose.landmark[i] for i in (11, 12)]
    hips = [pose.landmark[i] for i in (23, 24)]
    knees = [pose.landmark[i] for i in (25, 26)]

    def visible(point):
        return point.visibility >= .60 and all(math.isfinite(v) and 0 <= v <= 1 for v in (point.x, point.y))

    if not all(map(visible, (*shoulders, *hips))):
        return None
    shoulder, hip = [round(sum(point.y for point in pair) / 2, 5) for pair in (shoulders, hips)]
    if shoulder + .08 >= hip:
        return None
    torso = {'shoulderY': shoulder, 'hipY': hip}
    if all(map(visible, knees)):
        thigh_drop = sum(point.y for point in knees) / 2 - hip
        torso['seated'] = -.2 * (hip-shoulder) <= thigh_drop < .60 * (hip-shoulder)
    return torso


def refine_matte(frame, alpha):
    """Guide fractional coverage with local plate edges; no history across cuts."""
    import cv2
    import numpy as np
    guide = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    alpha = np.clip(alpha, 0, 1).astype(np.float32)
    def mean(plane):
        return cv2.boxFilter(plane, -1, (13, 13))
    light, coverage = mean(guide), mean(alpha)
    slope = (mean(guide * alpha) - light * coverage) / (mean(guide * guide) - light * light + .0016)
    return np.clip(mean(slope) * guide + mean(coverage - slope * light), 0, 1)


def pose_consensus(alpha, body, hands):
    """Restrict studio spill with pose coverage; recover supported hand pixels."""
    import cv2
    import numpy as np
    if body is None:
        return alpha
    agreed = np.minimum(alpha, body)
    height, width = alpha.shape
    support = np.zeros(alpha.shape, np.float32)
    for hand in hands:
        points = np.asarray(hand["landmarks"])[:, :2] * (width, height)
        hull = cv2.convexHull(np.rint(points).astype(np.int32))
        cv2.fillConvexPoly(support, hull, 1)
    support = cv2.GaussianBlur(support, (0,0), max(1.0,min(width,height)/200))
    return agreed + support * (body-agreed)


def stabilize_matte(gray, current, previous):
    """Warp the previous alpha into this frame, admitting history only at compatible edges."""
    import cv2
    import numpy as np

    if previous is None:
        return current
    old_gray, old_alpha = previous
    height, width = gray.shape
    size = (max(8, width // 3), max(8, height // 3))
    small = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
    old_small = cv2.resize(old_gray, size, interpolation=cv2.INTER_AREA)
    # Backward flow supplies source coordinates to remap. A hard scene change
    # also resets history when the caller doesn't have an edit decision list.
    if cv2.absdiff(small, old_small).mean() > 32:
        return current
    flow = cv2.calcOpticalFlowFarneback(small, old_small, None, .5, 3, 15, 3, 5, 1.2, 0)
    flow = cv2.resize(flow, (width, height)) * np.float32([width / size[0], height / size[1]])
    y, x = np.indices(gray.shape, dtype=np.float32)
    x += flow[:, :, 0]
    y += flow[:, :, 1]
    warped = cv2.remap(old_alpha, x, y, cv2.INTER_LINEAR)
    light = cv2.remap(old_gray, x, y, cv2.INTER_LINEAR)
    valid = (x >= 0) & (x <= width-1) & (y >= 0) & (y <= height-1)
    agreement = np.maximum(0, 1 - cv2.absdiff(gray, light).astype(np.float32) / 24)
    difference = warped - current
    edge = 4 * current * (1-current)
    weight = .48 * edge * agreement * valid * np.maximum(0, 1 - abs(difference) / .32)
    return current + weight * difference


def track_video(filename, backend='auto', tracking_python=None, max_width=960, foreground_mask=None,
                matte_profile="selfie", cut_times=(), pose_framing=False):
    if matte_profile not in ("selfie","pose-consensus","pose-flow") or (matte_profile != "selfie" and foreground_mask is None):
        raise ValueError("A pose matte profile requires a foreground mask.")
    if backend not in ('auto', 'mediapipe', 'opencv', 'none'):
        raise ValueError('Tracking backend must be auto, mediapipe, opencv, or none.')
    if not isinstance(max_width, int) or not 160 <= max_width <= 1920:
        raise ValueError('Tracking max_width must be an integer from 160 to 1920.')
    if foreground_mask is not None and backend not in ('auto', 'mediapipe'):
        raise ValueError('Foreground segmentation requires MediaPipe.')
    # A venv's Python is often a symlink to the system binary, but its installed
    # packages differ. Preserve the selected environment instead of realpathing it.
    if tracking_python and os.path.abspath(tracking_python) != os.path.abspath(sys.executable):
        with tempfile.TemporaryDirectory(prefix='amv-tracking-') as tmp:
            output = Path(tmp) / 'tracking.json'
            command = [str(tracking_python), str(Path(__file__).resolve()), '--input', str(Path(filename).resolve()),
                                     '--backend', backend, '--output', str(output), '--max-width', str(max_width)]
            if foreground_mask is not None:
                command += ['--foreground-mask', str(Path(foreground_mask).resolve())]
            if matte_profile != "selfie":
                command += ["--matte-profile", matte_profile]
            if pose_framing:
                command += ["--pose-framing"]
            for cut in cut_times:
                command += ["--cut-time", str(cut)]
            result = subprocess.run(command, text=True, capture_output=True, timeout=1800)
            if result.returncode or not output.is_file():
                raise RuntimeError('Tracking worker failed: ' + result.stderr[-1600:])
            return json.loads(output.read_text(encoding='utf-8'))
    meta = probe_media(filename)
    if not meta['video']:
        raise ValueError('Tracking requires a video stream.')
    available_mp = importlib.util.find_spec('mediapipe') is not None
    available_cv = importlib.util.find_spec('cv2') is not None
    selected = ('mediapipe' if available_mp else 'opencv' if available_cv else 'none') if backend == 'auto' else backend
    warnings = []
    if foreground_mask is not None and selected != 'mediapipe':
        warnings.append('MediaPipe segmentation unavailable in auto mode; foreground mask omitted.')
        foreground_mask = None
    if selected == 'none':
        warnings.append('Tracking is unavailable or disabled; overlay uses safe-area layout, without pose claims.')
        return {'version': 1, 'backend': 'none', 'frames': [], 'processedFrames': 0, 'sourceFps': meta['fps'],
                'width': meta['width'], 'height': meta['height'], 'handSupport': False,
                'faceDetectedFrames': 0, 'handDetectedFrames': 0, 'warnings': warnings}
    if not available_cv or (selected == 'mediapipe' and not available_mp):
        raise RuntimeError('Requested tracking backend is not installed. Install requirements-tracking.txt in a tracking environment.')
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    frames, previous_head, previous_gray, features = [], None, None, None
    last_detection_time, face_count, hand_count = -9999.0, 0, 0
    last_hands = {}
    cut_frames = {round(t * meta["fps"]) for t in cut_times}
    matte_history = None
    torso = None
    pose_stride = max(1, round(meta['fps'] / 8))
    cap = cv2.VideoCapture(str(filename))
    if not cap.isOpened():
        raise RuntimeError('Cannot decode video for tracking.')
    with ExitStack() as stack:
        stack.callback(cap.release)
        face_detector = hand_detector = segmenter = portrait_segmenter = body_model = crop_model = mask_encoder = None
        pose_frames = 0
        if selected == 'mediapipe':
            cache = Path(tempfile.gettempdir()) / 'auto-motion-matplotlib'
            cache.mkdir(exist_ok=True)
            os.environ.setdefault('MPLCONFIGDIR', str(cache))
            import mediapipe as mp
            if not hasattr(mp, 'solutions'):
                raise RuntimeError('This tracking adapter requires the pinned MediaPipe Solutions API.')
            if foreground_mask is not None:
                if matte_profile in ("pose-consensus","pose-flow"):
                    body_model = stack.enter_context(mp.solutions.pose.Pose(static_image_mode=True,
                        model_complexity=1, enable_segmentation=True, smooth_segmentation=False))
                segmenter = stack.enter_context(mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=1))
                if meta["height"] > meta["width"]:
                    portrait_segmenter = stack.enter_context(mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=0))
            if pose_framing and body_model is None:
                crop_model = stack.enter_context(mp.solutions.pose.Pose(static_image_mode=True, model_complexity=1))
            # Hands and fists can resemble low-confidence faces. Require a
            # stronger face score before attaching text to a person's head.
            face_detector = stack.enter_context(mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=.75))
            hand_detector = stack.enter_context(mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=2,
                model_complexity=1, min_detection_confidence=.55, min_tracking_confidence=.55))
        else:
            face_detector = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            warnings.append('OpenCV backend tracks faces only. Hand landmarks require the MediaPipe backend.')
        index = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[1] > max_width:
                scale = max_width / frame.shape[1]
                frame = cv2.resize(frame, (max_width, max(1, round(frame.shape[0]*scale))))
            height, width = frame.shape[:2]
            pts = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            time = pts if math.isfinite(pts) and pts >= 0 and (not frames or pts > frames[-1]['time']) else index/meta['fps']
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            candidates, hands = [], []
            if selected == 'mediapipe':
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                if crop_model and (index % pose_stride == 0 or index in cut_frames):
                    torso = torso_landmarks(crop_model.process(rgb).pose_landmarks)
                if segmenter is not None:
                    if mask_encoder is None:
                        lossless = Path(foreground_mask).suffix.lower() == '.webm'
                        codec = (['-c:v', 'libvpx-vp9', '-lossless', '1', '-deadline', 'realtime', '-cpu-used', '6'] if lossless
                                 else ['-c:v', 'libx264', '-crf', '16'])
                        mask_encoder = stack.enter_context(subprocess.Popen([
                            'ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'gray',
                            '-video_size', f'{width}x{height}', '-framerate', meta['video']['avg_frame_rate'],
                            '-i', 'pipe:0', '-an', '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2',
                            *codec, '-threads', '2', '-pix_fmt', 'yuv420p',
                            str(foreground_mask)], stdin=subprocess.PIPE))
                        stack.callback(mask_encoder.stdin.close)
                    alpha = segmenter.process(rgb).segmentation_mask
                    if portrait_segmenter is not None:
                        alpha = np.minimum(alpha, portrait_segmenter.process(rgb).segmentation_mask)
                face_result = face_detector.process(rgb)
                for detection in face_result.detections or []:
                    # Enforce the threshold on returned scores too: some graph
                    # builds can still return detections below their option.
                    if not detection.score or detection.score[0] < .75:
                        continue
                    box = detection.location_data.relative_bounding_box
                    head = normalized_head([box.xmin, box.ymin, box.width, box.height], detection.score[0])
                    if head:
                        candidates.append(head)
                hand_result = hand_detector.process(rgb)
                for landmarks, handedness in zip(hand_result.multi_hand_landmarks or [], hand_result.multi_handedness or []):
                    points = [[float(p.x), float(p.y), float(p.z)] for p in landmarks.landmark]
                    if len(points) != 21 or not all(math.isfinite(v) for p in points for v in p):
                        continue
                    name = handedness.classification[0].label
                    palm = [sum(points[j][axis] for j in (0, 5, 9, 13, 17))/5 for axis in (0, 1)]
                    gesture = landmark_gesture(points)
                    current = {'id': name, 'screenSide': 'left' if palm[0] < .5 else 'right',
                               'palm': [round(v, 5) for v in palm], 'wrist': [round(v, 5) for v in points[0][:2]],
                               'indexTip': [round(v, 5) for v in points[8][:2]], 'gesture': gesture,
                               'handednessConfidence': round(handedness.classification[0].score, 4),
                               'gestureMethod': 'landmark_geometry', 'landmarks': [[round(v, 5) for v in p] for p in points]}
                    if pose_framing and gesture in ('POINT_UP', 'POINT_SIDE'):
                        current['indexDirection'] = [round(points[8][axis]-points[6][axis], 5) for axis in (0, 1)]
                    previous = last_hands.get(name)
                    continuous = previous and index-previous['index'] == 1 and distance(palm, previous['palm']) < .25
                    if continuous:
                        velocity = [(a-b)/max(.001, time-previous['time']) for a, b in zip(palm, previous['palm'])]
                        current['horizontalVelocity'] = round(velocity[0], 4)
                        current['palmVelocity'] = [round(v, 4) for v in velocity]
                        if abs(velocity[0]) > .9:
                            current['motion'] = 'SWIPE_RIGHT' if velocity[0] > 0 else 'SWIPE_LEFT'
                    since = previous['since'] if continuous and previous['gesture'] == gesture else time
                    current['stableGesture'] = gesture if time-since+1/meta['fps'] >= GESTURE_HOLD_SECONDS else 'UNKNOWN'
                    if previous and time-previous['time'] <= .2 and distance(palm, previous['palm']) < .25:
                        for anchor in ('palm', 'wrist', 'indexTip'):
                            current[anchor] = [round(.65*a+.35*b, 5) for a, b in zip(current[anchor], previous['anchors'][anchor])]
                    last_hands[name] = {'index': index, 'time': time, 'palm': palm, 'gesture': gesture, 'since': since,
                                        'anchors': {key: current[key] for key in ('palm', 'wrist', 'indexTip')}}
                    hands.append(current)
                if segmenter is not None:
                    if body_model is not None:
                        body_result = body_model.process(rgb)
                        body = body_result.segmentation_mask
                        if pose_framing:
                            torso = torso_landmarks(body_result.pose_landmarks)
                        pose_frames += int(body is not None)
                        alpha = pose_consensus(alpha, body, hands)
                    alpha = refine_matte(frame, alpha)
                    if matte_profile == "pose-flow":
                        alpha = stabilize_matte(gray, alpha, None if index in cut_frames or body is None else matte_history)
                        matte_history = (gray, alpha) if body is not None else None
                    mask_encoder.stdin.write(np.rint(alpha * 255).astype(np.uint8).tobytes())
            else:
                for x, y, w, h in face_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(35, 35)):
                    candidates.append(normalized_head([x/width, y/height, w/width, h/height], None))
            head = None
            if candidates:
                head = min(candidates, key=lambda candidate: distance(candidate['center'], previous_head['center'])) if previous_head else max(candidates, key=lambda candidate: candidate['box'][2]*candidate['box'][3])
                last_detection_time = time
                face_count += 1
            elif previous_head and features is not None and previous_gray is not None and time-last_detection_time <= .2:
                moved, status, error = cv2.calcOpticalFlowPyrLK(previous_gray, gray, features, None)
                if moved is not None and status is not None:
                    good = status.reshape(-1).astype(bool)
                    if np.count_nonzero(good) >= 4:
                        delta = np.median((moved-features).reshape(-1, 2)[good], axis=0)
                        x, y, w, h = previous_head['box']
                        head = normalized_head([x+float(delta[0])/width, y+float(delta[1])/height, w, h], None, 'optical_flow')
            head = smooth_head(head, previous_head)
            if head:
                x, y, w, h = head['box']
                mask = np.zeros_like(gray)
                mask[round(y*height):round((y+h)*height), round(x*width):round((x+w)*width)] = 255
                features = cv2.goodFeaturesToTrack(gray, maxCorners=35, qualityLevel=.01, minDistance=4, mask=mask)
            else:
                features = None
            if hands:
                hand_count += 1
            sample = {'time': round(time, 6), 'head': head, 'hands': hands}
            if pose_framing and torso:
                sample['torso'] = torso
            frames.append(sample)
            previous_head, previous_gray = head, gray
            index += 1
    if mask_encoder is not None and mask_encoder.returncode:
        raise RuntimeError('FFmpeg could not encode the foreground mask.')
    try:
        expected = int(meta['video'].get('nb_frames') or 0)
    except ValueError:
        expected = 0
    if expected and len(frames) != expected:
        raise RuntimeError(f'Tracking decoded {len(frames)} of {expected} video frames; refusing a partial track.')
    if not frames:
        raise RuntimeError('Tracking decoded no frames.')
    with Path(filename).open('rb') as media:
        digest = hashlib.file_digest(media, 'sha256').hexdigest()
    return {'version': 1, 'backend': selected, 'frames': frames, 'processedFrames': len(frames),
            'sourceFps': meta['fps'], 'width': meta['width'], 'height': meta['height'],
            **({'matteRefinement': 'guided-flow' if matte_profile == 'pose-flow' else 'guided-frame-local', 'matteProfile': matte_profile, 'poseMaskFrames':pose_frames} if mask_encoder is not None else {}),
            'handSupport': selected == 'mediapipe', 'faceDetectedFrames': face_count,
            'handDetectedFrames': hand_count, 'warnings': warnings,
            'mediaDigest': digest, 'coordinateSystem': 'normalized-video',
            'gestureEvents': gesture_events(frames, meta['fps']) if selected == 'mediapipe' else []}


def observed_pose(tracking, start, end):
    """Summarize actual samples inside a beat. Rendering follows each frame's track."""
    from bisect import bisect_left
    frames = tracking["frames"]
    first = bisect_left(frames, start, key=lambda sample: sample["time"])
    head = event = None
    observed = False
    for i in range(first, len(frames)):
        sample = frames[i]
        if sample["time"] >= end:
            break
        observed |= bool(sample["head"] or sample["hands"])
        if head is None and sample["head"]:
            head = dict(sample["head"], normalized=True, time=sample["time"])
        for hand in sample["hands"]:
            if event is None and hand.get("stableGesture") in ("POINT_UP", "POINT_SIDE", "OPEN_PALM"):
                event = dict(type=hand["stableGesture"], hand=hand["id"], time=sample["time"])
        if head and event:
            break
    return dict(trackingSource=tracking["backend"] if observed else "NO_DETECTION" if frames else "NO_TRACKING",
                headTrack=head, gestureTrigger=event or {"type":"NONE"})


def decision_pose(tracking, time):
    if not tracking['frames']:
        return {'cvSource': 'NO_TRACKING', 'headTrack': None, 'gestureTrigger': {'type': 'NONE'}}
    from bisect import bisect_left
    index = min(len(tracking['frames'])-1, bisect_left([sample['time'] for sample in tracking['frames']], time))
    sample = tracking['frames'][index]
    head = sample['head']
    return {'cvSource': tracking['backend'] if head or sample['hands'] else 'NO_DETECTION',
            'headTrack': {'normalized': True, **head} if head else None,
            'gestureTrigger': {'type': sample['hands'][0]['gesture'] if sample['hands'] else 'NONE'}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--backend', choices=['auto', 'mediapipe', 'opencv', 'none'], default='auto')
    parser.add_argument('--foreground-mask', type=Path)
    parser.add_argument('--cut-time', type=float, action='append', default=[])
    parser.add_argument('--matte-profile', choices=['selfie','pose-consensus','pose-flow'], default='selfie')
    parser.add_argument('--pose-framing', action='store_true', help='Sample shoulders and hips for medium framing.')
    parser.add_argument('--max-width', type=int, default=960)
    args = parser.parse_args()
    try:
        result = track_video(args.input, args.backend, max_width=args.max_width, foreground_mask=args.foreground_mask,
                             matte_profile=args.matte_profile, cut_times=args.cut_time, pose_framing=args.pose_framing)
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        print(json.dumps({key: value for key, value in result.items() if key != 'frames'}))
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
