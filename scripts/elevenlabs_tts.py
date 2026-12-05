#!/usr/bin/env python3
"""
ElevenLabs API Voiceover & 60fps Word-Timestamp Generator (`elevenlabs_tts.py`)
Supports:
- ElevenLabs `/v1/text-to-speech/{voice_id}/with-timestamps` (`eleven_multilingual_v2` / `eleven_flash_v2_5`)
- Exact character-to-word 60fps `startFrame` / `endFrame` + `-2 frame` animation lead injection into `src/timeline.json`
- Automatic fallback to free `edge-tts` (`id-ID-ArdiNeural` / `id-ID-GadisNeural`) when `ELEVENLABS_API_KEY` is absent
"""

import argparse
import base64
import json
import os
import sys
import subprocess
import urllib.request
from pathlib import Path
from typing import Any, Dict, List


VOICE_ALIASES = {
    "adam": "pNInz6obpgDQGcFmaJgB",
    "antoni": "ErXwobaYiN019PkySvjV",
    "bella": "EXAVITQu4vr4xnSDxMaL",
    "rachel": "21m00Tcm4TlvDq8ikWAM",
    "josh": "TxGEqnHWrfWFTfGW9XjX",
    "brian": "nPczCjzI2devNBz1zQrb",
}


def load_dotenv_if_present():
    for candidate in [Path(".env"), Path("../.env")]:
        if candidate.exists():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def chars_to_word_tokens(
    chars: List[str],
    starts: List[float],
    ends: List[float],
    round_offset_sec: float = 0.0,
    fps: int = 60,
) -> List[Dict[str, Any]]:
    words: List[Dict[str, Any]] = []
    cur_chars: List[str] = []
    w_start = None
    w_end = None

    for ch, st, en in zip(chars, starts, ends):
        if ch.isspace():
            if cur_chars and w_start is not None and w_end is not None:
                sf = int(round((round_offset_sec + w_start) * fps))
                ef = int(round((round_offset_sec + w_end) * fps))
                words.append({
                    "id": f"w_{sf}_{len(words)}",
                    "word": "".join(cur_chars),
                    "startFrame": sf,
                    "endFrame": max(sf + 1, ef),
                    "animTriggerFrame": max(0, sf - 2),
                })
                cur_chars = []
                w_start = None
                w_end = None
        else:
            if w_start is None:
                w_start = st
            w_end = en
            cur_chars.append(ch)

    if cur_chars and w_start is not None and w_end is not None:
        sf = int(round((round_offset_sec + w_start) * fps))
        ef = int(round((round_offset_sec + w_end) * fps))
        words.append({
            "id": f"w_{sf}_{len(words)}",
            "word": "".join(cur_chars),
            "startFrame": sf,
            "endFrame": max(sf + 1, ef),
            "animTriggerFrame": max(0, sf - 2),
        })
    return words


def synthesize_elevenlabs_with_timestamps(
    text: str,
    out_mp3: Path,
    api_key: str,
    voice_id: str = "pNInz6obpgDQGcFmaJgB",
    model_id: str = "eleven_multilingual_v2",
    stability: float = 0.52,
    similarity_boost: float = 0.78,
    style: float = 0.22,
) -> Dict[str, Any]:
    resolved_voice = VOICE_ALIASES.get(voice_id.lower(), voice_id)
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{resolved_voice}/with-timestamps?output_format=mp3_44100_128"
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity_boost,
            "style": style,
            "use_speaker_boost": True,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    audio_b64 = data.get("audio_base64", "")
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(base64.b64decode(audio_b64))
    return data.get("alignment") or data.get("normalized_alignment") or {}


