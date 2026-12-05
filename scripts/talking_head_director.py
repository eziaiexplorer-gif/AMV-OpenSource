"""Prepare a conservative speaker draft and private evidence for editorial review."""

from pathlib import Path
import re
from statistics import median
from tempfile import TemporaryDirectory

from audio_analysis import beat_frames, frame_envelope
from media_tools import run_media
from talking_head_shots import compose_plan, direct_beat


def speaker_draft(timeline, report=None):
    fps, end = timeline["fps"], timeline["totalFrames"]
    beats = (report or {}).get("beats", [])
    treatments = []
    for index, scene in enumerate(timeline["scenes"], 1):
        direction = direct_beat(scene, fps)
        item = dict(id=f"draft-beat-{index}", start=scene["startFrame"]/fps, end=scene["endFrame"]/fps,
                    mode="speaker", caption_band="tracked", caption_design="editorial", sourceQuote=scene["narration"][:120].rsplit(None, 1)[0]
                    if len(scene["narration"]) > 120 else scene["narration"],
                    reason="Preserve the speaker and use readable phrase-level typography.")
        if direction["treatment"] == "phrase" and not _NEGATION.search(scene["narration"]):
            beat = beats[index-1] if index <= len(beats) else {}
            rec = caption_recommendation(scene, direction, "typography", beat.get("energyRiseFrames", []))
            item["caption_accent"] = rec["caption_accent"] if rec else direction["labels"][0].split()[0][:24]
            if rec and beat.get("editorialCandidate") == "typography":
                item.update(caption_design=rec["caption_design"], caption_layout=rec["caption_layout"])
            item["caption_motion"] = dict(enter_ms=165, exit_ms=105, lift_em=.13, stagger_ms=22,
                                          accent="underline", gradient=["#fef4de", "#ddc8ff"])
        treatments.append(item)

    def key(frame, scale, anchor=None):
        return dict(at=frame/fps, scale=scale, anchor=anchor or [.5,.5], openness=1, easing="glide")

    keys = [key(0, 1)]
    next_push = 0
    for beat in beats:
        if beat["editorialCandidate"] != "camera-review" or not beat["framingClear"]:
            continue
        lo, hi = beat["startFrame"], beat["endFrame"]
        if any(lo < cut < hi for cut in report["cutFrames"]):
            continue
        attack, hold, release = (max(1, round(seconds*fps)) for seconds in (.30, .24, .45))
        apex = next((p for p in beat["energyRiseFrames"] if p-attack >= max(lo,next_push)
                     and p+hold+release <= hi), None)
        if apex is None:
            continue
        if keys[-1]["at"] < (apex-attack)/fps:
            keys.append(key(apex-attack, 1))
        focus = beat.get("focusAnchor")
        keys.extend([key(apex, 1.04, focus), key(apex+hold, 1.04, focus), key(apex+hold+release, 1)])
        beat["automaticCamera"] = dict(apexFrame=apex, scale=1.04)
        next_push = apex + hold + release + round(3*fps)
    if keys[-1]["at"] < end/fps:
        keys.append(key(end, 1))
    camera = dict(start=0, end=end/fps, keyframes=keys)
    return compose_plan({"treatments": treatments, "camera": [camera]},
                        dict(title="", camera=[dict(startFrame=0, endFrame=end, scale=1)], broll=[], sfx=[]),
                        timeline)


_TOPIC = re.compile(r"^\s*(selanjutnya|berikutnya|sekarang|beralih|next|now|moving on)\b", re.I)
_QUESTION = re.compile(r"^\s*(?:tapi pernah|percaya|bagaimana|kenapa|why|how)\b", re.I)
_SPATIAL = re.compile(r"\b(3d|tiga dimensi|three dimensions|sumbu|axis)\b", re.I)
_DEMO = re.compile(r"\b(contohnya|misalnya|lihat ini|perhatikan|for example|look at)\b", re.I)
_NEGATION = re.compile(r"\b(tidak|tak|bukan|jangan|tanpa|gak|nggak|no|not|never|don't)\b", re.I)
_ACTION = {"POINT_UP", "POINT_SIDE", "SWIPE_LEFT", "SWIPE_RIGHT", "TWO_HAND_SPREAD"}
_DEICTIC = re.compile(r"\b(ini|itu|sini|sana|this|that|here|there)\b", re.I)
_SPATIAL_ACTION = re.compile(r"\b(putar\w*|rotas\w*|berputar|sisi|kedalaman|rotate|depth|behind)\b", re.I)


