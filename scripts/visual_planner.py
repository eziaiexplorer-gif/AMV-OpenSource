"""Deterministic, source-backed visual plans for the registered studio styles."""
import re
from textwrap import shorten


DOMAIN_RULES = [
    ("coffee", r"\b(kopi|coffee|espresso|grinder|dripper|pour over|cangkir|biji)\b", "cup"),
    ("footwear", r"\b(sepatu|shoe|sol|outsole|insole|alas kaki|busa|karet)\b", "shoe"),
    ("energy", r"\b(panel|surya|solar|listrik|baterai|battery|energi|watt)\b", "solar"),
    ("network", r"\b(jaringan|server|router|data|algoritma|internet|node|komputasi|pipeline)\b", "server"),
    ("space", r"\b(satelit|satellite|orbit|roket|planet|angkasa)\b", "satellite"),
    ("finance", r"\b(rupiah|biaya|harga|uang|bank|investasi|rupiah|anggaran|tabungan)\b", "coins"),
    ("city", r"\b(desa|kota|rumah|bangunan|gedung|pulau|warga|konstruksi|house|building)\b", "house"),
    ("retail", r"\b(toko|ruangan|rak|ritel|retail|store|pelanggan|konsumen|restoran|meja)\b", "store"),
    ("water", r"\b(air|pemanas|pipa|pipe|katup|valve|pompa|ketel|boiler|water)\b", "vessel"),
]

OBJECT_RULES = [
    ("cup", r"\b(kopi|coffee|cangkir|espresso)\b"),
    ("grinder", r"\b(grinder|penggiling|biji)\b"),
    ("shoe", r"\b(sepatu|shoe|alas kaki)\b"),
    ("layers", r"\b(sol|outsole|insole|busa|karet|lapisan)\b"),
    ("solar", r"\b(panel|surya|solar)\b"),
    ("battery", r"\b(baterai|battery)\b"),
    ("server", r"\b(server|komputasi|komputer)\b"),
    ("network", r"\b(jaringan|router|internet|node|pipeline)\b"),
    ("satellite", r"\b(satelit|satellite|orbit)\b"),
    ("rocket", r"\b(roket|rocket)\b"),
    ("coins", r"\b(uang|rupiah|biaya|harga|tabungan|anggaran|investasi)\b"),
    ("house", r"\b(rumah|bangunan|gedung|desa|kota)\b"),
    ("store", r"\b(toko|rak|restoran|ritel|retail)\b"),
    ("vessel", r"\b(pemanas|ketel|boiler|water|pompa)\b"),
    ("pipe", r"\b(pipa|mengalir|aliran)\b"),
]

ACTION_RULES = [
    ("cutaway", r"\b(bongkar|bedah|lapisan|isi dalam|di balik|x-ray|tembus pandang)\b"),
    ("compare", r"\b(vs|dibanding|lawan|versus|perbandingan)\b"),
    ("reject", r"\b(bukan|jangan|salah|mitos|bohong)\b"),
    ("grow", r"\b(naik|melonjak|tumbuh|bangun|bertambah|meningkat)\b"),
    ("flow", r"\b(mengalir|tahap|proses|pertama|kedua|ketiga|lanjut|alur|tiba|menuju|arrives?|toward)\b"),
    ("focus", r"\b(kesimpulan|pemenang|solusi|ringkasan)\b"),
]

CHARACTER_ACTIONS = {
    "jalan": "walk", "berjalan": "walk", "melangkah": "walk",
    "lari": "run", "berlari": "run",
    "lompat": "jump", "melompat": "jump",
    "lambai": "wave", "melambai": "wave",
    "tunjuk": "point", "menunjuk": "point",
    "angguk": "nod", "mengangguk": "nod",
    "walk": "walk", "walks": "walk", "walking": "walk",
    "run": "run", "runs": "run", "running": "run",
    "jump": "jump", "jumps": "jump", "jumping": "jump",
    "wave": "wave", "waves": "wave", "waving": "wave",
    "point": "point", "points": "point", "pointing": "point",
    "nod": "nod", "nods": "nod", "nodding": "nod",
}
CHARACTER_EXPRESSIONS = {
    "fokus": "focused", "serius": "focused", "konsentrasi": "focused",
    "terkejut": "surprised", "kaget": "surprised", "heran": "surprised",
    "tersenyum": "happy", "senyum": "happy", "senang": "happy", "gembira": "happy", "tertawa": "happy",
    "cemas": "worried", "khawatir": "worried", "takut": "worried",
    "sedih": "sad", "murung": "sad", "menangis": "sad",
    "marah": "angry", "kesal": "angry",
    "focus": "focused", "focused": "focused", "concentrates": "focused",
    "surprised": "surprised", "startled": "surprised", "shocked": "surprised",
    "smile": "happy", "smiles": "happy", "smiling": "happy", "happy": "happy",
    "worried": "worried", "afraid": "worried", "anxious": "worried",
    "sad": "sad", "cries": "sad", "crying": "sad", "angry": "angry", "upset": "angry",
}


