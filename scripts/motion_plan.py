"""Compile authored visual keyframes and their action-driven sound score."""
import json
import math
import re

from sound_design import db_field

EASES = {"linear", "smooth", "smoother", "in", "out"}
SLUG = re.compile(r"[a-z][a-z0-9-]{0,63}")
# Span sounds cover motion. Contact sounds start at the destination keyframe.
SOUND_PROFILES = {
    "travel": ("transition", -23, 0, {"air": "motion_sweep", "paper": "paper", "metal": "motion_sweep"}),
    "transition": ("transition", -25, 0, {"air": "motion_sweep", "paper": "paper"}),
    "scrape": ("foley", -23, 0, {"paper": "paper", "wood": "wood_slide", "metal": "grinder"}),
    "riser": ("transition", -27, 0, {"air": "motion_riser"}),
    "ambience": ("ambience", -34, 0, {"air": "room_air", "motor": "drum", "water": "pour"}),
    "impact": ("foley", -20, .22, {"soft": "settle", "glass": "glass_contact",
                                   "metal": "metal_contact", "wood": "wood_contact"}),
    "press": ("ui", -25, .09, {"button": "tap", "glass": "glass_contact"}),
    "reveal": ("ui", -28, .11, {"type": "type_tick", "ui": "tap", "soft": "spring_pop"}),
    "confirm": ("accent", -23, .35, {"tone": "chord", "soft": "settle"}),
}


def load_motion_plan(path, timeline):
    plan = json.loads(path.read_text("utf-8-sig"))
    if (not isinstance(plan, dict) or type(plan.get("version")) is not int or plan["version"] != 1
            or set(plan) - {"version", "tracks", "sound", "beatTimes", "events", "design"}):
        raise ValueError("Expected a version 1 authored motion plan with tracks and optional sound, beats or events.")
    if set(plan) == {"version", "design"}:
        return {}, None, [], plan["design"]
    tracks = plan.get("tracks")
    if not isinstance(tracks, dict) or not 1 <= len(tracks) <= 128:
        raise ValueError("Motion plan needs 1–128 named tracks.")
    total = timeline["totalFrames"]
    beats = plan.get("beatTimes")
    if "beatTimes" in plan:
        if not isinstance(beats, list) or not 2 <= len(beats) <= 4096:
            raise ValueError("beatTimes needs 2–4096 measured or authored beat times in seconds.")
        for i, beat in enumerate(beats):
            if type(beat) not in (int, float) or not math.isfinite(beat) or beat < 0 or (i and beat <= beats[i-1]):
                raise ValueError("beatTimes must increase from nonnegative finite seconds.")
    for name, keys in tracks.items():
        if not SLUG.fullmatch(name) or not isinstance(keys, list) or not 2 <= len(keys) <= 512:
            raise ValueError(f"{name}: use a lowercase track name and 2–512 keyframes.")
        previous = -1
        dimensions = None
        for key in keys:
            if not isinstance(key, dict) or set(key) - {"frame", "beat", "value", "ease"}:
                raise ValueError(f"{name}: keyframes accept frame, value and ease.")
            if "beat" in key:
                index = key["beat"]
                if "frame" in key or beats is None or type(index) is not int or not 0 <= index < len(beats):
                    raise ValueError(f"{name}: choose frame or a valid zero-based beat index.")
                key["frame"] = round(beats[index] * timeline["fps"])
                del key["beat"]
            frame = key.get("frame")
            if type(frame) is not int or not previous < frame < total:
                raise ValueError(f"{name}: keyframes must increase within the retimed timeline.")
            previous = frame
            value = key.get("value")
            if not isinstance(value, list) or not 1 <= len(value) <= 64 or dimensions not in (None, len(value)):
                raise ValueError(f"{name}: every value must be a vector of the same size (1–64).")
            dimensions = len(value)
            for component in value:
                db_field(component, -10000, 10000, f"{name} value")
            ease = key.get("ease", "smooth")
            if isinstance(ease, list) and len(ease) == 4:
                for i, control in enumerate(ease):
                    low, high = (0, 1) if i % 2 == 0 else (-2, 3)
                    db_field(control, low, high, f"{name} cubic easing control")
            elif not isinstance(ease, str) or ease not in EASES:
                raise ValueError(f"{name}: use a named easing or four cubic Bézier controls.")
    events = compile_motion_events(plan["events"], timeline, tracks=tracks) if "events" in plan else []
    score = compile_action_score(plan["sound"], tracks, timeline) if "sound" in plan else None
    return tracks, score, events, plan.get("design")


