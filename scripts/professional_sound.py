"""Select licensed cues from motion evidence and mix through the production score."""
import json
from pathlib import Path
import re

from sound_library import SOURCE_ORDER, asset_path, read_library
from sound_design import db_field, mix_score

PROFILES = ("professional-sfx", "cinematic", "premium-ui", "luxury-glass", "character-foley", "dialogue-first")
# Inference is conservative: an unclassified action stays quiet.
ROLES = {
    "step": ("foley", "footsteps", "settle", .22),
    "contact": ("foley", "contact", "wood_contact", .30),
    "impact": ("accent", "impact", "settle", .35),
    "travel": ("transition", "sweep", "motion_sweep", .55),
    "rise": ("transition", "sweep", "motion_riser", .65),
    "texture": ("foley", "texture", "paper", .45),
    "press": ("ui", "ui", "tap", .16),
    "reveal": ("ui", "ui", "type_tick", .18),
    "ambience": ("ambience", "ambience", "room_air", 1.2),
}
ACTION_WORDS = {
    "step": "step steps footsteps footstep sole walk heel langkah melangkah menapak pijak",
    "contact": "grip grasp contact clasp pickup release latch socket settle landing kontak genggam lepas letak mendarat",
    "impact": "impact hit collision pukul bentur tumbuk",
    "travel": "travel sweep sweeps swipe swish slides glide wipe transition whoosh melintas geser sapuan transisi",
    "rise": "rise riser lift opens deploy angkat terangkat",
    "texture": "scrape movement texture rub hinge pour rustle gesek kain tuang gemerisik",
    "press": "press presses click tap toggle typing tekan klik ketuk tombol",
    "reveal": "reveal reveals confirm resolves accent notification ping tampil muncul tipografi",
    "ambience": "ambience airbed roomtone ambience suasana",
}
MATERIAL_WORDS = {
    "kayu": "wood", "logam": "metal", "baja": "metal", "steel": "metal", "aluminium": "metal",
    "kaca": "glass", "keramik": "ceramic", "clay": "ceramic", "plastik": "plastic",
    "batu": "stone", "beton": "concrete", "kain": "cloth", "kertas": "paper",
    "air": "air", "cairan": "water", "liquid": "water", "angin": "air",
    "kulit": "leather", "tanah": "mud", "kerikil": "gravel",
}
MATERIALS = set(MATERIAL_WORDS.values()) | {"leaves", "snow", "rubber"}
PROFILE_COLOR = {
    "cinematic": {"cinematic", "wide", "heavy", "low", "momentum"},
    "premium-ui": {"precision", "short", "premium", "clean", "dry", "soft"},
    "luxury-glass": {"luxury", "fluid", "subtle", "glass", "soft"},
    "character-foley": {"natural", "body", "foley", "handling"},
    "dialogue-first": {"short", "soft", "dry", "editorial"},
}
PROFILE_GAINS = {
    "cinematic": {"impact": 3, "rise": 2, "ambience": 1},
    "premium-ui": {"press": 2, "reveal": 2, "impact": -6, "ambience": -4},
    "luxury-glass": {"impact": -5, "press": -3, "texture": 1},
    "character-foley": {"step": 2, "contact": 1, "reveal": -4},
}
CONTACT_ROLES = {"step", "contact", "impact", "press"}


def words(value):
    return set(re.findall(r"[a-z0-9]+", str(value).lower()))


def canonical(value):
    return {MATERIAL_WORDS.get(word, word) for word in words(value)}


def select_asset(assets, category, material, context, profile, seconds, used, motion):
    ranked = []
    for asset in assets:
        tags = canonical(" ".join(asset.get("tags", [])))
        if asset["category"] != category and category not in tags:
            continue
        matches = sorted(material & tags)
        # Known contradictory surfaces should not masquerade as real Foley. Allow generic
        # recordings only if their metadata makes no conflicting material claim.
        if material and not matches and tags & MATERIALS and category in {"footsteps", "contact", "texture"}:
            continue
        proxy = asset.get("proxy", False) or "proxy" in tags or (category == "footsteps" and asset["category"] != category)
        profile_matches = sorted(tags & PROFILE_COLOR.get(profile, set()))
        motion_match = sorted(tags & motion)
        points = (6 * len(matches) + 2 * len(profile_matches) + 2 * len(motion_match)
                  + len(tags & context) - 3 * used.get(asset["id"], 0)
                  - min(3, abs(asset["durationSeconds"] - seconds) * 2))
        evidence = dict(asset=asset["id"], material=matches, profile=profile_matches, motion=motion_match,
                        proxy=proxy, previousUses=used.get(asset["id"], 0), score=round(points, 3))
        ranked.append(((proxy, not bool(matches) if material else False, SOURCE_ORDER[asset["kind"]],
                        -points, asset["id"]), asset, evidence))
    ranked.sort(key=lambda item: item[0])
    return (ranked[0][1] if ranked else None, [item[2] for item in ranked[:5]])