def recommend_beat(scene, direction, gestures, head_travel, peaks, previous, fps):
    """Suggest an edit with a stated purpose. Complex artwork remains a director decision."""
    text = scene["narration"].strip()
    duration = (scene["endFrame"] - scene["startFrame"]) / fps
    candidate, reason = "speaker", "The speaker carries this statement."
    context = scene["startFrame"]
    if (text.endswith("?") and _QUESTION.match(text) and duration >= 1.25 and peaks and not gestures
            and head_travel and max(head_travel) <= .05):
        candidate, reason = "camera-review", "A measured vocal attack supports the direct question."
    elif _NEGATION.search(text):
        reason = "Retain the complete spoken qualification."
    elif direction["treatment"] == "flow":
        candidate, reason = "diagram", "Two spoken endpoints establish a visible relation."
    elif duration >= 1 and _SPATIAL.search(text) and _SPATIAL_ACTION.search(text):
        candidate, reason = "3d-diagram", "Show the described change of axis, side or depth."
    elif duration >= 1 and any(g["type"] in _ACTION for g in gestures) and (_DEICTIC.search(text) or _DEMO.search(text)):
        candidate, reason = "gesture-illustration", "A measured gesture coincides with a spoken reference to an object."
    elif duration >= 1 and _DEMO.search(text) and len(text.split()) >= 4:
        candidate, reason = "b-roll", "A concrete example can carry an explanatory insert."
        if previous and previous["sourceQuote"].rstrip().endswith("?"):
            context = previous["startFrame"]
            reason = "The example answers the preceding question. Show its subject during the answer."
    elif direction["treatment"] == "phrase":
        candidate, reason = "typography", direction["reason"]
    elif peaks and duration >= 1.25 and head_travel and max(head_travel) <= .05 and _TOPIC.match(text) and not gestures:
        candidate, reason = "camera-review", "Topic boundary and vocal attack coincide while the tracked head is steady."
    if previous and candidate in {"diagram", "3d-diagram", "b-roll", "gesture-illustration"}:
        if previous["editorialCandidate"] == candidate:
            return "speaker", "Return to the face after the preceding illustration.", previous["startFrame"]
    return candidate, reason, context


def caption_recommendation(scene, direction, candidate, peaks):
    """Give a supported typography beat an editable hierarchy, without changing timing."""
    if candidate != "typography" or direction["treatment"] != "phrase" or _NEGATION.search(scene["narration"]):
        return None
    words = scene["narration"].split()
    accent = direction["labels"][0].split()[0]
    basis = "editorial-phrase"
    if scene.get("captionTiming") == "supplied":
        stressed = [w["word"] for w in scene.get("wordTokens", [])
                    if w.get("timestampOrigin", "supplied") == "supplied" and w["word"] in words
                    and 0 < len(w["word"]) <= 24 and any(w["startFrame"] <= f < w["endFrame"] for f in peaks)]
        if len(stressed) == 1:
            accent, basis = stressed[0], "supplied-word-energy"
    if not 0 < len(accent) <= 24 or not any(c.isalnum() for c in accent):
        return None
    at_edge = accent.rstrip(".?!") in (words[0].rstrip(".?!"), words[-1].rstrip(".?!"))
    layout = "headline" if len(words) <= 5 and at_edge else "inline"
    return dict(caption_design="display", caption_accent=accent, caption_layout=layout, basis=basis)


def clear_for_push(samples, lo, hi, fps, track):
    """Allow the small centered push only with continuous, interior subject observations."""
    if not samples or track.get("backend") != "mediapipe" or not track.get("sourceFps"):
        return False
    gap = 1.5 / track["sourceFps"]
    times = [lo/fps, *(s["time"] for s in samples), hi/fps]
    if any(b-a > gap for a,b in zip(times,times[1:])):
        return False
    for sample in samples:
        head = sample.get("head")
        if not head or not head.get("box"):
            return False
        x, y, w, h = head["box"]
        if min(x-.24*w, y-.40*h, 1-x-1.24*w, 1-y-1.12*h) < .06:
            return False
        for hand in sample.get("hands", []):
            for anchor in ("indexTip", "wrist", "palm"):
                point = hand.get(anchor)
                if not point or min(point[0], point[1], 1-point[0], 1-point[1]) < .08:
                    return False
    return True