def compile_motion_events(events, timeline, *, tracks=None):
    """Keep editorial cues frame-addressed and independent from the audio mix."""
    text_fields = {"id", "scene", "action", "material", "sfx"}
    fields = text_fields | {"frame", "intensity", "durationFrames", "contactFrame", "layers"}
    numeric = {"velocity", "weight", "distance", "sceneEnergy", "confidence", "pan"}
    optional = numeric | {"role", "layerRole", "evidence", "track", "dialogue"}
    if not isinstance(events, list) or len(events) > 512:
        raise ValueError("Motion events need an array of at most 512 cues.")
    total, fps = timeline["totalFrames"], timeline["fps"]
    ids, result = set(), []
    for event in events:
        if (not isinstance(event, dict) or fields - event.keys() or event.keys() - fields - optional or any(
                not isinstance(event[field], str) or not event[field].strip() or len(event[field]) > 256
                for field in text_fields)):
            raise ValueError("Motion events need id, scene, action, material, sfx, frame, intensity, durationFrames, contactFrame and layers.")
        key = event["id"]
        if not SLUG.fullmatch(key) or not SLUG.fullmatch(event["scene"]):
            raise ValueError(f"{key}: use lowercase motion event and scene IDs.")
        if key in ids:
            raise ValueError(f"Duplicate motion event {key}.")
        start, length, contact = (event[field] for field in ("frame", "durationFrames", "contactFrame"))
        if type(start) is not int or type(length) is not int or not (0 <= start < start + length <= total):
            raise ValueError(f"{key}: motion event must occupy a positive span within the timeline.")
        if contact is not None and (type(contact) is not int or not start <= contact < start + length):
            raise ValueError(f"{key}: contact frame must be within the motion event.")
        db_field(event["intensity"], 0, 1, f"{key}: motion event intensity")
        layers = event["layers"]
        if (not isinstance(layers, list) or not 1 <= len(layers) <= 12 or any(
                not isinstance(layer, str) or not layer.strip() or len(layer) > 256 for layer in layers)):
            raise ValueError(f"{key}: describe one to twelve suggested sound layers.")
        cue_round = next(scene["round"] for scene in timeline["scenes"] if scene["startFrame"] <= start < scene["endFrame"])
        for name in numeric & event.keys():
            db_field(event[name], -1 if name == "pan" else 0, 1, f"{key} {name}")
        if "dialogue" in event and type(event["dialogue"]) is not bool:
            raise ValueError(f"{key}: dialogue must be a boolean.")
        for name in ("role", "layerRole", "evidence", "track"):
            if name in event and (not isinstance(event[name], str) or not SLUG.fullmatch(event[name])):
                raise ValueError(f"{key}: {name} must be a lowercase name.")
        resolved = dict(event)
        if "track" in event:
            positions = (tracks or {}).get(event["track"])
            if not positions or any(any(abs(value) > 1 for value in k["value"]) for k in positions):
                raise ValueError(f"{key}: velocity track needs normalized position keys.")
            speeds = [math.dist(a["value"], b["value"]) * fps / (b["frame"] - a["frame"])
                      for a, b in zip(positions, positions[1:])
                      if a["frame"] < start + length and b["frame"] > start]
            resolved.setdefault("velocity", round(min(1, max(speeds, default=0) / 3), 4))
        ids.add(key)
        result.append({**resolved, "round": cue_round, "timestampSeconds": start / fps,
                       "contactSeconds": None if contact is None else contact / fps})
    return sorted(result, key=lambda event: event["frame"])


def compile_action_score(sound, tracks, timeline):
    fields = {"id", "track", "segment", "action", "material", "intensity", "reason"}
    if (not isinstance(sound, dict) or set(sound) != {"bedDb", "actions"}
            or not isinstance(sound["actions"], list) or not 1 <= len(sound["actions"]) <= 128):
        raise ValueError("Motion sound needs bedDb and 1–128 actions.")
    fps, total = timeline["fps"], timeline["totalFrames"]
    events = []
    for action in sound["actions"]:
        if (not isinstance(action, dict) or set(action) != fields or any(
                not isinstance(action[field], str) or not action[field].strip()
                for field in ("id", "track", "action", "material", "reason"))):
            raise ValueError("Motion sound actions need id, track, segment, action, material, intensity and reason.")
        cue_id = action["id"]
        keys = tracks.get(action["track"], [])
        index = action["segment"]
        if type(index) is not int or not 0 <= index < len(keys)-1:
            raise ValueError(f"{cue_id}: segment must select a consecutive keyframe pair.")
        profile = SOUND_PROFILES.get(action["action"])
        if profile is None or action["material"] not in profile[3]:
            raise ValueError(f"{cue_id}: unsupported action/material combination.")
        kind, base, tail, assets = profile
        left, right = keys[index:index+2]
        span = right["frame"]-left["frame"]
        distance = math.dist(left["value"], right["value"])
        if action["action"] in ("travel", "transition", "scrape", "impact") and distance < 1e-6:
            raise ValueError(f"{cue_id}: this sound needs movement on its track.")
        intensity = db_field(action["intensity"], .05, 1, f"{cue_id} intensity")
        if action["action"] in ("travel", "impact"):
            # Use normalized track displacement per second as a bounded proxy for energy.
            intensity *= .6 + .4*min(1, distance*fps/span)
        start = right["frame"] if tail else left["frame"]
        length = min(max(1, round(tail*fps)), total-start) if tail else span
        room = 1000 * length / fps
        scene = next(scene["round"] for scene in timeline["scenes"] if scene["startFrame"] <= start < scene["endFrame"])
        events.append({
            "id": cue_id, "scene": scene, "startFrame": start, "durationFrames": length,
            "action": f'{action["action"]} {action["material"]}', "reason": action["reason"], "kind": kind,
            "assetId": assets[action["material"]], "gainDb": round(base+14*intensity, 2),
            "fadeInMs": min(3 if tail else 35, room*.15),
            "fadeOutMs": min(55, room*.30),
        })
    return {"version": 1, "mode": "contextual", "bedDb": sound["bedDb"],
            "sceneFrames": [[s["startFrame"], s["endFrame"]] for s in timeline["scenes"]], "events": events}