def direct(timeline, events, assets, profile, *, quiet=(), fallback=False):
    fps, total = timeline["fps"], timeline["totalFrames"]
    scenes = [[part["startFrame"], part["endFrame"]] for part in timeline["scenes"]]
    plan = dict(version=1, mode="contextual", bedDb=None, sceneFrames=scenes,
                professional=True, events=[], direction=[])
    if profile == "silent":
        return plan
    if profile not in PROFILES:
        raise ValueError("Choose a professional sound profile.")
    if not isinstance(events, list) or len(events) > 512:
        raise ValueError("Provide at most 512 sound events.")
    if any(not isinstance(part, list) or len(part) != 2 or any(type(frame) is not int for frame in part)
           or not 0 <= part[0] < part[1] <= total for part in quiet):
        raise ValueError("Quiet ranges must contain valid start and end frames.")
    if any(not isinstance(e, dict) or type(e.get("frame", e.get("startFrame"))) is not int for e in events):
        raise ValueError("Sound events require integral frame onsets.")
    # Secondary layers are eligible only when explicitly tied to the same authored action.
    layers = []
    for event in events:
        layer = event.get("layerRole")
        if not layer or profile in ("dialogue-first", "premium-ui") or event.get("dialogue"):
            continue
        if layer not in ROLES or layer == event.get("role") or not isinstance(event.get("id"), str) or len(event["id"]) > 53:
            raise ValueError("Layer needs a distinct supported role and a short event ID.")
        if event.get("asset") == "mute":
            continue
        secondary = {k: v for k, v in event.items() if k not in ("asset", "gainDb", "layerRole", "sourceOffsetMs")}
        secondary.update(id=f'{event["id"]}-layer', role=layer, _layer=True)
        layers.append(secondary)
    used, seen, last = {}, set(), {}
    for event in sorted(events + layers, key=lambda e: e.get("frame", e.get("startFrame"))):
        key = event.get("id")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,58}", key) or key in seen:
            raise ValueError("Sound events require unique lowercase IDs (up to 59 characters).")
        seen.add(key)
        start = event.get("frame", event.get("startFrame"))
        contact = event.get("contactFrame")
        action = event.get("action", "")
        action_words = words(action)
        role = event.get("role") or next((name for name, vocabulary in ACTION_WORDS.items()
                                        if action_words & words(vocabulary)), None)
        if role is None:
            sfx_words = words(event.get("sfx", ""))
            role = next((name for name, vocabulary in ACTION_WORDS.items()
                         if sfx_words & words(vocabulary)), None)
        if role is not None and role not in ROLES:
            raise ValueError(f"{key}: unknown sound role.")
        frame = contact if role in CONTACT_ROLES and contact is not None else start
        if type(frame) is not int or not 0 <= start <= frame < total:
            raise ValueError(f"{key}: cue onset or contact lies outside the timeline.")
        note = dict(id=key, frame=frame, role=role, evidence=event.get("evidence", "authored"))
        plan["direction"].append(note)
        override = event.get("asset")
        if override == "mute" or any(a <= frame < b for a, b in quiet):
            note.update(source="silence", reason="Explicit quiet window or mute.")
            continue
        if note["evidence"] not in ("authored", "observed", "proposed"):
            raise ValueError(f"{key}: unknown event evidence.")
        confidence = db_field(event.get("confidence", 1), 0, 1, f"{key} confidence")
        if note["evidence"] == "proposed" or confidence < .5:
            note.update(source="silence", confidence=confidence, reason="Cue requires review of visual evidence.")
            continue
        if role is None:
            note.update(source="silence", reason="No recognizable audio action.")
            continue
        strength = db_field(event.get("intensity", .5), 0, 1, f"{key} intensity")
        velocity = db_field(event.get("velocity", .5), 0, 1, f"{key} velocity")
        weight = db_field(event.get("weight", .5), 0, 1, f"{key} weight")
        distance = db_field(event.get("distance", 0), 0, 1, f"{key} distance")
        energy = db_field(event.get("sceneEnergy", .5), 0, 1, f"{key} scene energy")
        if not override and (strength < .18 or frame-last.get(role, -fps) < fps * .10):
            note.update(source="silence", reason="Low salience or repeated rapidly.")
            continue
        kind, category, legacy, seconds = ROLES[role]
        length = event.get("durationFrames", max(1, round(seconds * fps)))
        if type(length) is not int or length < 1:
            raise ValueError(f"{key}: durationFrames must be positive.")
        if role in CONTACT_ROLES:
            length -= frame - start
        boundary = min((a for a, _ in quiet if a > frame), default=total)
        length = max(1, min(boundary - frame, length))
        material = canonical(event.get("material", "")) & MATERIALS
        context = canonical(f"{event.get('sfx', '')} {event.get('scene', '')} {event.get('reference', '')}")
        motion = set()
        if role in ("travel", "rise") and velocity > .65:
            motion.update(("fast", "precision"))
        if role in CONTACT_ROLES and weight > .65:
            motion.update(("hard", "heavy"))
        if role in CONTACT_ROLES and weight < .45:
            motion.update(("light", "soft"))
        if distance > .65:
            motion.add("wide")
        if energy < .35 or event.get("dialogue"):
            motion.update(("soft", "short"))
        if override:
            selected = next((item for item in assets if item["id"] == override), None)
            if selected is None:
                raise ValueError(f"{key}: manual asset {override!r} is not in the approved manifest.")
        else:
            selected, note["ranking"] = select_asset(assets, category, material, context, profile, length / fps, used, motion)
        if not selected and not fallback:
            note.update(source="silence", reason="No suitable verified source in offline library.")
            continue
        offset = 0
        if selected:
            offset = event.get("sourceOffsetMs", selected.get("onsetMs", 0) if role in CONTACT_ROLES else 0)
            db_field(offset, 0, 3600000, "sourceOffsetMs")
            available = selected["durationSeconds"] - offset / 1000
            if available < 1 / fps:
                raise ValueError(f"{key}: sound offset leaves less than one frame.")
            length = min(length, int(available * fps))
        scene = next(part["round"] for part in timeline["scenes"] if part["startFrame"] <= frame < part["endFrame"])
        gain = -28 + 12 * strength + PROFILE_GAINS.get(profile, {}).get(role, 0)
        if selected:
            # Compensate for peaks of quiet recordings without making loud assets equally prominent.
            gain += min(22, max(0, -10 - selected.get("peakDbfs", -10)))
        gain += (weight - .5) * 3 + (velocity - .5) * 2 + (energy - .5) * 2 - distance * 8
        if profile == "dialogue-first" or event.get("dialogue") or event.get("_layer"):
            gain -= 8
        gain = min(6, gain)
        cue = dict(id=key, scene=scene, action=action or role, reason=event.get("reason") or f"{role} at frame {frame}",
                   kind=kind, startFrame=frame, durationFrames=length, gainDb=event.get("gainDb", gain),
                   fadeInMs=min(3, length * 180 / fps), fadeOutMs=min(38, length * 420 / fps),
                   pan=event.get("pan", 0), highpassHz=event.get("highpassHz", 120 if profile == "dialogue-first" else 32),
                   reverse=event.get("reverse", False))
        if selected:
            cue.update(file=selected["file"], license=selected["license"], assetSha256=selected["sha256"],
                       sourceOffsetMs=offset)
            note.update(source=selected["kind"], asset=selected["id"], attribution=selected["attribution"],
                        reason="Explicit asset override." if override else
                        f"Ranked {category} by source type, material, treatment, motion, duration and repetitions.")
            used[selected["id"]] = used.get(selected["id"], 0) + 1
        else:
            cue["assetId"] = legacy
            note.update(source="legacy-procedural", reason="Explicit procedural fallback enabled.")
        last[role] = frame
        plan["events"].append(cue)
    return plan


