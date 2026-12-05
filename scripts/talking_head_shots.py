"""Stage authored shots on the edited talking-head timeline."""
import json
import math
import re
from pathlib import Path
import shutil

from editorial_drawing import drawing
from media_tools import probe_media


TREATMENTS = {"speaker", "clean", "smart-roto-hook", "paper-kinetic-whip", "editorial-split", "notebook-pip", "contextual-3d"}
TEXT_STYLES = {"lime", "orchid", "lilac", "newsprint", "red-pencil"}


def number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"Shot {label} must be a finite number.")
    return value


def wording(value, label, limit=240):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"Shot {label} must be nonempty text up to {limit} characters.")
    return value.strip()


def choice(value, options, label):
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"Unknown {label}: {value!r}.")
    return value


def entries(plan, key):
    items = plan.get(key, [])
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError(f"Shot {key} must be a list of objects.")
    return items


def normalized_words(value):
    return " ".join(re.findall(r"[^\W_]+", value.casefold()))


def paired_points(events):
    """Only the simultaneous, independently observed portion of two upward points."""
    points = [e for e in events if e["type"] == "POINT_UP"]
    for left in (e for e in points if e["hands"] == ["Left"]):
        for right in (e for e in points if e["hands"] == ["Right"]):
            start, end = max(left["onset"], right["onset"]), min(left["end"], right["end"])
            if end - start >= .065:
                yield dict(type="PAIRED_POINT", hands=["Left", "Right"], anchor="indexTip",
                           onset=start, end=end, id=left["id"] + "+" + right["id"],
                           source="simultaneous-index-observations", status="stable")


def measured_reveal(match, cue, timeline, *, require_onset=False):
    """Bind one semantic hand observation inside the requested source and edit windows."""
    if not isinstance(match, dict):
        raise ValueError("Measured reveal requires a match selector.")
    kinds = {"POINT_UP","POINT_SIDE","OPEN_PALM"}
    if require_onset:
        kinds.update({"SWIPE_LEFT","SWIPE_RIGHT","TWO_HAND_SPREAD","PAIRED_POINT"})
    kind = choice(match.get("type"), kinds, "reveal gesture")
    paired = kind in {"TWO_HAND_SPREAD", "PAIRED_POINT"}
    hand = choice(match.get("hand"), {"Both"} if paired else {"Left", "Right"}, "hand")
    ids = ["Left","Right"] if paired else [hand]
    anchor = "indexTip" if kind in {"POINT_UP","POINT_SIDE","PAIRED_POINT"} else "palm"
    threshold = number(match.get("minConfidence"), "hand confidence")
    source = match.get("source")
    if (match.get("anchor") != anchor or not 0 <= threshold <= 1 or not isinstance(source,list)
            or len(source) != 2 or not 0 <= number(source[0],"source start") < number(source[1],"source end")):
        raise ValueError("Invalid gesture source interval, anchor or confidence.")
    tracking = timeline.get("tracking", {})
    for key in ("mediaDigest", "timeMapDigest"):
        if not isinstance(match.get(key), str) or not re.fullmatch(r"[a-f0-9]{64}", match[key]):
            raise ValueError("Measured reveal needs media and edit digests.")
        if tracking.get(key) != match[key]:
            return None, None
    start, end = (cue[k] / timeline["fps"] for k in ("startFrame","endFrame"))
    segments = timeline.get("talkingHead", {}).get("ffmpegProcessing", {}).get("timeMap", [])
    # A gesture cannot carry motion across a cut. Require both clocks to agree.
    if not any(seg["sourceStart"]-1e-6 <= source[0] < source[1] <= seg["sourceEnd"]+1e-6
               and all(abs(t - seg["outputStart"] - (s-seg["sourceStart"])) <= .5/timeline["fps"]+1e-6
                       for t,s in zip((start,end),source)) for seg in segments):
        return None, None
    matches = []
    events = tracking.get("gestureEvents", [])
    for e in paired_points(events) if kind == "PAIRED_POINT" else events:
        if e["type"] != kind or e["hands"] != ids or e["anchor"] != anchor:
            continue
        if require_onset and not start <= e["onset"] + 1e-6 < end:
            continue
        lo, hi = max(start,e["onset"]), min(end,e["end"])
        scores = [h["handednessConfidence"] for frame in tracking["frames"] if lo <= frame["time"] < hi
                  for h in frame["hands"] if h["id"] in ids and "handednessConfidence" in h]
        if scores and min(scores) >= threshold:
            matches.append((dict(e,onset=lo,end=hi),min(scores)))
    return matches[0] if len(matches) == 1 else (None,None)


