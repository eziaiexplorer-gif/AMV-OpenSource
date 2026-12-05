"""Bind authored reference observations to the compiled shots of a private edit."""
from bisect import bisect_right
import json
from pathlib import Path

from media_tools import probe_media
from speech_transcription import digest_file
from talking_head_shots import entries, number, wording


DIMENSIONS = (
    "typography", "word_timing", "motion_curve", "camera", "gesture", "rotoscope",
    "broll", "grade", "sound", "hierarchy", "rhythm",
)


def write_reference_match(filename, timeline, source):
    plan = timeline["talkingHead"]["shotPlan"]
    if plan.get("version") != 2:
        raise ValueError("--reference-match requires a version 2 --shot-plan with named treatments.")
    path = Path(filename)
    score = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(score, dict) or type(score.get("version")) is not int or score["version"] != 1:
        raise ValueError("Expected a version 1 reference match score.")
    style = wording(score.get("style"), "reference style")
    reference = path.parent / wording(score.get("reference_video"), "reference video path", 4096)
    meta = probe_media(reference)
    if not meta["video"]:
        raise ValueError("Reference matching requires a video stream.")
    duration = meta["video"].get("duration")
    duration = meta["duration"] if duration in (None, "N/A") else float(duration)
    fps = timeline["fps"]
    frame_numbers = range(timeline["totalFrames"])
    treatments = {t["id"]: t for t in plan["treatments"]}
    reviewed = set()
    rows, pairs = [], []
    for beat in entries(score, "beats"):
        label = wording(beat.get("label"), "comparison beat")
        ref_time = number(beat.get("reference"), "reference seconds")
        edit_time = number(beat.get("candidate"), "edited seconds")
        if not 0 <= ref_time < duration or not 0 <= edit_time < timeline["totalFrames"] / fps:
            raise ValueError(f"{label}: comparison time outside the reference or edited video.")
        # The displayed frame owns [index / fps, (index + 1) / fps).
        frame = bisect_right(frame_numbers, edit_time, key=lambda i: i / fps) - 1
        shot_id = wording(beat.get("treatment"), "comparison treatment")
        shot = treatments.get(shot_id)
        if shot is None or not shot["startFrame"] <= frame < shot["endFrame"]:
            raise ValueError(f"{label}: edited frame {frame} is outside treatment {shot_id!r}.")
        observations = beat.get("observations")
        if not isinstance(observations, dict) or not observations or observations.keys() - set(DIMENSIONS):
            raise ValueError(f"{label}: supply observations from {', '.join(DIMENSIONS)}.")
        observations = {k: wording(v, k, 1800) for k, v in observations.items()}
        reviewed.update(observations)
        pair = dict(label=label, reference=ref_time, candidate=frame / fps)
        pairs.append(pair)
        rows.append(dict(**pair, candidateFrame=frame, treatment=shot_id,
                         requestedMode=shot["requestedMode"], effectiveMode=shot["effectiveMode"],
                         unmetPrerequisites=shot["unmetPrerequisites"], observations=observations,
                         adaptation=wording(beat.get("adaptation"), "authored adaptation", 1800)))
    if not rows:
        raise ValueError("A reference score needs at least one paired beat.")
    report = dict(version=1, style=style, referenceSha256=digest_file(reference), referenceDuration=duration,
                  candidateFps=fps, beats=rows, unreviewedDimensions=[d for d in DIMENSIONS if d not in reviewed],
                  observationOrigin="editor-authored", playbackReview="pending", ownerReview="pending")
    (source / "reference-match.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (source / "reference-pairs.json").write_text(json.dumps(pairs, ensure_ascii=False, indent=2), encoding="utf-8")
