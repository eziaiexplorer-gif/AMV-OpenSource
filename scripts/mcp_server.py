#!/usr/bin/env python3
"""Local JSON-RPC STDIO tools for production, reference lookup and review."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict
from speech_transcription import ASR_BACKENDS, ASR_PROFILES

VERSION = "5.1.0"
SKILL_ROOT = Path(__file__).resolve().parent.parent
REFERENCE_DIR = (SKILL_ROOT / "references").resolve()
REFERENCE_FILES = {
    path.stem: path for path in REFERENCE_DIR.glob("*.md")
    if path.is_file() and path.resolve().parent == REFERENCE_DIR
}
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from auto_corrector import audit_and_autocorrect_html
from sfx_generator import AUDIO_PROFILES
from studio_typography import PROFILES


WIZARD_MENU_MARKDOWN = """Siap! Mau buat atau edit video apa hari ini? Pilih **Style Visual Studio**, **Voiceover**, dan **Rasio**, atau langsung tempel naskah.

**1. Pilihan Visual Style Studio (`VS-01` s/d `SHADER-10`, `D1–D8`):**
- **[1] `Style VS-01`**: Perbandingan objek, angka naskah, dan ilustrasi lapisan komponen.
- **[2] `Style ISO-02`**: Ruangan isometrik neon dengan objek sesuai topik.
- **[3] `Style RAD-03`**: Radar bergerak dengan ilustrasi objek utama.
- **[4] `Style PAN-04` (`panning-workbench-tracks`)**: Continuous Horizontal Panning 3-Station Workbench.
- **[5] `Style TH-05`**: Edit footage pembicara, caption, serta overlay kepala/tangan bila terdeteksi; tanpa footage menampilkan ilustrasi pembicara.
- **[6] `Style DOC-06`**: Peta ilustrasi, catatan dokumenter, dan tahun dari naskah.
- **[7] `Style BENTO-07`**: Mosaik kartu fitur dengan sorotan bergantian.
- **[8] `Style NODE-08` (`contextual-flowchart-node`)**: Contextual Flowchart & Animated Spline Pipeline.
- **[9] `Style SIM-09`**: Dunia ilustrasi low-poly, perakitan objek, dan perubahan siang ke malam.
- **[10] `Style SHADER-10`**: Gelombang shader dan partikel yang merespons suara.
- **D1**: Peluncuran produk dengan jalur SVG dan panel fitur dari naskah.
- **D2**: Perakitan dan bongkar objek 3D, dengan dukungan model GLB lokal.
- **D3**: Prisma dan pancaran spektrum dari shader GLSL.
- **D4**: 1.500 partikel yang merespons energi dan onset audio.
- **D5**: Diagram bernarasi dengan sorotan langkah, kode, atau rumus dari naskah.
- **D6**: Sprite pixel dan tumbukan rigid-body Matter.js.
- **D7**: Stickman 2D dengan pose dari kata kerja di naskah.
- **D8**: Karakter ilustrasi 2D dengan waktu gerak yang sama.

**2. Pilihan Pengisi Suara (Voiceover) & Rasio:**
- **Audio**: mikrofon asli untuk footage, rekaman narasi lokal lewat `audio_manifest`, atau SFX. Provider narasi online tetap opsional.
- **Rasio**: `9:16` (`1080x1920`) atau `16:9` (`1920x1080`).

