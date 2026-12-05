"""Build editable reference-led drafts for the shared talking-head compositor."""
import json
import math
from pathlib import Path
import re
from statistics import median
import subprocess

from talking_head_art import process_art, sequence_art, spoken_visual
from talking_head_camera import editorial_camera
from talking_head_shots import compile_shot_plan, direct_beat, entries, normalized_words, number, wording


STYLES = {
    "TH-01": ("Dynamic Content Creator", "speaker", "lime", "pop", ["#f5ffb0", "#b6f458"]),
    "TH-02": ("Premium Gradient & Depth", "smart-roto-hook", "orchid", "pop", ["#fff0bd", "#fc75ac"]),
    "TH-03": ("Clean Editorial", "notebook-pip", "lilac", "fade", ["#f6edff", "#d6a9ff"]),
    "TH-04": ("Cinematic Editorial", "smart-roto-hook", "newsprint", "slide", ["#fff1d0", "#efaa73"]),
    "TH-05": ("High-Energy Explainer", "speaker", "red-pencil", "pop", ["#ffb2a3", "#fb536c"]),
}

STYLE_INTENTS = {
    "TH-01": r"dynamic content creator|kinetic creator|gesture led|aksen lime",
    "TH-02": r"gradient and depth|gradient depth|gradient typography|behind the speaker|rotoscope|teks di belakang",
    "TH-03": r"clean editorial|minimal editorial|lilac|picture in picture|editorial bersih",
    "TH-04": r"cinematic editorial|warm editorial|cinematic portrait|editorial sinematik",
    "TH-05": r"high energy explainer|kinetic explainer|handwriting|animated numbers|tulisan tangan|angka bergerak",
}


def select_talking_head_style(prompt, requested):
    if not isinstance(requested, str):
        raise ValueError("Choose a talking-head style from TH-01 through TH-05, or auto.")
    requested = requested.strip().upper()
    if requested in STYLES:
        return dict(selectedStyle=requested, mode="explicit", reason="Requested talking-head treatment.")
    if requested != "AUTO":
        raise ValueError("Choose a talking-head style from TH-01 through TH-05, or auto.")
    text = " ".join(re.findall(r"[^\W_]+", prompt.casefold()))
    matches = [style for style, pattern in STYLE_INTENTS.items() if re.search(rf"\b(?:{pattern})\b", text)]
    return dict(selectedStyle=matches[0] if len(matches) == 1 else "TH-03", mode="auto", alternatives=matches,
                reason="Matched a named creative direction." if len(matches) == 1 else
                "Use restrained editorial framing when the style cues are absent or ambiguous.")


def style_treatment(style, scene, beat, index, fps, aligned, framed=False):
    _, mode, ink, entrance, gradient = STYLES[style]
    start, end = scene["startFrame"], scene["endFrame"]
    text = scene["narration"]
    quote = text if len(text) <= 180 else text[:180].rsplit(None, 1)[0]
    direction = direct_beat(scene, fps, aligned=aligned)
    title = direction["labels"][0] if direction["treatment"] == "phrase" else ""
    rec = (beat.get("captionRecommendation") or {}) if aligned else {}
    accent = rec.get("caption_accent")
    if not accent and title:
        accent = next((word for word in title.split() if any(c.isalnum() for c in word) and len(word) <= 24), None)
    if framed and not accent and (index == 1 or beat.get("nativeIllustration")):
        accent = next((word for word in text.split() if re.fullmatch(
            r"(?:AI|kode|instruksi|perintah|agent|ngedit\w*|editing|potong\w*|nge-cut)[.!?,]?", word, re.I)), None)
    words = scene.get("wordTokens", [])
    timed = (aligned and scene.get("captionTiming") == "supplied" and scene.get("captionHighlight", True)
             and bool(words) and all(word.get("timestampOrigin", "supplied") == "supplied" for word in words))
    if framed and mode == "notebook-pip":
        mode = "speaker"
    shot = dict(id=f"style-beat-{index}", start=start/fps, end=end/fps, mode=mode, text_style_id=ink,
                caption_band="tracked", caption_design="editorial" if style == "TH-03" and not accent else "display",
                caption_layout=rec.get("caption_layout", "inline"),
                caption_reveal="word" if timed and style in ("TH-01", "TH-02", "TH-05") else "phrase",
                word_entrance=entrance, sourceQuote=quote, reason=beat.get("decisionReason") or STYLES[style][0],
                caption_motion=dict(enter_ms=160, exit_ms=105, lift_em=.10, stagger_ms=20,
                                    accent="underline" if style == "TH-03" else "fill", gradient=gradient))
    if accent:
        shot["caption_accent"] = accent
    if framed:
        shot["caption_scale"] = 1.11 if style in ("TH-01", "TH-05") else 1.06
    if mode == "smart-roto-hook":
        shot["depth_plate"] = "replace" if style == "TH-02" else "retain"
        if accent and title and accent in title:
            shot.update(title=accent, accent=accent, gradient=gradient)
    if mode == "notebook-pip" and end-start < round(1.7*fps):
        shot["mode"] = "speaker"
    return shot


