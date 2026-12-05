"""Fit editorial crops to the observed speaker on the edited plate clock."""

from bisect import bisect_left
from statistics import median


MAX_CROP = 2.1


def crop_key(stage, source, scale, left, top):
    """Translate a source-normalized crop into the compositor's cover anchor."""
    ratio = source["width"] / source["height"]
    width = max(stage["width"], stage["height"] * ratio)
    height = width / ratio
    if scale <= 1.001:
        return dict(scale=1, anchor=[.5, .5], openness=0)
    anchor = [max(0, min(1, (position * scale - (1 - visible / cover) / 2) / (scale - 1)))
              for position, visible, cover in ((left, stage["width"], width),
                                               (top, stage["height"], height))]
    return dict(scale=round(scale, 5), anchor=[round(a, 5) for a in anchor], openness=0)


def crop_size(stage, source, scale):
    ratio = source["width"] / source["height"]
    width = max(stage["width"], stage["height"] * ratio)
    return stage["width"] / (width * scale), stage["height"] * ratio / (width * scale)


def subject_crop(stage, source, samples, *, point=False, base_scale=MAX_CROP):
    heads = [sample["head"] for sample in samples if sample.get("head")]
    aspect = (source["width"] / source["height"]) / (stage["width"] / stage["height"])
    if not heads or len(heads) < .7 * len(samples) or not .80 <= aspect <= 1.25:
        return None
    x, y, w, h = [median(axis) for axis in zip(*(head["box"] for head in heads))]
    crown = y - .31 * h
    torso = [sample["torso"] for sample in samples if sample.get("torso")]
    if torso and len(torso) >= .35 * len(samples):
        # A seated pelvis stays below a higher torso crop across the shot.
        seated = sum(bool(p.get("seated")) for p in torso) >= .5 * len(torso)
        beltline = .45 if seated else .16
        bottom = median(p["hipY"] - beltline * (p["hipY"] - p["shoulderY"]) for p in torso)
        basis = "tracked-seated-torso" if seated else "tracked-shoulders-hips"
    else:
        bottom = y + h * 3.2
        basis = "face-proportions-estimate"
    bottom = min(.99, max(y + h * 1.65, bottom))
    unit_w, unit_h = crop_size(stage, source, 1)
    scale = min(base_scale, max(1, unit_h * .85 / max(.12, bottom - crown)))
    left = x + w / 2
    if point:
        points = [hand[key] for sample in samples for hand in sample.get("hands", [])
                  if hand.get("gesture") in ("POINT_UP", "POINT_SIDE") or
                     hand.get("handednessConfidence", 0) >= .75
                  for key in ("indexTip", "wrist", "palm")
                  if hand.get(key) and hand[key][1] < bottom]
        if not points:
            return None
        lo, hi = min(x-.16*w, min(p[0] for p in points)), max(x+1.16*w, max(p[0] for p in points))
        top = min(crown, min(p[1] for p in points))
        left = (lo + hi) / 2
        scale = min(scale, base_scale * .95, unit_w / max(.12, hi-lo+.065),
                    unit_h / max(.12, bottom-top+.06))
        if scale < max(1, base_scale * .76):
            return None
    width, height = crop_size(stage, source, scale)
    left = max(0, min(1-width, left-width/2))
    top = max(0, min(1-height, bottom-height))
    # Fit at the extent of the actual eye-line movement, with an extra crown margin.
    top = min(top, max(0, min(head["box"][1] - .45*head["box"][3] for head in heads)-.016))
    return crop_key(stage, source, scale, left, top), basis, round(top+height, 4)


def editorial_camera(timeline, report, style, points=()):
    """Build stable shot crops, with a reserved widening or emphasis per observation."""
    fps, total = timeline["fps"], timeline["totalFrames"]
    stage, source = timeline["safeZones"], timeline["sourceVideo"]
    samples = timeline.get("tracking", {}).get("frames", [])
    times = [s["time"] for s in samples]

    def within(lo, hi):
        return samples[bisect_left(times, lo/fps):bisect_left(times, hi/fps)]

    segments = sorted({0, total, *(f for f in report["cutFrames"] if 0 < f < total)})
    if not samples:
        return None
    shots, framing = [], []
    next_move = 0
    for lo, hi in zip(segments, segments[1:]):
        evidence = within(lo, hi)
        fitted = subject_crop(stage, source, evidence)
        base, basis, edge = fitted if fitted else (dict(scale=1, anchor=[.5, .5], openness=1),
                                                    "unverified-contain", None)
        keys = {lo: base, hi: base}
        moves = []
        if fitted:
            for start, end in points:
                if not lo < start < end <= hi:
                    continue
                # Frame the displayed gesture and leave the approach and drop
                # to the eased camera move. Transient wrists can otherwise
                # force the entire shot wide or suppress a usable point.
                onset_pad = min(round(.07*fps), (end-start)//6)
                release_pad = min(round(.22*fps), (end-start)//4)
                window = within(start + onset_pad, end - release_pad)
                wide = subject_crop(stage, source, window, point=True, base_scale=base["scale"])
                if not wide or start in keys or (end in keys and end != hi):
                    continue
                before, after = max(lo, start-round(.31*fps)), min(hi, end+round(.42*fps))
                if any(before < f < after for f in keys):
                    continue
                keys.update({before:base, start:wide[0], end:wide[0]})
                if after > end:
                    keys[after] = base
                moves.append({"startFrame":start, "endFrame":end, "reason":"tracked-point", "scale":wide[0]["scale"]})
            intense = style in ("TH-01", "TH-05")
            attack, hold, release = [max(1, round(v*fps)) for v in
                                     ((.20, .22, .34) if intense else (.31, .29, .43))]
            for beat in report["beats"]:
                if not beat["framingClear"] or beat["editorialCandidate"] not in ("camera-review", "typography"):
                    continue
                for apex in beat["energyRiseFrames"]:
                    start, stop = apex-attack, apex+hold+release
                    if (start < max(lo, next_move, beat["startFrame"]) or stop > min(hi, beat["endFrame"])
                            or any(start <= f <= stop for f in keys)):
                        continue
                    zoom = min(MAX_CROP, base["scale"]*(1.10 if intense else 1.07))
                    focus = within(start, stop)
                    if not focus or zoom < base["scale"]+.035:
                        break
                    width, height = crop_size(stage, source, zoom)
                    fx, fy = beat["focusAnchor"]
                    center = min(edge-height, fy-.31*height)
                    punch = crop_key(stage, source, zoom, max(0, min(1-width, fx-width/2)),
                                     max(0, min(1-height, center)))
                    keys.update({start:base, apex:punch, apex+hold:punch, stop:base})
                    moves.append({"startFrame":start, "apexFrame":apex, "endFrame":stop,
                                  "reason":"speech-attack", "scale":punch["scale"]})
                    next_move = stop + round(2.0*fps)
                    break
        shots.append(dict(start=lo/fps, end=hi/fps, max_scale=MAX_CROP,
                          keyframes=[dict(key, at=f/fps, easing="glide") for f,key in sorted(keys.items())]))
        framing.append(dict(startFrame=lo, endFrame=hi, basis=basis, baseScale=base["scale"],
                            targetSourceBottom=edge, moves=sorted(moves, key=lambda m:m["startFrame"])))
    report["framing"] = framing
    return shots