def edited_audio_peaks(plate, fps, total):
    with TemporaryDirectory(prefix="amv-director-audio-") as tmp:
        voice = Path(tmp) / "voice.wav"
        run_media(["ffmpeg", "-v", "error", "-nostdin", "-i", str(plate), "-map", "0:a:0",
                   "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(voice)])
        return beat_frames(frame_envelope(voice, fps, total), fps)


def editorial_evidence(timeline, plate, *, authored):
    fps, total = timeline["fps"], timeline["totalFrames"]
    edl, track = timeline["talkingHead"], timeline["tracking"]
    segments = edl["ffmpegProcessing"]["timeMap"]
    cuts = [round(seg["outputStart"]*fps) for seg in segments[1:]]
    guard = round(.12*fps)
    peaks = [frame for frame in edited_audio_peaks(plate, fps, total)
             if all(abs(frame-cut) > guard for cut in cuts)]
    events = []
    if track.get("backend") == "mediapipe":
        for event in track.get("gestureEvents", []):
            lo, hi = round(event["onset"]*fps), round(event["end"]*fps)
            if 0 <= lo < hi <= total and all(not lo <= cut < hi for cut in cuts):
                events.append(dict(id=event["id"], type=event["type"], startFrame=lo, endFrame=hi))
    beats = []
    poses = iter(track.get("frames", []))
    pose = next(poses, None)
    for scene in timeline["scenes"]:
        lo, hi, text = scene["startFrame"], scene["endFrame"], scene["narration"]
        direction = direct_beat(scene, fps)
        topic = _TOPIC.match(text)
        gestures = [event for event in events if lo <= event["startFrame"] and event["endFrame"] <= hi]
        emphasis = [p for p in peaks if lo <= p < hi]
        samples = []
        while pose and round(pose["time"]*fps) < hi:
            if round(pose["time"]*fps) >= lo:
                samples.append(pose)
            pose = next(poses, None)
        centers = [s["head"]["center"] for s in samples if s.get("head")]
        head_travel = [round(max(axis)-min(axis), 4) for axis in zip(*centers)] if len(centers) >= 2 else None
        candidate, reason, context = recommend_beat(scene, direction, gestures, head_travel,
                                                    emphasis, beats[-1] if beats else None, fps)
        clear = clear_for_push(samples, lo, hi, fps, track)
        focus = None
        if clear:
            # One composition per beat avoids chasing noisy landmarks. Include
            # the palms during observed gesture beats so the push retains the act.
            centers_of_action = []
            for sample in samples:
                points = [sample["head"]["center"]]
                if gestures:
                    points.extend(hand["palm"] for hand in sample.get("hands", []))
                centers_of_action.append([(min(axis)+max(axis))/2 for axis in zip(*points)])
            focus = [round(median(axis), 4) for axis in zip(*centers_of_action)]
        beats.append(dict(startFrame=lo, endFrame=hi, sourceQuote=text,
                          automaticTreatment=None if authored else "speaker",
                          captionRecommendation=caption_recommendation(scene, direction, candidate, emphasis),
                          editorialCandidate=candidate, decisionReason=reason, contextStartFrame=context, gestureCandidates=gestures,
                          energyRiseFrames=emphasis, headCenterTravel=head_travel,
                          framingClear=clear, focusAnchor=focus,
                          topicCue=topic.group(1) if topic else None))
    review = edl["captionReview"]
    return dict(version=1, clock=dict(fps=fps, sourceDigest=track["sourceDigest"],
                                     timeMapDigest=track["timeMapDigest"], timebase="edited"),
                captionStatus=review["reviewStatus"], cutFrames=cuts,
                treatmentOrigin="supplied-shot-plan" if authored else "engine-draft",
                silenceIntervalsDetected=edl["ffmpegProcessing"]["silenceIntervalsDetected"],
                evidence=dict(energy="RMS transients in edited audio", topic="lexical candidate",
                              gesture="detected pose events", expression="requires visual review",
                              choices="editorial candidates require review"), beats=beats)