def styled_camera(timeline, report, style):
    fps, total = timeline["fps"], timeline["totalFrames"]
    scale = {"TH-01": 1.09, "TH-02": 1.10, "TH-03": 1.035, "TH-04": 1.05, "TH-05": 1.07}[style]
    attack, hold, release = (max(1, round(fps*s)) for s in
                             ((.18, .20, .33) if style in ("TH-01", "TH-05") else (.33, .36, .50)))
    keys = {0: (1, [.5, .5]), total: (1, [.5, .5])}
    next_push = 0
    for beat in report["beats"]:
        if not beat["framingClear"] or beat["editorialCandidate"] not in {"camera-review", "typography"}:
            continue
        lo, hi = beat["startFrame"], beat["endFrame"]
        if any(lo < cut < hi for cut in report["cutFrames"]):
            continue
        apex = next((frame for frame in beat["energyRiseFrames"]
                     if frame-attack >= max(lo, next_push) and frame+hold+release <= hi), None)
        if apex is None:
            continue
        anchor = beat["focusAnchor"]
        keys.update({apex-attack: (1, anchor), apex: (scale, anchor), apex+hold: (scale, anchor),
                     apex+hold+release: (1, anchor)})
        next_push = apex + hold + release + round(1.6*fps)
    return [dict(start=0, end=total/fps, keyframes=[dict(at=frame/fps, scale=zoom, anchor=anchor, easing="glide")
                for frame, (zoom, anchor) in sorted(keys.items())])]


def merge_treatments(defaults, overrides, fps, total):
    key = lambda item: round(number(item.get("start"), "start") * fps)
    previous = 0
    spans = []
    for item in entries({"treatments": overrides}, "treatments"):
        start, end = key(item), round(number(item.get("end"), "end")*fps)
        if not previous <= start < end <= total:
            raise ValueError("Cue treatment overrides must be ordered and inside the edited timeline.")
        spans.append((start, end))
        previous = end
    remaining = []
    for shot in defaults:
        start, stop = key(shot), round(shot["end"]*fps)
        gaps = []
        for lo, hi in spans:
            if hi <= start or lo >= stop:
                continue
            if start < lo:
                gaps.append((start, lo))
            start = max(start, hi)
        if start < stop:
            gaps.append((start, stop))
        remaining.extend(dict(shot, id=f"{shot['id']}-{index}", start=lo/fps, end=hi/fps)
                         for index, (lo, hi) in enumerate(gaps, 1))
    return sorted([*remaining, *overrides], key=key)