**3. Topik / Naskah / File Video (`.mp4`):**
Ketik **1 kalimat ide simpel**, tempel **naskah multi-ronde**, atau berikan **path video `.mp4`** (`--input-video`)!"""


PRODUCTION_PROPERTIES = {
    "prompt_or_script": {"type": "string"},
    "style_preset": {"type": "string", "description": "Studio style ID, including D1–D8, or auto"},
    "model_glb": {"type": "string", "description": "Self-contained local GLB file for D2"},
    "aspect_ratio": {"type": "string", "default": "9:16"},
    "out_dir": {"type": "string", "description": "New or empty directory for the project"},
    "number_locale": {"type": "string", "enum": ["auto", "id", "en"], "default": "auto"},
    "input_video": {"type": "string"},
    "voiceover": {"type": "string", "enum": ["none", "auto", "edge", "elevenlabs"], "default": "none"},
    "voice": {"type": "string"},
    "audio_manifest": {"type": "string", "description": "Local recorded narration files and optional word timing."},
    "captions": {"type": "string"},
    "transcribe": {"type": "string", "enum": ["auto", "off"], "default": "off"},
    "asr_backend": {"type": "string", "enum": list(ASR_BACKENDS), "default": "faster-whisper"},
    "asr_profile": {"type": "string", "enum": list(ASR_PROFILES), "default": "original"},
    "asr_window": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
    "caption_highlight": {"type": "string", "enum": ["auto", "phrase"], "default": "auto"},
    "caption_reveal": {"type": "string", "enum": ["phrase", "word"], "default": "phrase"},
    "caption_alignment": {"type": "string", "enum": ["standard", "consensus"], "default": "standard",
                          "description": "Local two-model word estimates with page-level phrase fallback"},
    "tone_map": {"type": "string", "enum": ["legacy", "soft"], "default": "legacy"},
    "color_grade": {"type": "string", "enum": ["none", "neutral"], "default": "none"},
    "director_draft": {"type": "boolean", "default": False, "description": "Draft speaker shots with tracked caption placement, evidence-led camera moves and a private beat report"},
    "transcription_python": {"type": "string"},
    "reference_match": {"type": "string", "description": "Private reference score linked to named treatments in a version 2 shot_plan"},
    "reviewed_tracking": {"type": "string", "description": "Private edited-clock pose file for an identical edited cut"},
    "shot_plan": {"type": "string", "description": "Version 1 or 2 talking-head JSON timed to the edited footage"},
    "talking_head_style": {"type": "string", "enum": ["TH-01", "TH-02", "TH-03", "TH-04", "TH-05", "auto"],
                           "description": "Reusable talking-head treatment for local recorded footage"},
    "talking_head_cues": {"type": "string", "description": "Local version 2 contextual cues and overrides in edited seconds"},
    "cut_style": {"type": "string", "enum": ["standard", "natural"], "default": "standard"},
    "scene_plan": {"type": "string", "description": "Local JSON design notes or a DOC-06/BENTO-07 layout plan with optional design notes"},
    "sound_library": {"type": "string", "description": "Approved, local sound asset manifest"},
    "sound_events": {"type": "string", "description": "Local version 1 professional sound event sheet on the output frame clock"},
    "sound_plan": {"type": "string", "description": "Local version 1 contextual or silent sound plan for motion projects"},
    "artwork": {"type": "string", "description": "Local authored artwork directory with artwork.js and optional motion-plan.json. Requires an explicit RONDE script."},
    "strict_native": {"type": "boolean", "description": "Require an artwork provenance declaration for authored builds."},
    "three": {"type": "boolean", "description": "Stage the local Three.js core for an authored build."},
    "tracking": {"type": "string", "enum": ["auto", "mediapipe", "opencv", "none"], "default": "auto"},
    "tracking_python": {"type": "string"},
    "matte_window": {"type":"array","items":{"type":"number"},"minItems":2,"maxItems":2,
                     "description":"MODNet coverage in edited seconds [start,end), for v2 shot plans."},
    "matte_profile": {"type": "string", "enum": ["selfie","pose-consensus","pose-flow","modnet","modnet-stable"]},
    "rotoscope": {"type": "boolean", "default": False},
    "offline": {"type": "boolean", "default": False},
    "rounds": {"type": "integer", "minimum": 0, "maximum": 200, "default": 0},
    "round_seconds": {"type": "number", "minimum": 0.5, "maximum": 120},
    "font_profile": {"type": "string", "enum": ["auto", *PROFILES], "default": "auto"},
    "audio_profile": {"type": "string", "enum": list(AUDIO_PROFILES), "default": "auto"}
}


TOOLS = [
    {
        "name": "step0_interactive_wizard_or_direct_route",
        "description": "Returns the studio style menu if prompt is empty, or builds a production project.",
        "inputSchema": {
            "type": "object",
            "properties": PRODUCTION_PROPERTIES
        }
    },
    {
        "name": "step1_fast_produce_scene",
        "description": "Builds editable 60fps motion or talking-head production projects. Supply artwork for the local authored builder with visual tracks, action sound and optional Three.js.",
        "inputSchema": {
            "type": "object",
            "properties": PRODUCTION_PROPERTIES,
            "required": ["out_dir"]
        }
    },
    {
        "name": "render_brand_motion",
        "description": "Render a local brand brief with optional design notes to MP4 or PNG and return measured design QA.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "brief": {"type": "string", "description": "Path to the authored brand JSON"},
                "logo": {"type": "string", "description": "Local SVG matching the brief digest, when it declares a protected mark"},
                "out": {"type": "string", "description": "MP4 path, or PNG path when frame is supplied"},
                "width": {"type": "integer", "multipleOf": 32, "minimum": 32, "maximum": 3840},
                "fps": {"type": "integer", "minimum": 1, "maximum": 120},
                "frame": {"type": "integer", "minimum": 0, "description": "Zero-based index at the selected fps"}
            },
            "required": ["brief", "out"],
            "additionalProperties": False
        }
    },
    {
        "name": "step3_get_visual_factory_blueprint",
        "description": "Reads a bundled visual reference. Use INDEX to find the technique and matching preset.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "blueprint_name": {
                    "type": "string",
                    "enum": sorted(REFERENCE_FILES)
                }
            },
            "required": ["blueprint_name"]
        }
    },
    {
        "name": "step4_validate_and_autocorrect_scene",
        "description": "Run source preflight on staged HTML and timeline. Use the rendered-frame gate for measured design checks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "html_path": {"type": "string"},
                "timeline_path": {"type": "string"}
            },
            "required": ["html_path", "timeline_path"]
        }
    }
]


def run_fast_produce(prompt: str, style=None, ratio="9:16", out_dir_str=None, **options):
    from production_pipeline import produce_project
    return {"mode": "FAST_TRACK_1_COMMAND_COMPLETE",
            **produce_project(prompt, out_dir_str, style=style, ratio=ratio, **options)}


def handle_call_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name in ("step0_interactive_wizard_or_direct_route", "step1_fast_produce_scene"):
        unknown = args.keys() - PRODUCTION_PROPERTIES.keys()
        if unknown:
            raise ValueError(f"Unknown production option: {', '.join(sorted(unknown))}. Use audio_manifest for local recordings.")
        prompt = args.get("prompt_or_script") or ""
        if "artwork" in args:
            from author_motion import build_authored_project
            options = {"round_seconds", "audio_manifest", "font_profile", "audio_profile", "sound_plan", "sound_library", "sound_events", "strict_native", "three"}
            if args.keys() - options - {"prompt_or_script", "artwork", "out_dir", "aspect_ratio", "offline"}:
                raise ValueError("Authored artwork takes authored build options only. Build footage or presets separately.")
            return build_authored_project(prompt, args["artwork"], args.get("out_dir"), ratio=args.get("aspect_ratio", "9:16"),
                                          **{key: args[key] for key in options & args.keys()})
        if args.get("three") or args.get("strict_native"):
            raise ValueError("Three.js and strict native authoring options require an artwork directory.")
        if (name == "step0_interactive_wizard_or_direct_route" and not prompt.strip()
                and not args.get("input_video") and not args.get("model_glb")):
            return {"version": VERSION, "mode": "INTERACTIVE_WIZARD", "menu": WIZARD_MENU_MARKDOWN}
        base_fields = {"prompt_or_script", "style_preset", "aspect_ratio", "out_dir", "strict_native", "three"}
        options = {key: args[key] for key in PRODUCTION_PROPERTIES if key not in base_fields and key in args}
        return run_fast_produce(
            prompt, style=args.get("style_preset"), ratio=args.get("aspect_ratio", "9:16"),
            out_dir_str=args.get("out_dir"), **options
        )

    if name == "render_brand_motion":
        if args.keys() - {"brief", "out", "logo", "width", "fps", "frame"}:
            raise ValueError("Unknown brand motion option.")
        command = ["node", str(SCRIPT_DIR / "brand_motion.js")]
        paths = ("brief", "out", "logo") if "logo" in args else ("brief", "out")
        for key in paths:
            if not isinstance(args.get(key), str) or not args[key].strip():
                raise ValueError(f"Supply a local {key} path.")
            command.extend([f"--{key}", str(Path(args[key]).resolve())])
        for key in ("width", "fps", "frame"):
            if key in args:
                if type(args[key]) is not int:
                    raise ValueError(f"Brand motion {key} must be an integer.")
                command.extend([f"--{key}", str(args[key])])
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode:
            raise ValueError(result.stderr.strip()[-1800:] or "Brand renderer failed.")
        return json.loads(result.stdout)

    if name == "step3_get_visual_factory_blueprint":
        bname = args.get("blueprint_name", "smooth-animation-and-anti-slop")
        if bname not in REFERENCE_FILES:
            raise ValueError("Unknown reference name. Choose a bundled reference blueprint.")
        content = REFERENCE_FILES[bname].read_text(encoding="utf-8")
        return {"version": VERSION, "blueprint": bname, "content": content}

    if name == "step4_validate_and_autocorrect_scene":
        return audit_and_autocorrect_html(
            Path(args["html_path"]),
            Path(args["timeline_path"])
        )

    raise ValueError(f"Unknown tool: {name}")


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}), flush=True)
            continue
        if not isinstance(req, dict) or not isinstance(req.get("method"), str):
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}), flush=True)
            continue
        if "id" not in req:
            continue

        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "auto-motion-video-editor-mcp", "version": VERSION}
                }
            }
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            try:
                res_obj = handle_call_tool(params.get("name", ""), params.get("arguments") or {})
            except Exception as exc:
                res_obj = {"status": "ERROR", "error": str(exc)}
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": res_obj.get("status") in ("ERROR", "FAILED"),
                    "content": [{"type": "text", "text": json.dumps(res_obj, indent=2, ensure_ascii=False)}]
                }
            }
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {}}
        else:
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Method not found"}}

        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
