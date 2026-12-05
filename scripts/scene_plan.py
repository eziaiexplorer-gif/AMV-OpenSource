"""Validated scene intent and timing for the opt-in Canvas treatments."""
import re

SCENE_STYLES = ("DOC-06", "BENTO-07")
INTENTS = {
    "DOC-06": {"route": "spoken-route", "sequence": "spoken-sequence"},
    "BENTO-07": {"focus": "spoken-metric", "compare": "bar-chart"},
}
LIMITS = {"route": (2, 3), "sequence": (2, 3), "focus": (1, 1), "compare": (2, 4)}


def scene_overrides(plan, scenes, project_style):
    if project_style not in SCENE_STYLES:
        raise ValueError("Scene plan requires project style DOC-06 or BENTO-07. Omit --scene-plan for a single-style project.")
    if (not isinstance(plan, dict) or set(plan) != {"version", "scenes"}
            or type(plan["version"]) is not int or plan["version"] not in (1, 2) or not isinstance(plan["scenes"], list)):
        raise ValueError("Scene plan must have version 1 or 2 and a scenes array.")
    directed = plan["version"] == 2
    rounds = {scene.get("round", index) for index, scene in enumerate(scenes, 1)}
    overrides = {}
    keys = {"round", "style", "intent", "beats"} if directed else {"round", "style"}
    for entry in plan["scenes"]:
        allowed = (keys, keys | {"title"}) if directed else (keys,)
        if not isinstance(entry, dict) or set(entry) not in allowed:
            raise ValueError(f"Scene plan has invalid entry keys. Required: {', '.join(sorted(keys))}.")
        if "title" in entry and (not isinstance(entry["title"], str) or
                entry["title"] != entry["title"].strip() or
                not re.fullmatch(r"[^\x00-\x1f\x7f]{1,45}", entry["title"])):
            raise ValueError("Scene plan title must be one line of 1 to 45 characters.")
        round_no, style = entry["round"], entry["style"]
        if type(round_no) is not int or round_no not in rounds or round_no in overrides:
            raise ValueError(f"Scene plan round {round_no!r} must exist and occur only once.")
        if style not in SCENE_STYLES:
            raise ValueError(f"Scene plan round {round_no} does not support {style!r}. Use DOC-06, BENTO-07 or omit the round.")
        if directed:
            intent, labels = entry["intent"], entry["beats"]
            if not isinstance(intent, str) or intent not in INTENTS[style]:
                raise ValueError(f"Scene plan round {round_no} has unsupported intent {intent!r} for {style}.")
            low, high = LIMITS[intent]
            if (not isinstance(labels, list) or not low <= len(labels) <= high
                    or not all(isinstance(label, str) and label == label.strip() and
                               re.fullmatch(r"[\w][\w -]{0,31}", label) for label in labels)):
                raise ValueError(f"Scene plan round {round_no} needs {low}–{high} short, plain-text beat labels.")
        overrides[round_no] = style
    if directed and set(overrides) != rounds:
        raise ValueError("Scene plan version 2 needs a treatment for every round. Use version 1 to inherit a project style.")
    return overrides


def render_treatment(style, metrics):
    if style == "DOC-06":
        return "documentary-map"
    if 2 <= len(metrics) <= 4 and metrics[0]["unit"] and len({metric["unit"] for metric in metrics}) == 1:
        return "bar-chart"
    return "feature-grid"


def word_key(text):
    return re.sub(r"^\W+|\W+$", "", text.lower())


def metric_word_key(word):
    return word.lower().lstrip('([{\"').rstrip('.,;:!?)]}\"')


def find_phrase(phrase, words, first, key=word_key):
    keys = [key(word) for word in phrase.split()]
    for index in range(first, len(words)-len(keys)+1):
        if keys == [key(token["word"]) for token in words[index:index+len(keys)]]:
            return index
    return None


def resolve_design(scene, entry, metrics):
    intent = entry["intent"]
    treatment = INTENTS[entry["style"]][intent]
    labels = entry["beats"]
    if intent == "compare" and (render_treatment("BENTO-07", metrics) != "bar-chart" or len(metrics) != len(labels)):
        return "feature-grid", None, "comparison needs one compatible source metric per label with a shared recognized unit"
    if intent == "focus" and (len(metrics) != 1 or not metrics[0]["unit"]):
        return "feature-grid", None, "metric focus needs exactly one source metric with a recognized unit"
    words = scene.get("wordTokens", [])
    beats, cursor = [], 0
    for index, label in enumerate(labels):
        pos = find_phrase(label, words, cursor)
        if pos is None:
            return "feature-grid", None, f"{label!r} is missing or out of order in the timed words"
        cursor = pos + len(label.split())
        if intent in ("compare", "focus"):
            pos = find_phrase(metrics[index]["raw"], words, cursor, metric_word_key)
            if pos is None or any(token["word"].rstrip('")]').endswith((".", "!", "?"))
                                  for token in words[cursor-1:pos]):
                return "feature-grid", None, f"source value for {label!r} must follow its label in the same sentence"
            cursor = pos + len(metrics[index]["raw"].split())
        frame = words[pos]["startFrame"]
        if beats and frame <= beats[-1]["frame"]:
            return "feature-grid", None, "visual beats need distinct caption start frames"
        beats.append({"label": label, "frame": frame})
    return treatment, {"intent": intent, "beats": beats}, None