def point_options(timeline, lo, hi):
    """Use the observed axis and reject brief or inconsistent index directions."""
    tracking = timeline["tracking"]
    if tracking.get("backend") != "mediapipe" or not tracking.get("mediaDigest"):
        return []
    fps = timeline["fps"]
    ratio = tracking["width"] / tracking["height"]
    matches = []
    for event in tracking.get("gestureEvents", []):
        if event["type"] not in ("POINT_UP", "POINT_SIDE") or len(event["hands"]) != 1:
            continue
        start = math.floor(event["onset"] * fps + 1e-6)
        end = round(event["end"] * fps)
        if not lo <= start < end <= hi or end - start < round(.28 * fps):
            continue
        hand_id = event["hands"][0]
        observations = [hand for frame in tracking["frames"] if event["onset"] <= frame["time"] < event["end"]
                        for hand in frame["hands"] if hand["id"] == hand_id]
        if len(observations) < 4 or any(not h.get("indexDirection") or h["handednessConfidence"] < .84
                                       for h in observations):
            continue
        axes = []
        for hand in observations:
            dx, dy = hand["indexDirection"]
            length = math.hypot(dx*ratio, dy)
            if length > .003:
                axes.append((dx*ratio/length, dy/length))
        if len(axes) < max(4, .85*len(observations)):
            continue
        x, y = [median(axis) for axis in zip(*axes)]
        length = math.hypot(x, y)
        if length < .85 or min(u*x+v*y for u,v in axes) < .63:
            continue
        if event["type"] == "POINT_UP" and y > -.60:
            continue
        matches.append((start, end, event, [round(x/length/ratio*.145, 6), round(y/length*.145, 6)]))
    return sorted(matches, key=lambda match: (match[0], -(match[1]-match[0])))


def automatic_art(timeline, report, style):
    """Select at most one explanatory cutaway and one measured hand interaction."""
    fps, total = timeline["fps"], timeline["totalFrames"]
    look = "explainer" if style in ("TH-01", "TH-05") else "editorial"
    zone = timeline["safeZones"]
    track = timeline["tracking"]
    segments = timeline["talkingHead"]["ffmpegProcessing"]["timeMap"]
    art, cues, bindings, points = [], [], [], []
    recent = []
    for scene, beat in zip(timeline["scenes"], report["beats"]):
        text = scene["narration"]
        visual = spoken_visual(text, " ".join(recent[-2:]))
        recent.append(text)
        if not visual:
            continue
        kind, labels = visual
        quote = text if len(text) <= 180 else text[:180].rsplit(None,1)[0]
        lo, hi = scene["startFrame"], scene["endFrame"]
        beat["nativeIllustration"] = kind
        if kind == "clip-sequence" and not any(cue["placement"] == "insert" for cue in cues):
            pages = [p for p in scene.get("captionChunks", []) if spoken_visual(p["text"])]
            start = max(lo, pages[0]["startFrame"]) if pages else lo+round(.23*fps)
            stop = min(hi, start+round(2.35*fps))
            if stop-start >= round(1.05*fps):
                art.append(sequence_art("clip-sequence",zone["width"],zone["height"],labels,look))
                cues.append(dict(id="clip-cutaway",asset_id="clip-sequence",layer="front",placement="insert",
                            insert_layout="stage",motion="build",start=start/fps,end=stop/fps,
                            sourceQuote=quote,reason="Illustrate the stated sequence of clip cuts."))
        if kind not in ("instruction-result", "assisted-process") or bindings:
            continue
        term = r"\b(?:perintah|instruksi|prompt|instruction|kode|code|React)\b" if kind == "instruction-result" else r"\b(?:agent|agen)\b"
        speech = [word for word in scene["wordTokens"] if re.search(term, word["word"], re.I)]
        for start, release, event, offset in point_options(timeline,lo,hi):
            if speech and not any(word["startFrame"]-round(.85*fps) <= start
                                    and release <= word["endFrame"]+round(.85*fps) for word in speech):
                continue
            segment = next((s for s in segments if s["outputStart"] <= event["onset"] < s["outputEnd"]), None)
            if not segment or start/fps < segment["outputStart"]-1e-7:
                continue
            end = min(hi, total, math.floor(segment["outputEnd"]*fps), release+round(.20*fps))
            if end-start < round(.62*fps) or any(round(c["end"]*fps) > start for c in cues):
                continue
            asset_id = "spoken-action"
            art.append(process_art(asset_id,labels,kind,look))
            reason = "Show the utterance's action and result within a continuously observed index direction."
            cues.append(dict(id="action-point",asset_id=asset_id,layer="front",placement="hand",motion="hold",
                        hand_width=.44,start=start/fps,end=end/fps,sourceQuote=quote,reason=reason))
            bounds = [frame/fps-segment["outputStart"]+segment["sourceStart"] for frame in (start,end)]
            reach = [round(value * 1.38, 6) for value in offset] if look == "explainer" else offset
            bindings.append(dict(cue_id="action-point",action="motion",phase="apex",target="pin",offset=reach,
                hold_ms=190,require_direction=True,sourceQuote=quote,reason=reason,
                match=dict(type=event["type"],hand=event["hands"][0],anchor="indexTip",minConfidence=.84,
                    source=bounds,mediaDigest=track["mediaDigest"],timeMapDigest=track["timeMapDigest"])))
            points.append((start,end))
            break
    report["visualSelection"] = [{"id": cue["id"], "template": cue["asset_id"],
                                  "startFrame": round(cue["start"]*fps), "endFrame": round(cue["end"]*fps),
                                  "reason":cue["reason"]} for cue in cues]
    return dict(assets=art,cues=cues,gesture_bindings=bindings),points


