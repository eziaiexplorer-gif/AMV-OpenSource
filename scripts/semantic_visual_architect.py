#!/usr/bin/env python3
"""
Context-Aware Semantic Visual Architect (`semantic_visual_architect.py` v5.1.0)
Fixes AMV-03 & AMV-15:
- Implements all 10 Studio Style Archetypes (`VS-01`, `ISO-02`, `RAD-03`, `PAN-04`, `TH-05`, `DOC-06`,
  `BENTO-07`, `NODE-08`, `SIM-09`, `SHADER-10`).
- Raises a clear `ValueError` (and non-zero CLI exit code) if an unknown `--style` is passed.
- Generates source-backed object/step/cue plans for the actual renderers.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

from metric_numbers import extract_metrics_and_numbers
from scene_plan import render_treatment, resolve_design, scene_overrides
from visual_planner import detect_domain


VERSION = "5.1.0"

LEGACY_STYLE_ALIASES = {
    "REF-04": "VS-01",
    "A1": "ISO-02",
    "A2": "RAD-03",
    "A3": "PAN-04",
    "TH-1": "TH-05",
    "TH-2": "TH-05",
    "TH-3": "TH-05",
    "TH-4": "TH-05",
    "CH-01": "DOC-06",
    "C1": "BENTO-07",
    "C2": "NODE-08",
    "C3": "BENTO-07",
    "E1": "SIM-09",
}

ARCHETYPE_RULES = [
    {
        "id": "VS-01",
        "name": "Source-Backed Object Comparison & Schematic Cutaway",
        "layoutMode": "twin-track-xray",
        "keywords": ["vs", "dibanding", "lebih hemat", "perbandingan", "biaya", "efisiensi", "uji", "dyno", "x-ray"],
        "palette": {
            "bgPrimary": "#071713",
            "bgSecondary": "#020806",
            "accentHero": "#00F5D4",
            "accentContender": "#F43F5E",
            "accentWarning": "#FACC15",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Two comparison cards or a single centered subject; source-word cutaway cues",
        "referenceFile": "references/context-visual-intelligence.md"
    },
    {
        "id": "ISO-02",
        "name": "Neon Isometric Room & Topic Objects",
        "layoutMode": "isometric-cutaway-room",
        "keywords": ["psikologi", "ruangan", "harga", "uang", "bisnis", "marketing", "strategi", "konsumen"],
        "palette": {
            "bgPrimary": "#0A221C",
            "bgSecondary": "#030907",
            "accentHero": "#00F5D4",
            "accentContender": "#A3E635",
            "accentWarning": "#F43F5E",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Vector isometric room, floor grid, and up to three source objects",
        "referenceFile": "references/threejs-isometric-engine.md"
    },
    {
        "id": "RAD-03",
        "name": "Radar Sweep & Topic Illustration",
        "layoutMode": "radar-orbital-hud",
        "keywords": ["satelit", "antariksa", "orbit", "jembatan", "terowongan", "radar", "laser", "lidar", "struktur"],
        "palette": {
            "bgPrimary": "#041B15",
            "bgSecondary": "#020B08",
            "accentHero": "#A3E635",
            "accentContender": "#00F5D4",
            "accentWarning": "#FACC15",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Concentric rings, rotating radar sweep, and central topic object",
        "referenceFile": "references/style-presets.md"
    },
    {
        "id": "PAN-04",
        "name": "Continuous Horizontal Panning 3-Station Workbench",
        "layoutMode": "horizontal-panning-workbench",
        "keywords": ["stasiun", "tahap", "inspeksi", "meja kerja", "workbench", "komponen", "alat"],
        "palette": {
            "bgPrimary": "#0B192C",
            "bgSecondary": "#040911",
            "accentHero": "#38BDF8",
            "accentContender": "#EF4444",
            "accentWarning": "#FACC15",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Continuous pan across up to three source-backed workbench stations",
        "referenceFile": "references/style-presets.md"
    },
    {
        "id": "TH-05",
        "name": "Smart Pose, Head-Crown & Hand-Gesture Talking-Head Suite",
        "layoutMode": "talking-head-overlay-suite",
        "keywords": ["talking head", "pembicara", "kamera", "vlog", "presentasi", "penjelasan", "roto"],
        "palette": {
            "bgPrimary": "#111318",
            "bgSecondary": "#07080A",
            "accentHero": "#EC4899",
            "accentContender": "#3B82F6",
            "accentWarning": "#FACC15",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Safe footage panel, measured pose overlays, and four compatible frame treatments; no foreground mask",
        "referenceFile": "references/talking-head-engine.md"
    },
    {
        "id": "DOC-06",
        "name": "Illustrated Documentary Map & Source Years",
        "layoutMode": "chrono-relief-documentary",
        "keywords": ["sejarah", "abad", "kekaisaran", "perang", "raja", "kuno", "misteri", "tahun", "dinasti", "dokumenter"],
        "palette": {
            "bgPrimary": "#0E0B08",
            "bgSecondary": "#050403",
            "accentHero": "#D4AF37",
            "accentContender": "#B91C1C",
            "accentWarning": "#F59E0B",
            "textPrimary": "#F5F0E6"
        },
        "cameraStyle": "Parchment contours, illustrated route, source note, and source years",
        "referenceFile": "references/style-presets.md"
    },
    {
        "id": "BENTO-07",
        "name": "Bento Feature Mosaic & Progressive Spotlight",
        "layoutMode": "tilted-bento-grid",
        "keywords": ["bento", "dashboard", "fitur", "spesifikasi", "statistik", "data", "performa", "ringkasan", "aplikasi"],
        "palette": {
            "bgPrimary": "#090D16",
            "bgSecondary": "#030509",
            "accentHero": "#38BDF8",
            "accentContender": "#A855F7",
            "accentWarning": "#FACC15",
            "textPrimary": "#F8FAFC"
        },
        "cameraStyle": "Four asymmetric feature cards with progressive spotlight",
        "referenceFile": "references/style-presets.md"
    },
    {
        "id": "NODE-08",
        "name": "Contextual Flowchart, Animated Spline Pipeline & System Architecture",
        "layoutMode": "contextual-node-flowchart",
        "keywords": ["alur", "flowchart", "sistem", "cara kerja", "pipeline", "proses", "koneksi", "jaringan", "algoritma", "node"],
        "palette": {
            "bgPrimary": "#061512",
            "bgSecondary": "#020806",
            "accentHero": "#10B981",
            "accentContender": "#06B6D4",
            "accentWarning": "#F59E0B",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Up to four source-backed nodes, curved connections, and animated packets",
        "referenceFile": "references/style-presets.md"
    },
    {
        "id": "SIM-09",
        "name": "Low-Poly Illustration & Day-Night Build Reveal",
        "layoutMode": "lowpoly-world-timelapse",
        "keywords": ["desa", "kota", "pulau", "warga", "bangun", "time-lapse", "komentar", "rumah", "gedung", "simulasi"],
        "palette": {
            "bgPrimary": "#1E3A5F",
            "bgSecondary": "#0F291E",
            "accentHero": "#FACC15",
            "accentContender": "#4ADE80",
            "accentWarning": "#F59E0B",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Illustrated island, source object assembly reveal, and day-sunset-night transition",
        "referenceFile": "references/lowpoly-world-sim-engine.md"
    },
    {
        "id": "SHADER-10",
        "name": "Generative WebGL Waves & Audio-Reactive Particles",
        "layoutMode": "generative-shader-particles",
        "keywords": ["shader", "partikel", "gelombang", "energi", "fisika", "kuantum", "simulasi", "abstrak", "glsl"],
        "palette": {
            "bgPrimary": "#090614",
            "bgSecondary": "#030207",
            "accentHero": "#C084FC",
            "accentContender": "#22D3EE",
            "accentWarning": "#F472B6",
            "textPrimary": "#FFFFFF"
        },
        "cameraStyle": "Procedural GLSL wave field and measured-audio particle energy; Canvas particle fallback",
        "referenceFile": "references/opus55-styles-and-api.md"
    }
]

REFERENCE_STYLES = {
    "D1": ("SVG Motion Launch", "opus-svg-gsap-launch", "#efe2c9", "#ded1b6", "#25382d", "#a14024"),
    "D2": ("3D Assembly and Exploded View", "opus-three-glsl-sim", "#e0edf1", "#9fb2bd", "#142d3b", "#b3421d"),
    "D3": ("Generative Shader Art", "opus-glsl-shader-art", "#112949", "#060b1b", "#f0f7ff", "#9dd5ff"),
    "D4": ("Beat-Reactive Particles", "opus-canvas-audio-reactive", "#253238", "#0e1b21", "#f4efe1", "#ffd58c"),
    "D5": ("Narrated Diagram Deck", "opus-html-narrated-deck", "#f4efe5", "#d9ddcb", "#182f29", "#9c2c43"),
    "D6": ("Pixel Physics", "opus-pixel-physics", "#314959", "#101e2b", "#fdf0c8", "#ffbb73"),
    "D7": ("Stickman", "stickman-2d", "#e9efdb", "#b8c7a4", "#142d2c", "#ac482d"),
    "D8": ("Karakter 2D", "illustrated-character-2d", "#f7e6cb", "#dabd96", "#3c2923", "#a5482f"),
}
VALID_STYLE_IDS = {r["id"] for r in ARCHETYPE_RULES} | REFERENCE_STYLES.keys()

ROUND_CAMERA_VARIATIONS = [
    {"angleName": "WIDE_ESTABLISHING_HOOK", "camPos": [16.0, 13.5, 16.0], "zoom": 1.0, "focusMode": "DUAL_HERO"},
    {"angleName": "LEFT_TRACK_TELEMETRY_CLOSEUP", "camPos": [-14.0, 11.8, 15.5], "zoom": 1.16, "focusMode": "TRACK_A_FOCUS"},
    {"angleName": "INTERNAL_XRAY_MACRO_DOLLY", "camPos": [12.0, 9.5, 12.0], "zoom": 1.28, "focusMode": "XRAY_INTERNAL_PEEL"},
    {"angleName": "HIGH_ISOMETRIC_VERDICT_OVERVIEW", "camPos": [0.0, 17.5, 18.0], "zoom": 1.08, "focusMode": "VERDICT_SPOTLIGHT"},
    {"angleName": "SIDE_PROFILE_STRESS_SCAN", "camPos": [18.5, 8.5, 4.0], "zoom": 1.18, "focusMode": "PROFILE_SCAN"},
    {"angleName": "FINAL_SUMMARY_ORBIT", "camPos": [-15.0, 14.0, 15.0], "zoom": 1.04, "focusMode": "SUMMARY_LOCK"},
]

VERB_CHOREOGRAPHY_MAP = [
    (r"\b(bongkar|bedah|isi dalam|di balik|x-ray|tembus pandang)\b", "VISUAL_CUTAWAY_PEEL", "Fade outer shell to 0.25 opacity, sweep emissive laser plane across Y-axis to reveal internal core mesh, dolly camera 1.22x"),
    (r"\b(vs|dibanding|lawan|mana lebih|pilih mana|versus)\b", "TWIN_TRACK_DYNO_SPLIT", "Activate dual left/right pedestals (#00F5D4 vs #F43F5E) with synchronized proportional telemetry bars"),
    (r"\b(bukan|jangan|tanpa|salah|bohong|mitos|boncos|rugi)\b", "CRIMSON_STRIKETHROUGH_SHAKE", "Draw 6px #EF4444 animated brush strikethrough across myth text with +/-6px horizontal dampened shake"),
    (r"\b(naik|melonjak|tembus|tinggi|jutaan|miliar|persen|%)\b", "AXIS_RESCALE_ODOMETER", "Roll odometer digits with expoOut and spike telemetry bar using backOut overshoot (1.25)"),
    (r"\b(mengalir|tahap|proses|pertama|kedua|ketiga|lanjut)\b", "STAGGERED_NODE_PIPELINE", "Emit glowing spline pulses along connector paths with 4-frame staggered card cascade"),
    (r"\b(kesimpulan|pemenang|hemat|solusi|simpan|ikuti)\b", "VERDICT_SPOTLIGHT_LOCK", "Dim losing side to 0.35 opacity, spotlight winning prop with emerald/gold rim light, pop verdict scorecard"),
]


EXTRA_INTENTS = {
    "D1": "svg product launch|peluncuran svg|logo reveal|wordmark reveal|reveal logo|logo terungkap|svg launch",
    "D2": "exploded view|exploded|exploded assembly|3d assembly|rakitan 3d|rakitan terurai|urai komponen|exploded 3d",
    "D3": "glsl prism|prisma glsl|generative shader art|prism shader|shader abstrak",
    "D4": "beat reactive|audio reactive|ketukan musik|bereaksi terhadap audio|partikel mengikuti beat",
    "D5": "annotated diagram|diagram beranotasi|diagram rumus|diagram langkah|narrated diagram|diagram narasi",
    "D6": "pixel physics|pixel collisions|tumbukan piksel|fisika piksel",
    "DOC-06": "documentary|historical timeline|archive map|archival route maps|roman empire|historical map",
    "SIM-09": "low poly town|city day night|isometric city|day night cycle",
    "BENTO-07": "feature grid|data visualization|bar chart|mobile app|grafik data",
    "VS-01": "product comparison|cutaway comparison|versus|breakdown comparison",
    "PAN-04": "workbench inspection|assembly steps|inspection stations",
    "RAD-03": "orbital radar|satellite orbit",
    "NODE-08": "flow diagram|network diagram|system flow",
}
D2_BUILTIN_ASSEMBLIES = {
    "coffee": "dripper|pour over|filter kopi|corong kopi",
    "energy": "baterai|battery|panel surya|solar panel|solar panels",
    "water": "pipa|pipe|katup|valve",
    "city": "rumah|house|gedung|building",
    "retail": "toko|store",
    "space": "satelit|satellite",
    "network": "server|server rack|rak server",
}
STYLE_PREREQUISITES = {
    "TH-05": ["input footage", "transcript or timed captions"],
    "D2": ["Three.js", "WebGL", "supported built-in assembly or self-contained GLB"],
    "D3": ["WebGL"],
    "D4": ["audio envelope from generated or supplied audio"],
    "D6": ["Matter.js"],
}
ROAD_SUBJECT = re.compile(r"\b(?:road|jalan|track)\b.*\b(?:van|vehicle|motor|mobil|bike|car)\b"
                          r"|\b(?:van|vehicle|motor|mobil|bike|car)\b.*\b(?:road|jalan|track)\b")
CUSTOM_INTERFACE = re.compile(r"\b(?:playhead|theme ripple|match cut ui)\b")
PORTRAIT_INTENT = re.compile(r"\b(?:talking head|speaker to camera|on camera presenter|"
                             r"wawancara|video pembicara|roto(?:scope)?)\b")


def intent_words(text):
    return " " + " ".join(re.findall(r"[^\W_]+", text.casefold())) + " "


def select_preset(style):
    if style in REFERENCE_STYLES:
        name, layout, background, shade, ink, accent = REFERENCE_STYLES[style]
        return {
            "id": style, "name": name, "layoutMode": layout,
            "palette": {"bgPrimary": background, "bgSecondary": shade, "textPrimary": ink,
                        "accentHero": accent, "accentContender": accent, "accentWarning": "#f9cf85"},
            "referenceFile": "references/opus55-styles-and-api.md",
        }
    return next(rule for rule in ARCHETYPE_RULES if rule["id"] == style)


def resolve_style(text, requested=None, *, input_video=False, model_glb=False, unavailable=None):
    """Pick a supported visual route and explain what the brief cannot get from it."""
    requested = (requested or "").strip().upper()
    mode = "default" if not requested else "auto" if requested == "AUTO" else "explicit"
    unavailable = unavailable or {}
    decision = {"mode": mode, "status": "selected", "confidence": "high", "fallback": False,
                "alternatives": [], "unmetPrerequisites": []}

    if input_video and model_glb:
        raise ValueError("Choose talking-head footage or a D2 model project.")
    if mode == "explicit":
        style = LEGACY_STYLE_ALIASES.get(requested, requested)
        if style not in VALID_STYLE_IDS:
            raise ValueError(f"Unsupported style archetype '{requested}'. Valid styles: {', '.join(sorted(VALID_STYLE_IDS))}.")
        if input_video and style != "TH-05":
            raise ValueError("Use TH-05 for an input talking-head video.")
        if model_glb and style != "D2":
            raise ValueError("--model-glb requires style D2.")
        reason = f"Requested {requested}" + (f" (alias for {style})." if requested != style else ".")
        if style == "TH-05" and not input_video:
            reason += " Illustration only. Tracking and talking-head edits require footage."
            decision.update(status="partial", unmetPrerequisites=["Input footage for talking-head editing."])
        if style in unavailable:
            raise ValueError(f"Style {style} requires {', '.join(unavailable[style])}. Run npm ci in the studio project.")
    elif input_video:
        style, reason = "TH-05", "Footage selects the talking-head editor."
    elif model_glb:
        style, reason = "D2", "A supplied GLB selects the assembly renderer."
        if style in unavailable:
            raise ValueError(f"Style D2 requires {', '.join(unavailable[style])}. Run npm ci in the studio project.")
    else:
        words = intent_words(text)
        if ROAD_SUBJECT.search(words):
            decision["unmetPrerequisites"].append("Vehicle motion on a road needs an authored 3D scene with a road and vehicle rig.")
        if PORTRAIT_INTENT.search(words):
            decision["unmetPrerequisites"].append("Supply input footage and a transcript or timed captions for TH-05.")
        blocked = bool(decision["unmetPrerequisites"])
        matches = {}
        for rule in ARCHETYPE_RULES:
            if rule["id"] != "TH-05":
                matches[rule["id"]] = [(kw, 1) for kw in rule["keywords"] if intent_words(kw) in words]
        for style_id, cues in EXTRA_INTENTS.items():
            matches.setdefault(style_id, []).extend((cue, 3) for cue in cues.split("|") if intent_words(cue) in words)
        if re.search(r"\b(?:stick ?man|figur garis)\b", words):
            matches["D7"] = [("stickman / figur garis", 6)]
        if re.search(r"\b(?:animasi karakter|karakter 2d|character animation|2d character)\b", words):
            matches["D8"] = [("character animation / animasi karakter", 6)]

        scores = {name: sum(score for _, score in found) for name, found in matches.items() if found}
        highest = max(scores.values(), default=0)
        best = sorted(name for name, score in scores.items() if score == highest)
        style = best[0] if len(best) == 1 else "VS-01"
        if style == "D2":
            domain, _ = detect_domain(words)
            subjects = D2_BUILTIN_ASSEMBLIES.get(domain, "").split("|")
            if not any(subject and intent_words(subject) in words for subject in subjects):
                decision["unmetPrerequisites"].append("Supply a self-contained GLB for this assembly or use a supported built-in product.")
                blocked = True
        if style in unavailable:
            decision["unmetPrerequisites"].extend(f"Install the project's locked {pkg} asset." for pkg in unavailable[style])
            blocked = True
        if blocked or len(best) != 1:
            style = "VS-01"
            decision.update(status="fallback", confidence="low", fallback=True, alternatives=best)
            if blocked:
                reason = "Using the VS-01 illustration fallback because the requested scene needs additional inputs or authoring."
            elif best:
                reason = "Several styles matched equally. Choose one explicitly to resolve the tie."
            else:
                reason = "No supported visual intent matched. Using the VS-01 illustration fallback."
        else:
            cues = ", ".join(cue for cue, _ in matches[style])
            decision.update(confidence="high" if highest >= 3 else "medium",
                            alternatives=sorted(name for name, score in scores.items() if name != style and score >= 3))
            reason = f"Matched {style} using {cues}."
            if CUSTOM_INTERFACE.search(words):
                decision.update(status="partial", confidence="medium",
                                unmetPrerequisites=["A working app timeline or exact UI choreography needs an authored scene."])
            if style == "D1" and (" wordmark " in words or " logo " in words):
                decision.update(status="partial",
                                unmetPrerequisites=["An exact brand mark or layout needs supplied artwork and an authored reveal."])

    decision.update(selectedStyle=style, reason=reason, prerequisites=STYLE_PREREQUISITES.get(style, []))
    return select_preset(style), decision


def detect_archetype(text: str, preferred_style: str = "") -> Dict[str, Any]:
    return resolve_style(text, preferred_style)[0]


def build_semantic_blueprint(timeline_data: Dict[str, Any], preferred_style: str = "") -> Dict[str, Any]:
    from visual_planner import plan_scene
    scenes = timeline_data.get("scenes", [])
    full_text = " ".join(
        f"{s.get('hookText', '')} {s.get('uiCardText', '')} {s.get('narration', '')}"
        for s in scenes
    )
    saved_decision = timeline_data.get("styleDecision") or {}
    saved_style = saved_decision.get("selectedStyle")
    requested = (preferred_style or "").strip().upper()
    if saved_style in VALID_STYLE_IDS and requested in ("", saved_style):
        archetype, decision = select_preset(saved_style), saved_decision
    else:
        archetype, decision = resolve_style(full_text, preferred_style)

    overrides = scene_overrides(timeline_data["scenePlan"], scenes, archetype["id"]) if "scenePlan" in timeline_data else None
    scene_plan = timeline_data.get("scenePlan", {})
    directed = {entry["round"]: entry for entry in scene_plan["scenes"]} if scene_plan.get("version") == 2 else {}
    scene_blueprints = []
    metric_warnings = []
    scene_plan_warnings = []
    for idx, sc in enumerate(scenes):
        round_no = sc.get("round", idx + 1)
        scene_style = overrides.get(round_no, archetype["id"]) if overrides is not None else archetype["id"]
        active_archetype = archetype if scene_style == archetype["id"] else select_preset(scene_style)
        sc_text = f"{sc.get('hookText', '')} {sc.get('uiCardText', '')} {sc.get('narration', '')}"
        metric_text = timeline_data.get("metricSourceText") or sc.get("narration") or sc_text
        if scene_style == "D5":
            metric_text = re.sub(r"`[^`]+`", "", metric_text)
        warnings = []
        metrics = extract_metrics_and_numbers(metric_text, locale=timeline_data.get("numberLocale", "auto"), warnings=warnings)
        metric_warnings.extend(f"Round {round_no}: {warning}" for warning in warnings)
        render_fields = {}
        if overrides is not None:
            treatment = render_treatment(scene_style, metrics)
            render_fields.update(renderStyle=scene_style, renderTreatment=treatment, palette=active_archetype["palette"])
            if round_no in directed:
                treatment, design, reason = resolve_design(sc, directed[round_no], metrics)
                render_fields.update(renderTreatment=treatment, renderDesign=design)
                if reason:
                    scene_plan_warnings.append(f"Round {round_no}: using a feature grid because {reason}.")
            elif treatment == "feature-grid":
                scene_plan_warnings.append(f"Round {round_no}: using the Bento feature grid. A bar chart needs 2–4 source metrics with the same recognized unit.")
        choreography = []
        for regex, action_code, desc in VERB_CHOREOGRAPHY_MAP:
            if re.search(regex, sc_text, flags=re.IGNORECASE):
                choreography.append({"actionCode": action_code, "instruction": desc})

        if not choreography:
            choreography.append({
                "actionCode": "STAGGERED_COMPOUND_REVEAL",
                "instruction": "Assemble multi-part 3D/2.5D prop in 4 staggered phases (4 frames per part) using spring60fps(stiffness=180, damping=20)"
            })

        cam_var = ROUND_CAMERA_VARIATIONS[idx % len(ROUND_CAMERA_VARIATIONS)]
        scene_blueprints.append({
            "round": round_no,
            **render_fields,
            "startFrame": sc.get("startFrame", idx * 600),
            "endFrame": sc.get("endFrame", (idx + 1) * 600),
            "semanticSummary": sc.get("uiCardText") or sc.get("hookText") or f"Bagian {idx + 1}",
            "layoutMode": active_archetype["layoutMode"],
            "cameraVariation": cam_var,
            "cameraVariationRole": "reference-only; runtime choreography uses visualPlan.cues",
            "detectedMetrics": metrics,
            "visualPlan": plan_scene(sc, scene_style),
            "verbChoreography": choreography,
            "motionPhysics": {
                "entranceSpring": {"stiffness": 220, "damping": 21, "mass": 1.0},
                "childStaggerFrames": 4,
                "keywordLeadFrames": -2,
                "idleMicroMotion": "editorial-choice"
            }
        })

    return {
        "version": VERSION,
        "status": "CONTEXT_VISUAL_BLUEPRINT_READY",
        "archetype": archetype,
        "metricWarnings": metric_warnings,
        **({"scenePlanWarnings": scene_plan_warnings} if overrides is not None else {}),
        "styleDecision": decision,
        "renderImplementation": (archetype["name"] if archetype["id"] in REFERENCE_STYLES else
                                 "source-backed Canvas vector/isometric styles; SHADER-10 uses local WebGL when available"),
        "scenes": scene_blueprints
    }


def main():
    parser = argparse.ArgumentParser(description="Semantic Context-to-Visual Architect (v5.1.0)")
    parser.add_argument("--timeline", default="src/timeline.json", help="Path to timeline.json")
    parser.add_argument("--style", default="", help="Studio style ID (VS-01..SHADER-10 or D1..D8)")
    parser.add_argument("--out", default="src/visual_blueprint.json", help="Output visual blueprint JSON path")
    args = parser.parse_args()

    tl_path = Path(args.timeline)
    if tl_path.exists():
        timeline_data = json.loads(tl_path.read_text(encoding="utf-8"))
    else:
        timeline_data = {
            "scenes": [
                {
                    "round": 1,
                    "startFrame": 0,
                    "endFrame": 600,
                    "hookText": "Analisis Perbandingan & Mekanisme Utama",
                    "uiCardText": "Tahap 1: Gambaran Umum",
                    "narration": "Kita bahas perbandingan komponen dan cara kerja utamanya secara terukur."
                }
            ]
        }

    try:
        blueprint = build_semantic_blueprint(timeline_data, args.style)
    except ValueError as err:
        print(json.dumps({"status": "ERROR", "error": str(err)}), file=sys.stderr)
        sys.exit(2)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(blueprint, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
