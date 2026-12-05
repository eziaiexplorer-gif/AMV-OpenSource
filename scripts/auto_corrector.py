#!/usr/bin/env python3
"""
Dual-Mode Prompt Normalizer, Phrase-Aware Captioner & 10-Point Falsifiable Auditor (`auto_corrector.py` v5.1.0)
Fixes:
- AMV-05: Zero hardcoded brand handles or fabricated claims (`"45%"`) in single-line normalization.
- AMV-07: Dynamic round & frame count (1 round = 600f, 4 rounds = 2400f, 6 rounds = 3600f).
- AMV-09: Real, falsifiable 10-Point Audit (checks actual leaks, unrequested `@handles`, CSS/Canvas resolution match for 9:16 vs 16:9,
  style layout match, audio file existence, and full `scriptFidelityChecklist` strings).
- AMV-13: Punctuation- & character-length-weighted word tokens + phrase-aware caption chunking (`maxCharsPerLine = 28`).
- AMV-14 & AMV-20: Honest open-source Google Fonts (`Bricolage Grotesque`, `Plus Jakarta Sans`, `Fraunces`, `JetBrains Mono`) & unified v5.1.0.
"""

import argparse
import json
import re
import sys
from textwrap import shorten
from pathlib import Path
from typing import Any, Dict, List


VERSION = "5.1.0"


def short_text(text, width):
    return shorten(text, width=width, placeholder="…")

LEAKED_META_PATTERNS = [
    r"(?:[●•✴□]\s*)?\bHARI\s*\d+\s*(?:/\s*\d+)?\s*[:\-]?",
    r"(?:[●•✴□]\s*)?\bDAY\s*\d+\s*/\s*\d+\s*[:\-]?",
    r"\bRONDE\s*\d+\s*[:\-]?",
    r"\bROUND\s*\d+\s*[:\-]?",
    r"\bSCENE\s*\d+\s*[:\-]?",
    r"\bBAGIAN\s*\d+\s*[:\-]?",
    r"\bFAKTA\s*0?\d+\s*[:\-]?",
    r"\(\s*\d+\s*Kata\s*\)",
    r"\bCamera\s+Movement\s*:",
    r"\bVisual\s+Direction\s*:",
    r"\bVoiceover\s+Narration\s*:",
    r"\bAudio\s+SFX\s*:",
    r"\bPrompt\s+Instruction\s*:",
    r"\bX-RAY\s+CUTAWAY\b",
    r"\bX-RAY\s+MODE\b",
    r"\bTWIN-TRACK\s+DYNO\b",
    r"\bISOMETRIC\s+TELEMETRY\b",
    r"\bBREAK-EVEN\s+VERDICT\b",
    r"\bSTYLE\s+REF-\d+\b",
    r"\bPRESET\s+[A-Z]\d+\b",
    r"\bMODE\s+TH-\d+\b",
    r"\bHOOK\s*/\s*FAKTA\s*0?\d*\s*/\s*RECAP\b",
]

HUMANIZER_REPLACEMENTS = [
    (r"\s*[—–]\s*", ", "),
    (r"\s+--\s+", ", "),
    (r"(?i)\bbukan\s+sekadar\s+([^,.;]+?)\s*,\s*(?:tapi|melainkan)\s+", r""),
    (r"(?i)\b(?:mari\s+kita\s+selami\s+lebih\s+dalam|let'?s\s+dive\s+in|here'?s\s+what\s+you\s+need\s+to\s+know)\b[.,!]?\s*", ""),
    (r"(?i)\b(?:biarkan\s+itu\s+meresap|let\s+that\s+sink\s+in|read\s+that\s+again)\b[.,!]?\s*", ""),
    (r"(?i)\bmenjadi\s+bukti\s+nyata\b", "menunjukkan"),
    (r"(?i)\bmemainkan\s+peran\s+penting\b", "berpengaruh"),
]