def check_directional_cues(timeline, compiled, report):
    if not any(b.get("requireDirection") and b["enabled"] for b in compiled["gestureBindings"]):
        return
    subject = {key: timeline[key] for key in ("safeZones", "sourceVideo", "tracking", "fps")}
    command = ["node", str(Path(__file__).with_name("talking_head_projection.js"))]
    result = subprocess.run(command, input=json.dumps({"timeline":subject, "plan":compiled}),
                            capture_output=True, text=True, timeout=30, check=True)
    status = json.loads(result.stdout)
    report["gesturePlacement"] = status
    for binding in compiled["gestureBindings"]:
        if binding["cueId"] in status and not status[binding["cueId"]]:
            binding.update(enabled=False,unmetPrerequisites=["No stable safe composition along the measured index ray."])
            cue = next(cue for cue in compiled["cues"] if cue["id"] == binding["cueId"])
            cue.update(enabled=False,unmetPrerequisites=binding["unmetPrerequisites"])


def pick_library_cutaway(library, report, fps):
    """Use an authorized literal topic only during a concrete spoken example."""
    assets = entries({"broll_library":library},"broll_library")
    if len(assets) > 24:
        raise ValueError("Use at most 24 contextual B-roll candidates.")
    for asset in assets:
        if not isinstance(asset, dict) or set(asset) - {"file", "topic", "match", "rights", "offset", "duration"}:
            raise ValueError("A B-roll candidate needs a local file, topic, match phrases and rights.")
        for field in ("file", "topic", "rights"):
            wording(asset.get(field),field)
        phrases = asset.get("match")
        if not isinstance(phrases, list) or not 1 <= len(phrases) <= 8 or any(
                not isinstance(phrase,str) or not normalized_words(phrase) for phrase in phrases):
            raise ValueError("Provide one to eight literal topic phrases for a B-roll candidate.")
        if not .9 <= number(asset.get("duration"), "usable B-roll duration") <= 3 or number(asset.get("offset",0),"offset") < 0:
            raise ValueError("Provide a usable B-roll excerpt from 0.9 to 3 seconds.")
    for beat in report["beats"]:
        if beat["editorialCandidate"] != "b-roll":
            continue
        text = beat["sourceQuote"]
        phrase = " " + normalized_words(text) + " "
        matched = [asset for asset in assets if any(f" {normalized_words(value)} " in phrase for value in asset["match"])]
        if len(matched) != 1:
            continue
        asset = matched[0]
        lo, hi = beat["startFrame"]+round(.24*fps), beat["endFrame"]-round(.18*fps)
        hi = min(hi,lo+round(asset["duration"]*fps), min((f for f in report["cutFrames"] if f > lo),default=hi))
        if hi-lo >= round(.9*fps):
            return [dict(file=asset["file"],topic=asset["topic"],rights=asset["rights"],offset=asset.get("offset",0),
                         start=lo/fps,end=hi/fps,layout="cutaway",sourceQuote=text,
                         reason="The speech gives a concrete example of this one approved library topic.")]
    return []