def gesture_motion(item, cue, timeline):
    """Compile trigger and release once on the edited clock, within one EDL segment."""
    phase = choice(item.get("phase"), {"onset","apex"}, "gesture phase")
    target = choice(item.get("target"), {"follow","pin"}, "gesture target")
    hold = number(item.get("hold_ms",0), "pin hold")
    offset = item.get("offset")
    if not 0 <= hold <= 500 or (target == "follow" and hold):
        raise ValueError("Only pinned targets can hold for up to 500 ms.")
    if not isinstance(offset,list) or len(offset) != 2 or any(abs(number(v,"gesture offset")) > .35 for v in offset):
        raise ValueError("Gesture offset needs two normalized plate distances within ±0.35.")
    drive = choice(item.get("drive", "clock"), {"clock", "travel"}, "graphic drive")
    directional = item.get("require_direction", False)
    if type(directional) is not bool or (directional and (target != "pin" or not any(offset))):
        raise ValueError("Directional graphics need a pinned index target and a nonzero offset.")
    event, confidence = measured_reveal(item.get("match"), cue, timeline, require_onset=True)
    result = dict(action="motion", target=target, phase=phase, offset=offset, enabled=False,
        unmetPrerequisites=["No unique continuous observation in the supplied source and edit windows."])
    if directional:
        if item["match"]["type"] not in ("POINT_UP", "POINT_SIDE"):
            raise ValueError("Directional graphics require one observed index point.")
        result["requireDirection"] = True
    if not event:
        return result
    fps, track = timeline["fps"], timeline["tracking"]
    observations = []
    for sample in track["frames"]:
        if not event["onset"]-1e-6 <= sample["time"] < event["end"]-1e-6:
            continue
        hands = [h for h in sample["hands"] if h["id"] in event["hands"]]
        if (sorted(h["id"] for h in hands) != sorted(event["hands"]) or
                any(not h.get(event["anchor"]) or h.get("handednessConfidence", -1) < item["match"]["minConfidence"]
                    for h in hands)):
            break
        if observations and sample["time"] - observations[-1][0] > 1.5/track["sourceFps"]:
            break
        tips = [h[event["anchor"]] for h in hands]
        center = [sum(v) / len(tips) for v in zip(*tips)]
        span = abs(tips[0][0]-tips[-1][0])
        observations.append((sample["time"], center, hands[0]["wrist"], span))
    if not observations or abs(observations[0][0]-event["onset"]) > .51/track["sourceFps"]:
        return result
    # A point peaks at maximum reach along its measured pointing axis; for
    # an up-point or lifting palm, vertical height defines the apex.
    axis = 0 if event["type"] == "POINT_SIDE" else 1
    middle = observations[len(observations)//2]
    sign = 1 if axis == 0 and middle[1][0] >= middle[2][0] else -1
    def extent(sample):
        kind = event["type"]
        if kind in {"PAIRED_POINT","TWO_HAND_SPREAD"}:
            return sample[3]
        if kind in {"SWIPE_LEFT","SWIPE_RIGHT"}:
            return sample[1][0] * (1 if kind == "SWIPE_RIGHT" else -1)
        return sign * sample[1][axis]

    peak = max(observations, key=extent)
    trigger = peak if phase == "apex" else observations[0]
    onset, apex, start = [round(v*fps) for v in (observations[0][0], peak[0], trigger[0])]
    release = min(cue["endFrame"], round((observations[-1][0]+1/track["sourceFps"])*fps))
    finish = min(cue["endFrame"], release+round(hold*fps/1000))
    if finish <= start:
        return result
    if drive == "travel":
        distance = extent(peak) - extent(observations[0])
        if distance < .025 or phase != "onset":
            return result
        # Bake displacement on the edited frame clock. Pin holds the release value.
        from bisect import bisect_right
        times = [o[0] for o in observations]
        result["travel"] = []
        for frame in range(start, finish):
            index = max(0, bisect_right(times, frame/fps + 1e-6)-1)
            displacement = (extent(observations[index]) - extent(observations[0])) / distance
            result["travel"].append(round(max(0, min(1, displacement)), 4))
    result.update(enabled=True, unmetPrerequisites=[], event=event, eventId=event["id"], confidence=confidence,
        onsetFrame=onset, apexFrame=apex, triggerFrame=start, releaseFrame=release, endFrame=finish,
        pinnedAnchor=trigger[1], boundedByWindow=finish==cue["endFrame"])
    return result


def caption_pages(text, start, end, budget):
    pages, page = [], []
    for word in text.split():
        if page and sum(map(len, page)) + len(page) + len(word) > budget:
            pages.append(page)
            page = []
        page.append(word)
    pages.append(page)
    if end - start < len(pages):
        raise ValueError("Caption interval is too short for all its pages.")
    weights = [sum(map(len, words)) for words in pages]
    cursor, weight = start, 0
    for i, words in enumerate(pages):
        weight += weights[i]
        stop = min(end-len(pages)+i+1, max(cursor+1, start+round((end-start)*weight/sum(weights))))
        yield cursor, stop, words
        cursor = stop


def select_visual(cue, assets, placement):
    """Route an editor-grounded semantic beat among local candidate illustrations."""
    intent = cue.get("visual_intent")
    if intent is None:
        return choice(cue.get("asset_id"), assets, "cue asset")
    if "asset_id" in cue or not isinstance(intent, dict):
        raise ValueError("Choose a visual intent or one explicit asset.")
    subject = normalized_words(wording(intent.get("subject"), "illustrated subject"))
    if not subject or f" {subject} " not in f" {normalized_words(wording(cue.get('sourceQuote'), 'sourceQuote'))} ":
        raise ValueError("Illustrated subject must appear in the selected quotation.")
    priority = {"structure": ["edit-layers", "drawing"], "sequence": ["drawing", "process"],
                "compare": ["drawing"], "transfer": ["drawing"], "detail": ["drawing", "edit-layers"]}
    relation = choice(intent.get("relation"), priority, "visual relation")
    candidates = intent.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("A visual intent needs candidate asset IDs.")
    for candidate in candidates:
        choice(candidate, assets, "candidate asset")
    for template in priority[relation]:
        if placement == "insert" and template != "drawing":
            continue
        for candidate in candidates:
            if assets[candidate]["template"] == template:
                return candidate
    raise ValueError("No compatible illustration for the selected relation and placement.")


def compose_plan(plan, result, timeline):
    fps, total = timeline["fps"], timeline["totalFrames"]
    scenes = timeline["scenes"]
    transcript = " " + normalized_words(" ".join(s["narration"] for s in scenes)) + " "
    has_mask = bool(timeline.get("sourceVideo", {}).get("foregroundMask"))
    result.update(version=2, treatments=[], assets={}, cues=[], gestureBindings=[], captionPhrases=[])

    def context(item):
        quote = wording(item.get("sourceQuote"), "sourceQuote")
        phrase = normalized_words(quote)
        if not phrase or f" {phrase} " not in transcript:
            raise ValueError("Shot sourceQuote must appear in the edited transcript.")
        return {"sourceQuote": quote, "reason": wording(item.get("reason"), "reason")}

    def identify(item, seen):
        name = wording(item.get("id"), "id", 52)
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", name) or name in seen:
            raise ValueError(f"Invalid or duplicated shot id {name!r}.")
        seen.add(name)
        return name

    def interval(item, previous):
        start, end = (round(number(item.get(key), key) * fps) for key in ("start", "end"))
        if not 0 <= start < end <= total:
            raise ValueError("Shot interval lies outside the edited timeline.")
        if previous > start:
            raise ValueError("Shot intervals overlap or are unordered on the same layer.")
        return start, end

    reviewed = []
    for item in entries(plan, "depth_review"):
        start, end = interval(item, reviewed[-1]["endFrame"] if reviewed else 0)
        reviewed.append(dict(startFrame=start, endFrame=end,
            status=choice(item.get("status"), {"reviewed", "partial", "blocked"}, "depth review"),
            reason=wording(item.get("reason"), "depth decision")))
    if "depth_review" in plan:
        result["depthReview"] = reviewed

    def depth_issues(start, end):
        if not has_mask:
            return ["No foreground mask on the edited footage."]
        info = timeline["sourceVideo"].get("foregroundMaskInfo", {})
        if "sourceStartFrame" in info:
            # Same quarter-frame sampling as the composition runtime.
            first = math.floor((start+.25)*info["fps"]/fps + 1e-6)
            last = math.floor((end-.75)*info["fps"]/fps + 1e-6)
            if not info["sourceStartFrame"] <= first <= last < info["sourceStartFrame"]+info["frames"]:
                return ["Shot extends outside measured foreground mask coverage."]
        if "depth_review" in plan and not any(r["startFrame"] <= start and end <= r["endFrame"]
                and r["status"] == "reviewed" for r in reviewed):
            return ["Matte lacks a reviewed interval covering this shot."]
        return []

    def precise(start, end):
        covered = [s for s in scenes if s.get("startFrame", 0) < end and s.get("endFrame", total) > start]
        return bool(covered) and all(s.get("captionTiming") != "estimated" and s.get("captionHighlight", True)
            and s.get("wordTokens") and all(w.get("timestampOrigin") != "estimated" for w in s["wordTokens"])
            for s in covered)

    phrases = entries(plan, "caption_phrases")
    if phrases:
        source = " ".join(wording(item.get("text"), "caption phrase", 320) for item in phrases).split()
        if source != " ".join(scene["narration"] for scene in scenes).split():
            raise ValueError("Estimated caption phrases must reproduce the owner's transcript in order.")
        previous = 0
        for index, item in enumerate(phrases):
            start, end = interval(item, previous)
            previous = end
            budget = 46 if timeline.get("safeZones", {}).get("width",1080) <= 1080 else 72
            accent = wording(item["accent"], "phrase accent", 24) if "accent" in item else None
            if accent and (not normalized_words(accent) or normalized_words(accent) not in normalized_words(item["text"]).split()):
                raise ValueError("Phrase accent must select one word in its text.")
            for lo, hi, page in caption_pages(item["text"], start, end, budget):
                words = [dict(id=f"phrase-{index}-{lo}-{i}", word=word, startFrame=lo, endFrame=hi,
                              timestampOrigin="estimated") for i, word in enumerate(page)]
                compiled = dict(startFrame=lo, endFrame=hi, words=words)
                if accent:
                    compiled["accent"] = accent
                result["captionPhrases"].append(compiled)
        if any(scene.get("captionTiming") != "estimated" and scene.get("captionHighlight", True) for scene in scenes):
            result["captionPhrases"] = []
            result["captionPhraseStatus"] = "Source word timing takes precedence."
        else:
            result["captionPhraseStatus"] = "Editorial estimate with no word highlight."

    seen, previous = set(), 0
    for item in entries(plan, "treatments"):
        name = identify(item, seen)
        mode = choice(item.get("mode"), TREATMENTS, "mode")
        start, end = interval(item, previous)
        previous = end
        title = wording(item["title"], "title", 66) if "title" in item else ""
        accent = wording(item["accent"], "accent", 32) if "accent" in item else ""
        if accent and accent not in title:
            raise ValueError("Shot accent must select literal glyphs in the treatment title.")
        colors = item.get("gradient")
        if colors is not None and (not isinstance(colors, list) or len(colors) != 2 or
                any(not isinstance(c, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", c) for c in colors)):
            raise ValueError("Shot gradient needs two hex colors.")
        unmet = depth_issues(start, end) if mode == "smart-roto-hook" else []
        production = result.get("productionStyle")
        treatment = dict(id=name, startFrame=start, endFrame=end, requestedMode=mode,
                         effectiveMode=("speaker" if production else "clean") if unmet else mode, unmetPrerequisites=unmet,
                         textStyle=choice(item.get("text_style_id", "lilac"), TEXT_STYLES, "text_style_id"),
                         transition=choice(item.get("transition", "settle"), {"settle", "whip", "hold"}, "transition"),
                         title=title, accent=accent, gradient=colors, **context(item))
        if production and unmet:
            treatment.update(title="", accent="")
        caption_controls = mode == "speaker" or bool(production)
        if "caption_scale" in item:
            scale = number(item["caption_scale"], "caption scale")
            if not caption_controls or not .85 <= scale <= 1.18:
                raise ValueError("Speaker caption scale must be between 0.85 and 1.18.")
            treatment["captionScale"] = scale
        if "caption_band" in item:
            if not caption_controls:
                raise ValueError("Caption band applies to speaker framing.")
            treatment["captionBand"] = choice(item["caption_band"], {"upper","lower","tracked"}, "caption band")
        if "caption_design" in item:
            if not caption_controls:
                raise ValueError("Caption design applies to speaker framing.")
            treatment["captionDesign"] = choice(item["caption_design"], {"editorial", "display"}, "caption design")
        if "caption_layout" in item:
            if not caption_controls:
                raise ValueError("Headline captions require speaker framing.")
            treatment["captionLayout"] = choice(item["caption_layout"], {"inline","headline"}, "caption layout")
        if "caption_reveal" in item:
            treatment["captionReveal"] = choice(item["caption_reveal"], {"phrase","word","auto"}, "caption reveal")
        if "word_entrance" in item:
            treatment["wordEntrance"] = choice(item["word_entrance"], {"fade","slide","pop"}, "word entrance")
        if "caption_motion" in item:
            m = item["caption_motion"]
            if not isinstance(m, dict):
                raise ValueError("Caption motion needs an object.")
            enter, leave, lift = (number(m.get(k), k) for k in ("enter_ms","exit_ms","lift_em"))
            if not 0 < enter <= 500 or not 0 < leave <= 350 or not 0 <= lift <= .6:
                raise ValueError("Caption motion exceeds its entrance, exit or lift range.")
            stagger = number(m.get("stagger_ms", 0), "caption stagger")
            if not 0 <= stagger <= 90:
                raise ValueError("Caption stagger must be between zero and 90 ms.")
            ink = m.get("gradient")
            if ink is not None and (not isinstance(ink,list) or len(ink) != 2 or
                    any(not isinstance(c,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",c) for c in ink)):
                raise ValueError("Caption gradient needs two hex colors.")
            treatment["captionMotion"] = dict(gradient=ink, staggerMs=stagger, enterMs=enter, exitMs=leave, lift=lift,
                accent=choice(m.get("accent","fill"), {"underline","fill"}, "caption accent treatment"))
        if "depth_plate" in item:
            treatment["depthPlate"] = choice(item["depth_plate"], {"retain", "replace"}, "depth plate")
        if "depth_title_position" in item:
            if mode != "smart-roto-hook" or not title:
                raise ValueError("An above-head depth title needs a title and the smart-roto-hook mode.")
            treatment["depthTitlePosition"] = choice(item["depth_title_position"], {"above-head"}, "depth title position")
        if "caption_accent" in item:
            treatment["captionAccent"] = wording(item["caption_accent"], "caption accent", 24)
            if treatment.get("captionDesign") == "display":
                accent = treatment["captionAccent"]
                def literal_word(token):
                    return re.sub(r"^[\W_]+|[\W_]+$", "", token.lower())
                literal = literal_word(accent)
                spoken = {literal_word(token) for scene in scenes
                          if scene.get("startFrame", 0) < end and scene.get("endFrame", total) > start
                          for token in scene["narration"].split()}
                if len(accent.split()) != 1 or not literal or literal not in spoken:
                    raise ValueError("Display accent must select one spoken word in the treatment's scenes.")
        if "emphasis" in item:
            emphasis = item["emphasis"]
            if not isinstance(emphasis, dict):
                raise ValueError("Shot emphasis must be an object.")
            lo, hi = interval(emphasis, start)
            if hi > end:
                raise ValueError("Shot emphasis must stay within its treatment.")
            timing = choice(emphasis.get("timing", "editorial"), {"editorial", "word"}, "timing")
            enabled = timing == "editorial" or precise(lo, hi)
            treatment["emphasis"] = dict(startFrame=lo, endFrame=hi, timing=timing, enabled=enabled)
            if not enabled:
                unmet.append("Selected word timing is estimated or unaligned.")
        result["treatments"].append(treatment)

    for index, item in enumerate(entries(plan, "camera")):
        keyframes = item.get("keyframes")
        if keyframes is None:
            continue
        shot = result["camera"][index]
        if not isinstance(keyframes, list) or len(keyframes) < 2:
            raise ValueError("Shot camera needs at least two keyframes.")
        limit = number(item.get("max_scale",1.28), "camera crop limit")
        if not 1 <= limit <= 2.1:
            raise ValueError("Camera crop limit must be between 1 and 2.1.")
        previous = shot["startFrame"] - 1
        shot["keyframes"] = []
        for key in keyframes:
            if not isinstance(key, dict):
                raise ValueError("Shot camera keyframe must be an object.")
            frame = round(number(key.get("at"), "camera time") * fps)
            scale = number(key.get("scale"), "camera scale")
            anchor = key.get("anchor", [.5, .5])
            if not previous < frame <= shot["endFrame"] or not 1 <= scale <= limit:
                raise ValueError("Shot camera keyframe falls outside its interval or declared crop limit.")
            if not isinstance(anchor, list) or len(anchor) != 2 or not all(0 <= number(a, "anchor") <= 1 for a in anchor):
                raise ValueError("Shot camera anchor needs two normalized coordinates.")
            shot["keyframes"].append(dict(frame=frame, scale=scale, anchor=anchor,
                easing=choice(key.get("easing", "ease"), {"linear", "ease", "out", "glide"}, "easing")))
            if "openness" in key:
                openness = number(key["openness"], "camera openness")
                if not 0 <= openness <= 1:
                    raise ValueError("Camera openness must lie between cover (0) and contain (1).")
                shot["keyframes"][-1]["openness"] = openness
            previous = frame
        if shot["keyframes"][0]["frame"] != shot["startFrame"] or previous != shot["endFrame"]:
            raise ValueError("Shot camera keyframes must cover start and end.")

    for shot, item in zip(result["broll"], entries(plan, "broll")):
        layout = choice(item.get("layout", "cutaway"), {"cutaway", "pip", "background"}, "B-roll layout")
        unmet = depth_issues(shot["startFrame"], shot["endFrame"]) if layout == "background" else []
        if "depth_fallback" in item:
            if layout != "background":
                raise ValueError("depth_fallback requires a background B-roll shot.")
            fallback = choice(item["depth_fallback"], {"pip"}, "depth fallback")
            if unmet:
                shot.update(requestedLayout=layout, fallbackReason=unmet[0])
                layout, unmet = fallback, []
        if "subject_exit_ms" in item or "subject_exit_y" in item:
            duration = number(item.get("subject_exit_ms"), "subject exit duration")
            frames = round(duration * fps / 1000)
            axis = number(item.get("subject_exit_y", .5), "subject exit axis")
            if item.get("layout") != "background" or not 0 <= axis <= 1 or not 0 < duration <= 700:
                raise ValueError("A subject exit needs a background, a normalized axis and at most 700 ms.")
            if not 1 <= frames < shot["endFrame"] - shot["startFrame"]:
                raise ValueError("A subject exit must fit inside its shot with a full portrait frame.")
            if layout == "background" and not unmet:
                shot.update(subjectExitFrames=frames, subjectExitY=axis)
        if "aperture_ms" in item:
            duration = number(item["aperture_ms"], "aperture duration")
            frames = round(duration*fps/1000)
            if layout != "cutaway" or not 0 < duration <= 700 or not 1 <= frames <= (shot["endFrame"]-shot["startFrame"]-1)//2:
                raise ValueError("Cutaway aperture needs room for two ramps and a fully visible frame.")
            shot["apertureFrames"] = frames
        if "pip_corner" in item:
            if layout != "pip":
                raise ValueError("A B-roll corner requires a PiP layout.")
            shot["pipCorner"] = choice(item["pip_corner"], {"upper-left","upper-right","lower-left","lower-right"},
                                       "B-roll corner")
        shot.update(topic=wording(item.get("topic"), "topic"), layout=layout, enabled=not unmet,
                    unmetPrerequisites=unmet, rights=wording(item.get("rights"), "rights"), **context(item))

    seen = set()
    for item in entries(plan, "assets"):
        name = identify(item, seen)
        choice(item.get("kind"), {"native"}, "asset kind")
        template = choice(item.get("template_id"), {"process", "edit-layers", "drawing"}, "native template")
        params = item.get("params")
        if template == "drawing":
            result["assets"][name] = dict(template=template, **drawing(params), kind="native",
                provenance=wording(item.get("provenance"), "provenance"), rights=wording(item.get("rights"), "rights"))
            continue
        steps = params.get("steps") if isinstance(params, dict) else None
        if not isinstance(steps, list) or not 1 <= len(steps) <= 4:
            raise ValueError("Native process or edit-layers needs one to four steps.")
        result["assets"][name] = dict(template=template, steps=[wording(s, "step", 32) for s in steps],
                                      provenance=wording(item.get("provenance"), "provenance"),
                                      rights=wording(item.get("rights"), "rights"), kind="native")

    seen, ends = set(), {}
    for item in entries(plan, "cues"):
        name = identify(item, seen)
        layer = choice(item.get("layer"), {"background", "behind-subject", "front"}, "cue layer")
        placement = choice(item.get("placement"), {"insert", "lower", "side", "center", "hand"}, "cue placement")
        asset = select_visual(item, result["assets"], placement)
        if placement == "insert" and (layer != "front" or result["assets"][asset]["template"] != "drawing"):
            raise ValueError("A full-frame insert needs a front-layer native drawing.")
        motion = choice(item.get("motion"), {"build", "whip", "hold"}, "cue motion")
        timing = choice(item.get("timing", "editorial"), {"editorial", "word"}, "cue timing")
        start, end = interval(item, ends.get(layer, 0))
        ends[layer] = end
        unmet = []
        if timing == "word" and not precise(start, end):
            unmet.append("Selected word timing is estimated or unaligned.")
        if layer != "front":
            unmet.extend(depth_issues(start, end))
        result["cues"].append(dict(id=name, assetId=asset, startFrame=start, endFrame=end, layer=layer,
            placement=placement, motion=motion, timing=timing, enabled=not unmet, unmetPrerequisites=unmet, **context(item)))

        if "hand_width" in item:
            width = number(item["hand_width"], "hand graphic width")
            if placement != "hand" or result["assets"][asset]["template"] != "drawing" or not .10 <= width <= .45:
                raise ValueError("Hand drawing width is a safe-zone fraction between 0.10 and 0.45.")
            result["cues"][-1]["handWidth"] = width
        if "hand_connector" in item:
            if placement != "hand":
                raise ValueError("Hand connectors require a hand cue.")
            result["cues"][-1]["handConnector"] = choice(item["hand_connector"], {"contact"}, "hand connector")

        if "vertical_bias" in item:
            bias = number(item["vertical_bias"], "vertical cue bias")
            if placement != "center" or not 0 <= bias <= 1:
                raise ValueError("Vertical bias must be between zero and one on a center cue.")
            result["cues"][-1]["verticalBias"] = bias

        if "depth_holdouts" in item:
            regions = item["depth_holdouts"]
            if layer != "behind-subject" or not any(
                    r["status"] == "reviewed" and r["startFrame"] <= start and end <= r["endFrame"] for r in reviewed):
                raise ValueError("Depth holdouts require a reviewed behind-subject cue.")
            if not isinstance(regions, list) or not 1 <= len(regions) <= 4:
                raise ValueError("Depth holdouts need one to four normalized rectangles.")
            for rect in regions:
                if not isinstance(rect, list) or len(rect) != 4:
                    raise ValueError("Depth holdout needs [x, y, width, height].")
                x, y, w, h = (number(value, "holdout coordinate") for value in rect)
                if not (0 <= x < x+w <= 1 and 0 <= y < y+h <= 1 and w*h <= .02):
                    raise ValueError("Depth holdout must cover at most 2% of the source frame.")
            result["cues"][-1]["depthHoldouts"] = regions

        if "visual_intent" in item:
            result["cues"][-1]["visualIntent"] = {k: item["visual_intent"][k] for k in ("subject","relation")}

        if "transition" in item:
            if placement != "insert":
                raise ValueError("Drawing transitions apply to full-frame inserts.")
            result["cues"][-1]["transition"] = choice(item["transition"], {"rise","dissolve"}, "insert transition")
        if "insert_layout" in item:
            if placement != "insert":
                raise ValueError("Insert layout requires a native drawing insert.")
            result["cues"][-1]["insertLayout"] = choice(item["insert_layout"], {"chapter", "stage"}, "insert layout")

    events = {event["id"]: event for event in timeline.get("tracking", {}).get("gestureEvents", [])}
    for shot in result["broll"]:
        if "project" in shot and any(c["enabled"] and c["startFrame"] < shot["endFrame"]
                                    and shot["startFrame"] < c["endFrame"] for c in result["cues"]):
            raise ValueError("An authored cutaway owns the visual stage and cannot overlap a graphic cue.")
    seen = set()
    for item in entries(plan, "gesture_bindings"):
        cue = choice(item.get("cue_id"), {c["id"] for c in result["cues"] if c["placement"] == "hand"}, "gesture cue")
        if cue in seen:
            raise ValueError("A hand cue may only bind one gesture.")
        seen.add(cue)
        if item.get("action") == "motion":
            shot = next(c for c in result["cues"] if c["id"] == cue)
            if not any(t["effectiveMode"]=="speaker" and t["startFrame"] <= shot["startFrame"]
                       and shot["endFrame"] <= t["endFrame"] for t in result["treatments"]):
                raise ValueError("A measured motion action needs a speaker treatment covering its window.")
            result["gestureBindings"].append(dict(cueId=cue, **gesture_motion(item, shot, timeline), **context(item)))
            continue
        if item.get("action") == "reveal":
            shot = next(c for c in result["cues"] if c["id"] == cue)
            event, confidence = measured_reveal(item.get("match"), shot, timeline)
            result["gestureBindings"].append(dict(cueId=cue, action="reveal", event=event,
                eventId=event["id"] if event else None, enabled=bool(event), confidence=confidence, **context(item),
                unmetPrerequisites=[] if event else ["Rebind against the current edit, track and observed hand."]))
            continue
        event_id = wording(item.get("event_id"), "gesture event id")
        event = events.get(event_id)
        result["gestureBindings"].append(dict(cueId=cue, eventId=event_id, event=event, enabled=bool(event),
            action=choice(item.get("action", "label"), {"label"}, "gesture action"), **context(item),
            unmetPrerequisites=[] if event else ["No matching measured gesture event on the edited video."]))
    if any(t["effectiveMode"] == "contextual-3d" for t in result["treatments"]):
        for t in result["treatments"]:
            if t["effectiveMode"] == "contextual-3d" and not any(c["enabled"] and c["startFrame"] < t["endFrame"]
                    and c["endFrame"] > t["startFrame"] and result["assets"][c["assetId"]]["template"] == "edit-layers"
                    for c in result["cues"]):
                t["effectiveMode"] = "clean"
                t["unmetPrerequisites"].append("No contextual Three.js cue in this interval.")
    return result


def load_shot_plan(filename, root, timeline):
    path = Path(filename).resolve()
    plan = json.loads(path.read_text(encoding="utf-8"))
    return compile_shot_plan(plan, path.parent, root, timeline)


def compile_shot_plan(plan, source_dir, root, timeline, *, production_style=None):
    if not isinstance(plan, dict) or type(plan.get("version", 1)) is not int or plan.get("version", 1) not in (1, 2):
        raise ValueError("Shot plan version must be 1 or 2.")
    v2 = plan.get("version") == 2
    allowed = {"version", "title", "camera", "broll", "sfx"}
    if v2:
        allowed.update({"treatments", "assets", "cues", "gesture_bindings", "caption_phrases", "depth_review", "dialogue_mix"})
    if plan.keys() - allowed:
        raise ValueError("Shot plan accepts title, camera, broll, and sfx.")
    title = plan.get("title", "")
    if not isinstance(title, str) or len(title) > 54:
        raise ValueError("Shot title must be text up to 54 characters.")
    fps, total = timeline["fps"], timeline["totalFrames"]
    result = {"title": title.strip(), "camera": [], "broll": [], "sfx": []}
    if production_style:
        result["productionStyle"] = production_style
    if "dialogue_mix" in plan:
        mix = plan["dialogue_mix"]
        if not isinstance(mix, dict) or mix.keys() - {"sfx_trim_db", "duck_mix"}:
            raise ValueError("Unknown dialogue mix setting.")
        trim = number(mix.get("sfx_trim_db", 0), "SFX trim")
        duck = number(mix.get("duck_mix", 1), "duck mix")
        if not -18 <= trim <= 18 or not 0 <= duck <= 1:
            raise ValueError("Use SFX trim within ±18 dB and duck mix between 0 and 1.")
        result["dialogueMix"] = dict(sfxTrimDb=trim, duckMix=duck)
    projects, pending_audio = {}, []

    for key in ("camera", "broll", "sfx"):
        shots = plan.get(key, [])
        if not isinstance(shots, list):
            raise ValueError(f"Shot {key} must be a list.")
        previous_end = 0
        for i, item in enumerate(shots, 1):
            if not isinstance(item, dict):
                raise ValueError(f"Shot {key} entry must be an object.")
            if "sound_gain" in item and (key != "broll" or "project" not in item):
                raise ValueError("sound_gain is only available on an authored cutaway.")
            start = round(number(item.get("start"), "start") * fps)
            end = round(number(item.get("end"), "end") * fps)
            if not previous_end <= start < end <= total:
                raise ValueError(f"Shot {key} intervals must be ordered, separate, and inside the edited video.")
            shot = {"startFrame": start, "endFrame": end}
            previous_end = end
            if key == "camera":
                scale = number(item.get("scale", 1) if v2 and "keyframes" in item else item.get("scale"), "scale")
                if not 1 <= scale <= 1.28:
                    raise ValueError("Shot camera scale must be between 1 and 1.28.")
                shot["scale"] = scale
            else:
                if v2 and key == "broll":
                    for field in ("topic", "reason", "rights", "sourceQuote"):
                        wording(item.get(field), field)
                if "project" in item:
                    if not v2 or key != "broll":
                        raise ValueError("An authored project requires a v2 B-roll shot.")
                    if "file" in item:
                        raise ValueError("Choose one source for a B-roll cutaway.")
                    if timeline.get("offline") is not True:
                        raise ValueError("Authored cutaways require an offline parent build.")
                    from authored_cutaway import stage_authored_cutaway
                    source = source_dir / wording(item["project"], "authored cutaway directory", 1024)
                    if source.is_symlink():
                        raise ValueError("Authored cutaway directory must be local without symlinks.")
                    source = source.resolve()
                    if source not in projects:
                        projects[source] = stage_authored_cutaway(source, root, len(projects)+1)
                    project = projects[source]
                    offset = round(number(item.get("offset", 0), "offset") * fps)
                    if offset < 0 or (offset + end - start)*project["fps"] > project["totalFrames"]*fps:
                        raise ValueError("Authored cutaway range is outside the child timeline.")
                    result[key].append(dict(shot, project=project, offsetFrame=offset))
                    gain = number(item.get("sound_gain", 0), "sound_gain")
                    if not 0 <= gain <= .5:
                        raise ValueError("Authored cutaway sound_gain must be between 0 and .5.")
                    if gain:
                        pending_audio.append((result[key][-1], source, gain))
                    continue
                src = item.get("file")
                if not isinstance(src, str) or not src.strip():
                    raise ValueError(f"Each {key} shot needs a local media file.")
                source = (source_dir / src).resolve()
                suffix = source.suffix.lower()
                if suffix not in ((".mp4",) if key == "broll" else (".wav", ".mp3", ".m4a")):
                    raise ValueError("Use MP4 for B-roll and WAV, MP3, or M4A for sound effects.")
                meta = probe_media(source)
                offset = round(number(item.get("offset", 0), "offset") * fps)
                stream = "video" if key == "broll" else "audio"
                if not meta[stream] or offset < 0 or (offset + end - start) / fps > meta["duration"] + 1 / fps:
                    raise ValueError(f"Each {key} file must contain enough {stream} for its shot.")
                if key == "sfx":
                    gain = number(item.get("gain", .15), "gain")
                    if not 0 <= gain <= .5:
                        raise ValueError("Shot sound gain must be between 0 and .5.")
                    shot["gain"] = gain
                local = Path("assets") / ("broll" if key == "broll" else "shot-sfx") / f"shot-{i:02d}{suffix}"
                (root / local).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, root / local)
                for field in ("rights", "reason"):
                    if field in item:
                        if not isinstance(item[field], str) or not item[field].strip():
                            raise ValueError(f"Shot {field} must be nonempty text.")
                        shot[field] = item[field].strip()
                shot.update(file=local.as_posix(), offsetFrame=offset)
            result[key].append(shot)
    if v2:
        compose_plan(plan, result, timeline)
    stems, events = {}, []
    for visual, source, gain in pending_audio:
        if not visual["enabled"]:
            continue
        from authored_cutaway import stage_action_sound
        if source not in stems:
            stems[source] = stage_action_sound(source, root, len(stems)+1, visual["project"])
        events.append(dict(startFrame=visual["startFrame"], endFrame=visual["endFrame"],
            offsetFrame=visual["offsetFrame"], gain=gain, reason=visual["reason"],
            source="authored-action", rights="AMV procedural audio (MIT)", **stems[source]))
    result["sfx"][:0] = events
    return result


def direct_beat(scene, fps, *, explicit=False, aligned=True):
    """Describe one edited speech beat. Frame intervals are half-open."""
    text = scene["narration"].strip()
    words = scene.get("wordTokens", [])
    start, end = scene["startFrame"], scene["endFrame"]
    timing = scene["captionTiming"]
    decision = dict(treatment="captions", scale=1, cameraStartFrame=start, labels=[],
                    reason="No supported visual relation in the spoken phrase.",
                    timing=timing, confidence="limited", fallback="captions",
                    sourceSpan=dict(text=text, startFrame=words[0]["startFrame"] if words else start,
                                    endFrame=words[-1]["endFrame"] if words else end))
    if explicit:
        return dict(decision, treatment="explicit", reason="User supplied an edited-time shot plan.")
    if not aligned:
        return dict(decision, reason="Transcript and timed words disagree; retain supplied captions.")
    if re.search(r"\b(tidak|tak|bukan|jangan|tanpa|no|not|never|don't)\b", text, re.I):
        return dict(decision, reason="Preserve the complete negated phrase in captions.")
    phrase = text.rstrip(".!?").strip()
    relation = re.fullmatch(r"(?:dari (\w+(?:[ -]\w+){0,2}) ke (\w+(?:[ -]\w+){0,2})|"
                            r"from (\w+(?:[ -]\w+){0,2}) to (\w+(?:[ -]\w+){0,2}))", phrase, re.I)
    if relation and end-start >= fps*1.5:
        labels = [label for label in relation.groups() if label]
        if all(len(label) <= 20 for label in labels):
            return dict(decision, treatment="flow", labels=labels, confidence="literal",
                        reason="Two endpoints and their direction are explicit in the utterance.")
    ordinal = re.match(r"^(pertama|kedua|ketiga|first|second|third)\b", phrase, re.I)
    emphasis = re.match(r"^(ingat|penting|kuncinya|remember|important)\b", phrase, re.I)
    if ordinal or emphasis or text.endswith("?"):
        # Keep a whole short phrase. A truncated question or caveat can change its meaning.
        title = phrase
        if len(title) > 52:
            marker = ordinal or emphasis
            title = marker.group() if marker else ""
        if title:
            decision.update(treatment="phrase", labels=[title], confidence="lexical",
                            reason="Spoken question, ordinal or explicit emphasis.")
        if emphasis and timing == "supplied":
            for prev, word in zip(words, words[1:]):
                onset = word["startFrame"]
                if onset-prev["endFrame"] >= .22*fps and end-onset >= fps:
                    decision.update(scale=1.04, cameraStartFrame=onset,
                                    reason="Emphasis marker followed by a supplied word-timing gap.",
                                    pauseFrames=onset-prev["endFrame"])
                    break
    return decision