def timed_character_cues(tokens, vocabulary, label):
    beats = []
    previous = ""
    for token in tokens:
        raw = token["word"].casefold()
        word = re.sub(r"\W", "", raw)
        cue = vocabulary.get(word)
        if cue and previous not in {"tidak", "tak", "jangan", "bukan", "not", "never", "dont"}:
            beats.append({label: cue, "frame": token["startFrame"]})
        previous = "" if raw.endswith((".", "!", "?")) else word
    return beats


def diagram_steps(text, scene):
    stops = re.finditer(r"`[^`]+`|[,;]|[.!?](?=\s)|\b(?:kemudian|selanjutnya|lalu)\b", text, re.I)
    spans = [(match.start(), match.end()) for match in stops if not match.group().startswith("`")]
    starts = [0, *(stop for _, stop in spans)]
    ends = [*(start for start, _ in spans), len(text)]
    tokens = scene.get("wordTokens", [])
    steps = []
    for start, end in zip(starts, ends):
        source = text[start:end]
        clause = source.strip(" .,:;")
        if not clause:
            continue
        detail = re.search(r"`([^`]+)`", clause)
        label = (clause[:detail.start()] + clause[detail.end():]).strip(" :") if detail else clause
        word_index = len(text[:start + len(source) - len(source.lstrip())].split())
        frame = tokens[min(word_index, len(tokens) - 1)]["startFrame"] if tokens and steps else scene["startFrame"]
        steps.append({
            "label": shorten(label or clause, width=42, placeholder="…"),
            "detail": detail.group(1) if detail else clause,
            "monospace": detail is not None,
            "startFrame": frame,
        })
        if len(steps) == 4:
            break
    return steps or [{"label": text, "detail": text, "monospace": False, "startFrame": scene["startFrame"]}]


def detect_domain(text):
    matches = [(len(re.findall(pattern, text, re.I)), domain, primitive)
               for domain, pattern, primitive in DOMAIN_RULES]
    count, domain, primitive = max(matches, key=lambda match: match[0])
    return (domain, primitive) if count else ("general", "document")


def plan_scene(scene, style_id):
    text = scene.get("narration", "").strip()
    subject = shorten(text, width=54, placeholder="…")
    domain, default_object = detect_domain(text)
    objects = []
    for primitive, regex in OBJECT_RULES:
        match = re.search(regex, text, re.I)
        if match:
            objects.append({"kind": primitive, "label": match.group(), "sourceSpan": list(match.span())})
    objects = sorted(objects, key=lambda obj: obj["sourceSpan"][0])[:5]
    if not objects:
        objects = [{"kind": default_object, "label": subject, "sourceSpan": [0, len(text)], "illustrative": True}]
    clauses = [part.strip(" ,;:.") for part in re.split(r"[,;\n]|(?<=[.!?])\s+|\b(?:kemudian|selanjutnya|lalu)\b", text, flags=re.I)]
    clauses = [shorten(part, width=42, placeholder="…") for part in clauses if part.strip(" .")]
    if len(clauses) < 2 and len(objects) > 1:
        clauses = [obj["label"] for obj in objects]
    if not clauses:
        clauses = [subject]
    cues = []
    tokens = scene.get("wordTokens", [])
    for action, regex in ACTION_RULES:
        match = re.search(regex, text, re.I)
        if not match:
            continue
        keyword = match.group().split()[0].lower()
        token = next((t for t in tokens if re.sub(r"[^\w-]", "", t["word"]).lower() == keyword), None)
        cues.append({"action": action, "keyword": match.group(), "sourceSpan": list(match.span()),
                     "frame": token.get("animTriggerFrame", token["startFrame"]) if token else scene["startFrame"],
                     "durationFrames": 30})
    years = [match.group(1) for match in re.finditer(r"\b(?:tahun|year|sejak|pada|era)\s+((?:1[5-9]\d{2}|20\d{2}))\b", text, re.I)]
    for match in re.finditer(r"\b(1[5-9]\d{2}|20\d{2})\s*(?:–|-|hingga|sampai)\s*(1[5-9]\d{2}|20\d{2})\b", text, re.I):
        years.extend(match.groups())
    # Labels and dates always retain source provenance. Illustrations represent
    # a topic; they do not assert scientific geometry or historical geography.
    plan = {"version": 1, "style": style_id, "domain": domain, "subject": subject,
            "objects": objects, "steps": clauses[:5], "years": list(dict.fromkeys(years))[:6],
            "cues": cues, "illustrative": True, "sourceText": text,
            "connections": [{"from": i, "to": i + 1} for i in range(min(4, len(clauses) - 1))]}
    if style_id == "D5":
        plan["diagramSteps"] = diagram_steps(text, scene)
    if style_id in ("D7", "D8"):
        plan["characterBeats"] = timed_character_cues(tokens, CHARACTER_ACTIONS, "action")
        plan["characterExpressions"] = timed_character_cues(tokens, CHARACTER_EXPRESSIONS, "expression")
    return plan


def attach_visual_plans(timeline, blueprint):
    for scene, planned in zip(timeline["scenes"], blueprint["scenes"]):
        scene["visualPlan"] = planned["visualPlan"]
    return timeline