def build_talking_head_style(style, root, timeline, report, cues_file=None):
    fps, total = timeline["fps"], timeline["totalFrames"]
    path = Path(cues_file).resolve() if cues_file else None
    plan = json.loads(path.read_text(encoding="utf-8-sig")) if path else {"version": 2}
    if not isinstance(plan, dict) or type(plan.get("version", 2)) is not int or plan.get("version", 2) != 2:
        raise ValueError("Talking-head cues use shot plan version 2.")
    plan["version"] = 2
    edl = timeline["talkingHead"]
    review = edl["captionReview"]
    aligned = review["timestampOrigin"] == "estimated" or edl["sceneTiming"] != "estimated"
    if "broll_library" in plan:
        library = plan.pop("broll_library")
        if "broll" not in plan:
            selected = pick_library_cutaway(library,report,fps)
            if selected:
                plan["broll"] = selected
                report["librarySelection"] = selected
    points = []
    can_direct_art = not any(key in plan for key in ("assets", "cues", "gesture_bindings", "broll", "treatments"))
    if can_direct_art and aligned and style in ("TH-01", "TH-03", "TH-05"):
        generated, points = automatic_art(timeline, report, style)
        if generated["cues"]:
            plan.update(generated)
    if "camera" not in plan:
        plan["camera"] = editorial_camera(timeline, report, style, points) or styled_camera(timeline, report, style)
    framed = any(item.get("basis") != "unverified-contain" for item in report.get("framing", []))
    defaults = [style_treatment(style, scene, beat, index, fps, aligned, framed)
                for index, (scene, beat) in enumerate(zip(timeline["scenes"], report["beats"]), 1)]
    if "consensusPages" in review:
        for shot in defaults:
            shot["caption_reveal"] = "auto"
    if "treatments" in plan:
        defaults = merge_treatments(defaults, plan["treatments"], fps, total)
    plan["treatments"] = defaults
    if "depth_review" not in plan and timeline["sourceVideo"].get("foregroundMask"):
        plan["depth_review"] = []
    if style in ("TH-01", "TH-03", "TH-05") and can_direct_art and "cues" not in plan:
        for scene, beat in zip(timeline["scenes"], report["beats"]):
            if beat["editorialCandidate"] != "diagram":
                continue
            labels = direct_beat(scene, fps, aligned=aligned)["labels"]
            if len(labels) != 2:
                continue
            plan["assets"] = [dict(id="spoken-relation", kind="native", template_id="process", params=dict(steps=labels),
                                  provenance="Two literal endpoints from the recorded transcript.", rights="Original")]
            plan["cues"] = [dict(id="spoken-transfer", asset_id="spoken-relation", layer="front", placement="center",
                                motion="build", timing="editorial", start=(scene["startFrame"]+round(.22*fps))/fps,
                                end=(scene["endFrame"]-round(.12*fps))/fps, vertical_bias=.9,
                                sourceQuote=scene["narration"], reason=beat["decisionReason"])]
            break
    compiled = compile_shot_plan(plan, path.parent if path else root, root, timeline, production_style=style)
    check_directional_cues(timeline, compiled, report)
    return compiled