def talking_head_events(timeline):
    """Use compiled edit-clock timings. Unverified hand detections produce no cue."""
    shot_plan = timeline.get("talkingHead", {}).get("shotPlan", {})
    fps = timeline["fps"]
    events = []
    for shot in shot_plan.get("broll", []):
        if shot.get("layout") != "cutaway" or shot.get("enabled") is False:
            continue
        frame = shot["startFrame"]
        events.append(dict(id=f"cutaway-{len(events)+1}", role="travel", frame=frame, intensity=.30,
                           durationFrames=min(shot["endFrame"] - frame, max(1, round(fps * .25))),
                           reason="Transition into a compiled full-screen cutaway.", dialogue=True))
    cues = {cue["id"]: cue for cue in shot_plan.get("cues", []) if cue.get("enabled")}
    for cue in cues.values():
        if cue.get("placement") == "insert" and cue.get("insertLayout") == "stage":
            frame = cue["startFrame"] + min(cue["endFrame"]-cue["startFrame"]-1, round(.12*fps))
            events.append(dict(id=f"insert-{len(events)+1}",role="travel",frame=frame,intensity=.29,dialogue=True,
                              reason="Entrance of an editable full-stage explanation."))
    for binding in shot_plan.get("gestureBindings", []):
        cue = cues.get(binding.get("cueId"))
        if cue is None or not binding.get("enabled") or not binding.get("event"):
            continue
        frame = binding.get("triggerFrame")
        if frame is None:
            frame = max(cue["startFrame"], round(binding["event"]["onset"] * fps))
        if not cue["startFrame"] <= frame < cue["endFrame"]:
            continue
        hand_x = binding.get("pinnedAnchor", [.5])[0]
        events.append(dict(id=f"gesture-{len(events)+1}", role="press", frame=frame, intensity=.42,
                           pan=max(-.45, min(.45, hand_x - .5)),
                           durationFrames=min(cue["endFrame"] - frame, max(1, round(fps * .15))),
                           reason="Compiled hand interaction with an observed gesture.", dialogue=True, evidence="observed",
                           confidence=binding["confidence"] if binding.get("confidence") is not None else 1))
    bound = {binding.get("cueId") for binding in shot_plan.get("gestureBindings", [])
             if binding.get("enabled") and binding.get("event")}
    for cue in cues.values():
        if cue.get("placement") == "hand" and cue["id"] not in bound:
            events.append(dict(id=f"review-{len(events)+1}", role="press", frame=cue["startFrame"],
                               evidence="proposed", confidence=.3, dialogue=True,
                               reason="Graphic timing exists. Human contact has not been verified."))
    return events