def fallback_edge_tts(text: str, out_mp3: Path, edge_voice: str = "id-ID-ArdiNeural") -> bool:
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["edge-tts", "--voice", edge_voice, "--rate=+6%", "--text", text, "--write-media", str(out_mp3)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def alignment_words(alignment):
    chars = alignment.get("characters", [])
    starts = alignment.get("character_start_times_seconds", [])
    ends = alignment.get("character_end_times_seconds", [])
    if not chars or len(chars) != len(starts) or len(chars) != len(ends):
        raise ValueError("Voice provider returned no valid word alignment.")
    result, current, start, end = [], [], None, None
    for char, char_start, char_end in zip(chars, starts, ends):
        if char.isspace():
            if current:
                result.append({"word": "".join(current), "start": float(start), "end": float(end)})
                current, start, end = [], None, None
        else:
            if start is None:
                start = char_start
            current.append(char)
            end = char_end
    if current:
        result.append({"word": "".join(current), "start": float(start), "end": float(end)})
    if not result:
        raise ValueError("Voice provider returned empty alignment.")
    return result


async def synthesize_edge_with_timestamps(text, out_mp3, voice="id-ID-ArdiNeural"):
    import inspect
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("Install edge-tts to use --voiceover edge.") from exc
    kwargs = {"voice": voice, "rate": "+6%"}
    if "boundary" in inspect.signature(edge_tts.Communicate).parameters:
        kwargs["boundary"] = "WordBoundary"
    communicate = edge_tts.Communicate(text, **kwargs)
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    words = []
    with out_mp3.open("wb") as output:
        async for event in communicate.stream():
            if event["type"] == "audio":
                output.write(event["data"])
            elif event["type"] == "WordBoundary":
                start = event["offset"] / 10_000_000
                words.append({"word": event["text"], "start": start,
                              "end": start + event["duration"] / 10_000_000})
    if not words:
        raise RuntimeError("Edge-TTS returned no word timestamps.")
    return words


def generate_narration(timeline, project_dir, engine="auto", voice=None,
                       model="eleven_multilingual_v2", out_dir=None):
    import asyncio
    from media_tools import probe_media, require_audio_signal
    load_dotenv_if_present()
    if engine not in ("auto", "edge", "elevenlabs"):
        raise ValueError("Voiceover engine must be auto, edge, or elevenlabs.")
    project_dir = Path(project_dir).resolve()
    destination_dir = (project_dir / "assets/audio/narration") if out_dir is None else Path(out_dir)
    if not destination_dir.is_absolute():
        destination_dir = project_dir / destination_dir
    destination_dir = destination_dir.resolve()
    if destination_dir != project_dir and project_dir not in destination_dir.parents:
        raise ValueError("Narration output must remain inside the production project.")
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    engines = (["elevenlabs", "edge"] if api_key else ["edge"]) if engine == "auto" else [engine]
    clips = []
    for index, scene in enumerate(timeline["scenes"], 1):
        text = scene.get("narration", "").strip()
        if not text:
            raise ValueError(f"Scene {index} has no narration text.")
        destination = destination_dir / f"round_{index:03d}.mp3"
        failures = []
        for selected in engines:
            try:
                if selected == "elevenlabs":
                    if not api_key:
                        raise RuntimeError("ELEVENLABS_API_KEY is required for ElevenLabs narration.")
                    alignment = synthesize_elevenlabs_with_timestamps(text, destination, api_key, voice_id=voice or "adam", model_id=model)
                    words = alignment_words(alignment)
                else:
                    edge_voice = voice if voice and voice.endswith("Neural") else "id-ID-ArdiNeural"
                    words = asyncio.run(asyncio.wait_for(synthesize_edge_with_timestamps(text, destination, edge_voice), timeout=120))
                meta = probe_media(destination)
                if not meta["audio"]:
                    raise ValueError("Voice provider produced a file without audio.")
                require_audio_signal(destination)
                clips.append({"audioFile": destination.relative_to(project_dir).as_posix(),
                              "duration": meta["duration"], "words": words, "timing": selected,
                              "engine": selected, "fallbackUsed": bool(failures)})
                break
            except Exception as exc:
                destination.unlink(missing_ok=True)
                failures.append(f"{selected}: {exc}")
        else:
            raise RuntimeError(f"Narration failed for scene {index}: " + "; ".join(failures))
    return clips


def main():
    load_dotenv_if_present()
    parser = argparse.ArgumentParser(description="Generate complete narration with measured clip durations and word timestamps")
    parser.add_argument("--timeline", default="src/timeline.json")
    parser.add_argument("--engine", choices=["auto", "edge", "elevenlabs"], default="auto")
    parser.add_argument("--voice", default=None)
    parser.add_argument("--model", default="eleven_multilingual_v2")
    parser.add_argument("--out-dir", default=None, help="Narration folder relative to the production project")
    parser.add_argument("--list-voices", action="store_true")
    args = parser.parse_args()
    if args.list_voices:
        print(json.dumps({"curatedVoices": VOICE_ALIASES}, indent=2))
        return
    from timeline_tools import apply_scene_audio, require_valid_timeline
    from semantic_visual_architect import build_semantic_blueprint
    from fast_produce import generate_atelier_html
    from sfx_generator import generate_sfx_pack
    from auto_corrector import audit_and_autocorrect_html
    import shutil
    path = Path(args.timeline).resolve()
    root = path.parent.parent
    timeline = json.loads(path.read_text(encoding="utf-8"))
    if timeline.get("sourceVideo"):
        raise ValueError("This timeline uses original video audio; create a motion-only timeline for generated narration.")
    clips = generate_narration(timeline, root, args.engine, args.voice, args.model, args.out_dir)
    apply_scene_audio(timeline, clips)
    require_valid_timeline(timeline)
    path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    blueprint = build_semantic_blueprint(timeline, preferred_style=timeline["stylePreset"])
    from visual_planner import attach_visual_plans
    attach_visual_plans(timeline, blueprint)
    (root / "src/visual_blueprint.json").write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
    generate_sfx_pack(root / "assets/sfx", timeline, root / timeline["masterAudioFile"])
    if timeline["stylePreset"] == "SHADER-10":
        from audio_analysis import frame_envelope
        timeline["audioEnvelope"] = frame_envelope(root / timeline["masterAudioFile"], timeline["fps"], timeline["totalFrames"])
    path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    for filename in ("smooth_physics_engine.js", "scene_runtime.js", "visual_styles.js", "tracking_runtime.js"):
        shutil.copy2(Path(__file__).resolve().parent / filename, root / "src" / filename)
    (root / "index.html").write_text(generate_atelier_html(timeline, blueprint, offline=timeline.get("offline", False)), encoding="utf-8")
    audit = audit_and_autocorrect_html(root / "index.html", path)
    if audit["status"] != "PASSED":
        raise RuntimeError("Narration rebuilt, but the updated project failed static preflight.")
    print(json.dumps({"status": "VOICEOVER_COMPLETE", "scenes": len(clips), "durationSeconds": timeline["durationSeconds"]}))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}), file=sys.stderr)
        sys.exit(1)