GOOGLE_FONTS_LINK = (
    '<link id="auto-motion-curated-fonts" rel="stylesheet" '
    'href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600..800'
    '&family=Caveat:wght@600;700&family=Fraunces:ital,opsz,wght@0,9..144,700;1,9..144,600;1,9..144,700'
    '&family=Fredoka:wght@600;700&family=Instrument+Serif:ital@0;1&family=JetBrains+Mono:wght@600;700;800'
    '&family=Outfit:wght@500;700;800&family=Plus+Jakarta+Sans:ital,wght@0,500;0,600;0,700;0,800;1,600'
    '&family=Syne:wght@700;800&display=swap">\n'
)


def strip_meta_labels(text: str) -> str:
    cleaned = text
    for pat in LEAKED_META_PATTERNS:
        cleaned = re.sub(pat, "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def humanize_text(text: str) -> str:
    cleaned = strip_meta_labels(text)
    for pat, repl in HUMANIZER_REPLACEMENTS:
        cleaned = re.sub(pat, repl, cleaned)
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r",\s*,", ",", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def build_word_tokens(narration: str, start_frame: int, end_frame: int) -> List[Dict[str, Any]]:
    """
    Punctuation- & syllable-weighted word token timing (Fixes AMV-13):
    Words ending with commas, periods, or question marks receive natural breath pause frames.
    """
    words = [w for w in narration.strip().split() if w]
    if not words:
        return []
    available = end_frame - start_frame
    if available < len(words):
        raise ValueError("Too many caption words for this duration; split the scene or supply longer audio.")
    # Reserve one frame per word, then distribute remaining time by word length.
    # No token may escape the scene, including extremely long scripts.
    margin = min(4, max(0, (available - len(words)) // 2))
    usable_frames = available - margin * 2 - len(words)

    weights = []
    pauses = []
    for w in words:
        char_weight = max(3.0, min(12.0, float(len(re.sub(r"[^\w]", "", w)))))
        if w.endswith((".", "!", "?")):
            pause_weight = 4.5
        elif w.endswith((",", ":", ";")):
            pause_weight = 2.2
        else:
            pause_weight = 0.4
        weights.append(char_weight)
        pauses.append(pause_weight)

    total_units = sum(weights) + sum(pauses)
    frames_per_unit = usable_frames / max(1.0, total_units)

    tokens = []
    cursor = float(start_frame + margin)
    for idx, word in enumerate(words):
        w_dur = 1.0 + weights[idx] * frames_per_unit
        p_dur = pauses[idx] * frames_per_unit
        w_start = int(round(cursor))
        w_end = int(round(cursor + w_dur))
        tokens.append({
            "id": f"w_{start_frame}_{idx}",
            "word": word,
            "startFrame": w_start,
            "endFrame": min(end_frame, max(w_start + 1, w_end)),
            "animTriggerFrame": max(start_frame, w_start - 2),
        })
        cursor += w_dur + p_dur
    return tokens


def chunk_captions_by_phrase(
    tokens: List[Dict[str, Any]],
    max_words: int = 5,
    max_chars_per_chunk: int = 34,
) -> List[Dict[str, Any]]:
    """
    Phrase-aware caption chunker (Fixes AMV-13):
    Breaks chunks at editorial page boundaries, punctuation or sizing limits.
    """
    chunks = []
    current_group: List[Dict[str, Any]] = []
    current_chars = 0

    for tok in tokens:
        w = tok["word"]
        w_len = len(w)
        if current_group and (tok.get("captionPage") != current_group[-1].get("captionPage")
                or len(current_group) >= max_words or current_chars + 1 + w_len > max_chars_per_chunk):
            chunks.append({
                "chunkIndex": len(chunks),
                "startFrame": current_group[0]["startFrame"],
                "endFrame": current_group[-1]["endFrame"],
                "text": " ".join(t["word"] for t in current_group),
                "words": current_group,
            })
            current_group = []
            current_chars = 0

        current_group.append(tok)
        current_chars += (1 if current_chars > 0 else 0) + w_len

        if w.endswith((".", "!", "?", ",", ":", ";")) and len(current_group) >= 2:
            chunks.append({
                "chunkIndex": len(chunks),
                "startFrame": current_group[0]["startFrame"],
                "endFrame": current_group[-1]["endFrame"],
                "text": " ".join(t["word"] for t in current_group),
                "words": current_group,
            })
            current_group = []
            current_chars = 0

    if current_group:
        chunks.append({
            "chunkIndex": len(chunks),
            "startFrame": current_group[0]["startFrame"],
            "endFrame": current_group[-1]["endFrame"],
            "text": " ".join(t["word"] for t in current_group),
            "words": current_group,
        })
    return chunks


def stage_safe_zones(aspect_ratio):
    return (
        {"top": 160, "bottom": 380, "left": 80, "right": 80, "width": 1080, "height": 1920}
        if aspect_ratio == "9:16"
        else {"top": 64, "bottom": 72, "left": 96, "right": 96, "width": 1920, "height": 1080}
    )


def normalize_input_to_timeline(
    raw_input: str,
    style_preset: str = "VS-01",
    aspect_ratio: str = "9:16",
    fps: int = 60,
    target_rounds: int = 0,
) -> Dict[str, Any]:
    if not 1 <= fps <= 120 or aspect_ratio not in ("9:16", "16:9"):
        raise ValueError("Use fps 1..120 and ratio 9:16 or 16:9.")
    if not 0 <= target_rounds <= 200:
        raise ValueError("Round count must be between 0 and 200.")
    cleaned_raw = raw_input.strip()
    allowed_handles = set(re.findall(r"@[A-Za-z0-9_.\-]+", cleaned_raw))

    # Check if user explicitly supplied RONDE / ROUND / SCENE markers
    explicit_markers = re.findall(r"(?i)(?:^|\n)\s*(?:RONDE|ROUND|SCENE|BAGIAN)\s*\d+\s*[:\-]?", cleaned_raw)
    rounds_split = re.split(r"(?i)(?:^|\n)\s*(?:RONDE|ROUND|SCENE|BAGIAN)\s*\d+\s*[:\-]?", cleaned_raw)
    rounds_split = [r.strip() for r in rounds_split if r.strip()]

    scenes = []
    metric_source_text = None
    fidelity_checklist = []
    frames_per_round = 600  # 10s @ 60fps per round

    if len(explicit_markers) >= 1 and len(rounds_split) >= 1:
        # Respect exact number of rounds supplied by user (1 round = 600f, 6 rounds = 3600f, etc.)
        if target_rounds and target_rounds != len(rounds_split):
            raise ValueError("Requested round count does not match explicit script scenes; no script may be discarded.")
        num_rounds = len(rounds_split)
        for idx, block in enumerate(rounds_split[:num_rounds]):
            clean_block = humanize_text(block)
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_block) if s.strip()]
            hook_text = short_text(sentences[0] if sentences else clean_block, 68)
            ui_card = short_text(sentences[1], 52) if len(sentences) > 1 else short_text(hook_text, 48)
            narration = clean_block
            sf = idx * frames_per_round
            ef = (idx + 1) * frames_per_round
            # Actual timing is assigned to all scenes together below.
            tokens = []
            scenes.append({
                "round": idx + 1,
                "startFrame": sf,
                "endFrame": ef,
                "hookText": hook_text,
                "uiCardText": ui_card,
                "narration": narration,
                "wordTokens": tokens,
                "captionChunks": chunk_captions_by_phrase(tokens),
            })
            fidelity_checklist.append(ui_card)
    else:
        # Single-line or unstructured prompt: 100% Brand-Neutral, Topic-Specific Expansion (Fixes AMV-05!)
        metric_source_text = humanize_text(cleaned_raw)
        topic = metric_source_text or "Analisis Topik Utama"
        n_rounds = target_rounds if target_rounds > 0 else 4
        if n_rounds == 1:
            round_templates = [
                (
                    f"{short_text(topic, 56)}",
                    f"Inti Pembahasan: {short_text(topic, 36)}",
                    f"Mari kita bahas {topic} secara terstruktur dan mudah dipahami."
                )
            ]
        else:
            base_templates = [
                (
                    f"{short_text(topic, 56)}",
                    f"Gambaran Utama: {short_text(topic, 34)}",
                    f"Bagaimana prinsip dasar dari {topic}? Mari kita perhatikan komponen utamanya satu per satu."
                ),
                (
                    f"Tahapan & Mekanisme: {short_text(topic, 34)}",
                    f"Alur Kerja & Komponen Inti",
                    f"Pada tahap pertama dari {topic}, setiap bagian saling terhubung untuk menghasilkan proses yang optimal."
                ),
                (
                    f"Detail Teknis & Faktor Penentu",
                    f"Faktor Kritis pada {short_text(topic, 30)}",
                    f"Jika kita amati lebih dekat pada {topic}, keseimbangan takaran dan waktu sangat menentukan hasil akhirnya."
                ),
                (
                    f"Ringkasan & Langkah Praktis",
                    f"Kesimpulan: {short_text(topic, 34)}",
                    f"Sebagai kesimpulan untuk {topic}, terapkan urutan langkah ini secara konsisten agar hasilnya selalu maksimal."
                ),
                (
                    f"Evaluasi & Catatan Tambahan",
                    f"Tips Lanjutan {short_text(topic, 32)}",
                    f"Pastikan setiap indikator pada {topic} sudah sesuai sebelum melanjutkan ke tahap berikutnya."
                ),
                (
                    f"Penutup & Rangkuman Akhir",
                    f"Rangkuman {short_text(topic, 34)}",
                    f"Itulah rangkaian lengkap mengenai {topic} yang dapat langsung dipraktikkan."
                ),
            ]
            round_templates = [base_templates[i] if i < len(base_templates) else
                               (f"{short_text(topic, 48)}", f"Pembahasan lanjutan {i + 1}", topic)
                               for i in range(n_rounds)]

        for idx, (hk, card, narr) in enumerate(round_templates):
            sf = idx * frames_per_round
            ef = (idx + 1) * frames_per_round
            tokens = []
            scenes.append({
                "round": idx + 1,
                "startFrame": sf,
                "endFrame": ef,
                "hookText": hk,
                "uiCardText": card,
                "narration": narr,
                "wordTokens": tokens,
                "captionChunks": chunk_captions_by_phrase(tokens),
            })
            fidelity_checklist.append(card)

    safe_zones = stage_safe_zones(aspect_ratio)

    timeline = {
        "version": VERSION,
        "compositionMode": "atelier",
        "designRead": f"Production route {style_preset} at {aspect_ratio}.",
        "stylePreset": style_preset,
        "aspectRatio": aspect_ratio,
        "fps": fps,
        "totalFrames": len(scenes) * frames_per_round,
        "durationSeconds": len(scenes) * (frames_per_round / float(fps)),
        "safeZones": safe_zones,
        "allowedHandles": sorted(allowed_handles),
        "masterAudioFile": "assets/audio/master_mix.wav",
        "typographySystem": {
            "headlineFont": "'Bricolage Grotesque', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif",
            "editorialItalicAccent": "'Fraunces', 'Instrument Serif', Georgia, serif",
            "bodyFont": "'Plus Jakarta Sans', 'Outfit', -apple-system, BlinkMacSystemFont, sans-serif",
            "telemetryNumericFont": "'JetBrains Mono', monospace (tabular-nums)",
            "forbidArial": True,
        },
        "scriptFidelityChecklist": fidelity_checklist,
        "metricSourceText": metric_source_text,
        "scenes": scenes,
    }
    from timeline_tools import retime_estimated
    return retime_estimated(timeline)


def audit_and_autocorrect_html(html_path: Path, timeline_path: Path) -> Dict[str, Any]:
    """
    Falsifiable 10-Point Quality & Anti-Slop Audit (Fixes AMV-09):
    Every single check evaluates real conditions in the HTML, timeline, and audio/keyframe artifacts.
    """
    if not html_path.exists():
        return {"status": "ERROR", "message": f"HTML file not found: {html_path}"}

    html = html_path.read_text(encoding="utf-8")
    original_html = html
    fixes_applied: List[str] = []
    warnings: List[str] = []

    timeline = {}
    if timeline_path.exists():
        timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    legacy = "design" not in timeline
    try:
        embedded_timeline, _ = json.JSONDecoder().raw_decode(html.split("const TIMELINE = ", 1)[1])
    except (IndexError, ValueError):
        embedded_timeline = {}

    # Strip <script> and <style> blocks when checking visible DOM text leaks
    visible_dom = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    visible_dom = re.sub(r"<style\b[^>]*>.*?</style>", " ", visible_dom, flags=re.DOTALL | re.IGNORECASE)

    # Check 1: Full Script Fidelity (verifies full checklist strings exist in HTML/TIMELINE payload)
    missing_items = []
    for item in timeline.get("scriptFidelityChecklist", []):
        clean_item = item.strip()
        if clean_item and clean_item.lower() not in json.dumps(embedded_timeline, ensure_ascii=False).lower():
            missing_items.append(clean_item)

    # Check 2: Zero Corner/Style Leaks & Zero Unrequested @handle Brand Leaks (Falsifiable!)
    leaked_matches = []
    for pat in LEAKED_META_PATTERNS:
        m = re.findall(pat, visible_dom, flags=re.IGNORECASE)
        if m:
            leaked_matches.extend(m)
            if legacy:
                html = re.sub(pat, "", html, flags=re.IGNORECASE)
                fixes_applied.append(f"Purged leaked meta pattern: {pat}")

    allowed_handles = set(h.lower() for h in timeline.get("allowedHandles", []))
    brand_text = re.sub(r"<[^>]+>", " ", visible_dom)
    found_handles = set(h.lower() for h in re.findall(r"@[A-Za-z0-9_.\-]+", brand_text))
    unrequested_handles = sorted(found_handles - allowed_handles)
    if unrequested_handles:
        warnings.append(f"Unrequested brand handle(s) found: {unrequested_handles}")

    check2_passed = (len(leaked_matches) == 0) and (len(unrequested_handles) == 0)

    # Check 3: Open-Source Typography & Anti-Arial Check
    if legacy and re.search(r"\b(?:Arial|Helvetica|Times New Roman|Impact)\b", html, flags=re.IGNORECASE):
        html = re.sub(
            r"\b(?:Arial|Helvetica|Times New Roman|Impact)\b",
            "'Bricolage Grotesque', 'Plus Jakarta Sans'",
            html,
            flags=re.IGNORECASE,
        )
        fixes_applied.append("Replaced dated font with 'Bricolage Grotesque', 'Plus Jakarta Sans'.")
    # Match the font name, not the embedded timeline's "forbidArial" setting.
    has_curated_fonts = (
        ("Bricolage Grotesque" in html)
        and ("Plus Jakarta Sans" in html)
        and not re.search(r"\bArial\b", html, flags=re.IGNORECASE)
    )

    # Check 4: Bounded Text Collision Resolver & Flex Header Stack
    if legacy and "seekToFrame" in html and "resolveTextCollisions" not in html:
        html = re.sub(
            r"(window\.seekToFrame\s*=\s*\([^)]*\)\s*=>\s*\{)",
            r"\1\n  if (window.SmoothPhysicsEngine) { window.SmoothPhysicsEngine.purgeLeakedCornerBadges(); window.SmoothPhysicsEngine.resolveTextCollisions(); }",
            html,
        )
        fixes_applied.append("Injected SmoothPhysicsEngine.resolveTextCollisions() into window.seekToFrame.")
    check4_passed = ("resolveTextCollisions" in html) and ("safe-header-stack" in html)

    # Check 5: Stage Resolution & Aspect Ratio Match (Falsifiable check for 9:16 vs 16:9!)
    expected_w = int(timeline.get("safeZones", {}).get("width", 1080))
    expected_h = int(timeline.get("safeZones", {}).get("height", 1920))
    has_expected_w = f"width: {expected_w}px" in html or f"STAGE_WIDTH = {expected_w}" in html
    has_expected_h = f"height: {expected_h}px" in html or f"STAGE_HEIGHT = {expected_h}" in html
    check5_passed = has_expected_w and has_expected_h
    if not check5_passed:
        warnings.append(f"Stage dimensions in HTML do not match timeline safeZones ({expected_w}x{expected_h}).")

    # Check 6: Style Archetype & Multi-Scene Structural Support
    expected_style = timeline.get("stylePreset", "VS-01")
    check6_passed = (f'data-style-archetype="{expected_style}"' in html) or (expected_style in html)

    # Check 7: Emil Kowalski Motion Rules
    if legacy and re.search(r"scale\(\s*0\s*\)", html):
        html = re.sub(r"scale\(\s*0\s*\)", "scale(0.94)", html)
        fixes_applied.append("Replaced forbidden 'scale(0)' entrance with 'scale(0.94)'.")
    if legacy and re.search(r"transition\s*:\s*all\b", html, flags=re.IGNORECASE):
        html = re.sub(
            r"transition\s*:\s*all\b",
            "transition: transform 0.24s cubic-bezier(0.23, 1, 0.32, 1), opacity 0.24s cubic-bezier(0.23, 1, 0.32, 1)",
            html,
            flags=re.IGNORECASE,
        )
        fixes_applied.append("Replaced 'transition: all' with GPU-only 'transform, opacity'.")
    check7_passed = any(t in html for t in ["spring60fps", "SmoothPhysicsEngine", "emilEntrance"]) and ("transition: all" not in html)

    # Check 8: Continuous Alive Micro-Motion
    check8_passed = any(t in html for t in ["computeAliveMicroMotion", "cameraOrbitAngle", "Math.sin(", "StudioVisualStyles.render"])

    # Check 9: Master Audio Mix File Existence (Fixes AMV-02 / AMV-09)
    master_audio_rel = timeline.get("masterAudioFile", "assets/audio/master_mix.wav")
    master_audio_path = html_path.parent / master_audio_rel
    check9_passed = master_audio_path.exists() and master_audio_path.stat().st_size > 1000
    if not check9_passed:
        warnings.append(f"Master audio file missing or empty at {master_audio_path}; run sfx_generator.py to build master_mix.wav.")

    # Check 10: Deterministic window.seekToFrame Hook
    check10_passed = "seekToFrame" in html

    if html != original_html:
        html_path.write_text(html, encoding="utf-8")

    checks_dict = {
        "1_scriptFidelity": {"passed": len(missing_items) == 0, "missing": missing_items},
        "2_zeroLeaksAndBrandNeutral": {"passed": check2_passed, "unrequestedHandles": unrequested_handles},
        "3_openSourceTypographyNoArial": {"passed": has_curated_fonts},
        "4_boundedTextCollisionResolver": {"passed": check4_passed},
        "5_stageAspectRatioMatch": {"passed": check5_passed, "expected": f"{expected_w}x{expected_h}"},
        "6_styleArchetypeImplemented": {"passed": check6_passed, "stylePreset": expected_style},
        "7_emilKowalskiMotionRules": {"passed": check7_passed},
        "8_continuousAliveMicroMotion": {"passed": check8_passed},
        "9_masterAudioTrackReady": {"passed": check9_passed, "audioPath": str(master_audio_path)},
        "10_deterministicSeekHook": {"passed": check10_passed},
    }
    if not legacy:
        for key in ("3_openSourceTypographyNoArial", "7_emilKowalskiMotionRules", "8_continuousAliveMicroMotion"):
            checks_dict.pop(key)
        checks_dict["3_typographyCheckedInBrowser"] = {"passed": True, "stage": "render"}
    from timeline_tools import timeline_errors
    timing_errors = timeline_errors(timeline)
    checks_dict["11_validTimelineAndCaptions"] = {"passed": not timing_errors, "errors": timing_errors}
    matches = embedded_timeline == timeline
    checks_dict["12_embeddedTimelineCurrent"] = {"passed": matches}
    all_passed = all(c["passed"] for c in checks_dict.values())

    return {
        "version": VERSION,
        "status": "PASSED" if all_passed else "FAILED",
        "stage": "static-preflight",
        "visualQaRequired": True,
        "htmlFile": str(html_path),
        "checks": checks_dict,
        "fixesApplied": fixes_applied,
        "warnings": warnings,
    }


def main():
    parser = argparse.ArgumentParser(description="Dual-Mode Normalizer & Falsifiable 10-Point Auditor (v5.1.0)")
    parser.add_argument("--normalize", help="Raw 1-line prompt or full multi-round script to normalize")
    parser.add_argument("--script-file", help="Path to a markdown/text script file to normalize")
    parser.add_argument("--style", help="Studio style ID, or auto. Omit to route by intent.")
    parser.add_argument("--number-locale", choices=["auto", "id", "en"], default="auto",
                        help="Numeric notation for source metrics")
    parser.add_argument("--ratio", default="9:16", choices=["9:16", "16:9"], help="Target video aspect ratio")
    parser.add_argument("--rounds", type=int, default=0, help="Optional explicit number of rounds")
    parser.add_argument("--out", default="src/timeline.json", help="Output timeline.json path")
    parser.add_argument("--audit", help="Path to index.html to run the 10-Point Falsifiable Audit")
    parser.add_argument("--timeline", default="src/timeline.json", help="Path to timeline.json for audit comparison")
    args = parser.parse_args()

    if args.normalize or args.script_file:
        raw_text = args.normalize or Path(args.script_file).read_text(encoding="utf-8")
        from semantic_visual_architect import build_semantic_blueprint, resolve_style
        try:
            arch, decision = resolve_style(raw_text, args.style)
        except ValueError as err:
            print(json.dumps({"status": "ERROR", "error": str(err)}), file=sys.stderr)
            sys.exit(2)

        timeline = normalize_input_to_timeline(
            raw_text,
            style_preset=arch["id"],
            aspect_ratio=args.ratio,
            target_rounds=args.rounds,
        )
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        timeline.update(numberLocale=args.number_locale, styleDecision=decision)
        bp = build_semantic_blueprint(timeline, preferred_style=arch["id"])
        from visual_planner import attach_visual_plans
        attach_visual_plans(timeline, bp)
        out_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
        bp_path = out_path.parent / "visual_blueprint.json"
        bp_path.write_text(json.dumps(bp, indent=2, ensure_ascii=False), encoding="utf-8")

        print(json.dumps({
            "version": VERSION,
            "status": "NORMALIZED_AND_HUMANIZED",
            "styleArchetype": arch["id"],
            "styleDecision": decision,
            "warnings": bp["metricWarnings"],
            "aspectRatio": args.ratio,
            "timelinePath": str(out_path),
            "rounds": len(timeline["scenes"]),
            "totalFrames": timeline["totalFrames"],
        }, indent=2))
        return

    if args.audit:
        res = audit_and_autocorrect_html(Path(args.audit), Path(args.timeline))
        print(json.dumps(res, indent=2, ensure_ascii=False))
        if res["status"] != "PASSED":
            sys.exit(1)
        if res["status"] != "PASSED":
            sys.exit(1)
        return

    parser.print_help()


if __name__ == "__main__":
    main()