def production_score(timeline, target, profile, *, manifest=None, event_file=None, base_audio=None, music=None, music_gain_db=0):
    if music is not None and profile in ("professional-sfx", "silent"):
        raise ValueError("This audio profile excludes a music bed.")
    root, assets = read_library(manifest) if manifest else (Path(target).parent, [])
    events = timeline.get("authoredMotion", {}).get("events", [])
    if timeline.get("sourceVideo") and event_file is None and profile != "silent":
        events = talking_head_events(timeline)
    spec = json.loads(Path(event_file).read_text("utf-8")) if event_file else {}
    if not isinstance(spec, dict) or set(spec) - {"version", "events", "quiet", "fallback", "music"} or spec.get("version", 1) != 1:
        raise ValueError("Use a version 1 professional event sheet.")
    if type(spec.get("fallback", False)) is not bool:
        raise ValueError("Explicit fallback must be boolean.")
    plan = direct(timeline, spec.get("events", events), assets, profile,
                  quiet=spec.get("quiet", ()), fallback=spec.get("fallback", False))
    used = {note["asset"] for note in plan["direction"] if "asset" in note}
    for asset in assets:
        if asset["id"] in used:
            asset_path(root, asset)
    if "music" in spec:
        choice = spec["music"]
        if (music is not None or profile in ("professional-sfx", "silent") or not isinstance(choice, dict)
                or set(choice) - {"asset", "gainDb"}):
            raise ValueError("Choose one approved licensed music asset in a profile that allows music.")
        track = next((asset for asset in assets if asset["id"] == choice.get("asset") and asset["category"] == "music"), None)
        if track is None:
            raise ValueError("Music must reference an approved library entry in the music category.")
        music = asset_path(root, track)
        music_gain_db = choice.get("gainDb", 0)
        plan["direction"].append(dict(role="music", asset=track["id"], source=track["kind"], attribution=track["attribution"]))
    plan["profile"] = profile
    return mix_score(timeline, plan, Path(target), root, base_audio=base_audio, music=music, music_gain_db=music_gain_db)
