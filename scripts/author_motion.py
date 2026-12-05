"""Build an agent-authored motion project on the production timeline."""
import argparse
import json
from pathlib import Path
import re
import shutil
from string import Template
import sys

from artwork_provenance import check_declaration
from auto_corrector import VERSION, stage_safe_zones
from creative_design import design_record
from media_tools import require_media_tools
from motion_plan import load_motion_plan
from project_output import project_output
from sfx_generator import AUDIO_PROFILES, generate_sfx_pack, uses_professional_audio
from sound_design import mix_score
from story_world import load_story_world, local_file
from studio_reference_assets import THREE_CORE, copy_local_package
from studio_typography import PROFILES, copy_typography_assets, select_profile, typography_css
from timeline_tools import load_scene_audio_manifest, require_valid_timeline, retime_estimated

SCRIPTS = Path(__file__).resolve().parent
ROUND = re.compile(r"^[ \t]*RONDE[ \t]+(\d+)[ \t]*:[ \t]*", re.IGNORECASE | re.MULTILINE)
ASSET_TYPES = {".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".json", ".txt", ".js", ".css", ".woff", ".woff2"}


def copy_artwork(source, destination):
    source = Path(source).resolve(strict=True)
    if not source.is_dir() or not (source / "artwork.js").is_file():
        raise ValueError("Artwork directory must contain artwork.js.")
    files = [source / "artwork.js"]
    css = source / "artwork.css"
    for path in (css, source / "motion-plan.json"):
        if path.exists() or path.is_symlink():
            files.append(path)
    assets = source / "assets"
    if assets.exists() or assets.is_symlink():
        if not assets.is_dir() or assets.is_symlink() or not assets.resolve().is_relative_to(source):
            raise ValueError("Artwork assets must be a local directory.")
        for asset in assets.rglob("*"):
            if asset.is_symlink() or not asset.resolve().is_relative_to(source):
                raise ValueError(f"Artwork assets cannot be links outside the source: {asset.name}")
            if asset.is_file():
                if asset.suffix.lower() not in ASSET_TYPES and not (asset.suffix.lower() == ".wav" and (source / "world.json").is_file()):
                    raise ValueError(f"Unsupported artwork asset: {asset.name}")
                files.append(asset)
    for path in files:
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source):
            raise ValueError(f"Artwork must use regular local files: {path.name}")
        target = destination / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    return css.is_file()


def json_for_html(value):
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def build_authored_project(script, artwork, out_dir, *, ratio="9:16", round_seconds=None,
                           audio_manifest=None, font_profile="auto", audio_profile="auto", sound_plan=None,
                           strict_native=False, three=False, sound_library=None, sound_events=None):
    require_media_tools()
    if audio_profile not in AUDIO_PROFILES:
        raise ValueError("Unknown audio profile.")
    professional = uses_professional_audio(audio_profile)
    if (sound_library is not None or sound_events is not None) and not professional:
        raise ValueError("A professional event sheet or library requires a professional audio profile.")
    if ratio not in ("9:16", "16:9"):
        raise ValueError("Use ratio 9:16 or 16:9.")
    markers = list(ROUND.finditer(script))
    if not markers or script[:markers[0].start()].strip() or len(markers) > 200:
        raise ValueError("Write an authored script with 1–200 explicit RONDE 1: scene markers.")
    parts = [script[marker.end():markers[i+1].start() if i+1 < len(markers) else len(script)].strip()
             for i, marker in enumerate(markers)]
    if [int(marker[1]) for marker in markers] != list(range(1, len(parts)+1)) or not all(parts):
        raise ValueError("Number the authored scenes consecutively and give every scene a script.")
    if round_seconds is not None and (audio_manifest or not .5 <= round_seconds <= 120):
        raise ValueError("Use --round-seconds .5–120 only with procedural audio.")
    profile = select_profile("AUTHORED", font_profile)
    timeline = {
        "version": VERSION, "compositionMode": "authored", "stylePreset": "AUTHORED",
        "aspectRatio": ratio, "safeZones": stage_safe_zones(ratio), "fps": 60, "offline": True,
        "audioMode": "sfx", "masterAudioFile": "assets/audio/master_mix.wav",
        "audioProfile": audio_profile, "fontProfile": profile,
        "authoredMotion": {"version": 1, "source": "artwork/artwork.js", "captions": bool(audio_manifest)},
        "scenes": [{"round": i, "narration": part} for i, part in enumerate(parts, 1)],
    }
    with project_output(out_dir) as (root, destination):
        custom_css = copy_artwork(artwork, root / "artwork")
        source = Path(artwork).resolve()
        editable = root / "artwork"
        if strict_native:
            if sound_plan is not None and Path(sound_plan).absolute() != source / "sound-plan.json":
                raise ValueError("Strict native builds require an inventoried local sound-plan.json")
            for name in ("world.json", "sound-plan.json"):
                if (source / name).exists() or (source / name).is_symlink():
                    shutil.copy2(local_file(source, name), editable / name)
            if sound_plan is not None or ((editable / "sound-plan.json").exists() and not professional):
                sound_plan = local_file(editable.resolve(), "sound-plan.json")
        provenance, declaration = check_declaration(source, editable, strict_native=strict_native)
        world_root = editable if strict_native else source
        timeline["authoredMotion"]["provenance"] = provenance
        if audio_manifest:
            load_scene_audio_manifest(timeline, root, audio_manifest)
            for scene in timeline["scenes"]:
                if scene["captionTiming"] != "supplied" or [w["word"] for w in scene["wordTokens"]] != scene["narration"].split():
                    raise ValueError(f"Round {scene['round']} needs supplied word timestamps that match its script.")
        else:
            durations = [round_seconds] * len(parts) if round_seconds is not None else None
            retime_estimated(timeline, durations, include_captions=False)
        require_valid_timeline(timeline)
        world = load_story_world(world_root, timeline["scenes"])
        if world is not None:
            timeline["authoredMotion"]["world"] = world
            if sound_plan is None and not professional:
                sound_plan = local_file(world_root.resolve(), "sound-plan.json")
        copy_typography_assets(root, profile)
        font_css, faces = typography_css(profile)
        master = root / timeline["masterAudioFile"]
        motion_plan = editable / "motion-plan.json"
        score = None
        design = None
        if motion_plan.is_file():
            tracks, score, events, design = load_motion_plan(motion_plan, timeline)
            if tracks:
                timeline["authoredMotion"]["tracks"] = tracks
            if events:
                timeline["authoredMotion"]["events"] = events
        timeline["design"] = design_record(timeline, "authored-three" if three else "authored-canvas", design)
        if score is not None and not professional:
            if sound_plan is not None:
                raise ValueError("Choose motion action sound or an explicit sound plan.")
            mix_score(timeline, score, master, editable, action_stem=True)
        else:
            generate_sfx_pack(root / "assets" / "sfx", timeline, master, sound_plan,
                          sound_library=sound_library, sound_events=sound_events)
        if world is not None:
            if not strict_native:
                shutil.copy2(local_file(source, "world.json"), editable / "world.json")
            if not professional:
                score = json.loads((master.parent / "sound-plan.json").read_text("utf-8"))
                manifest = json.loads((master.parent / "mix_manifest.json").read_text("utf-8"))
                mixed = {cue["id"]: cue for cue in manifest["mixed"]}
                for event in score["events"]:
                    if "file" in event:
                        event["file"] = f"sound/{event['id']}.wav"
                        if event["id"] in mixed:
                            dest = editable / event["file"]
                            dest.parent.mkdir(exist_ok=True)
                            shutil.copy2(master.parent / mixed[event["id"]]["assetFile"], dest)
                (editable / "sound-plan.json").write_text(json.dumps(score, ensure_ascii=False, indent=2), "utf-8")
        src = root / "src"
        src.mkdir()
        if three:
            copy_local_package(root, "three", THREE_CORE, "Authored Three.js")
            for script_name in ("authored_three.mjs", "authored_svg_volume.mjs"):
                shutil.copy2(SCRIPTS / script_name, src / script_name)
            timeline["authoredMotion"]["three"] = True
        if declaration is not None:
            (src / "artwork-provenance.json").write_text(json.dumps(declaration, indent=2), "utf-8")
        (src / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
        for script_name in ("scene_runtime.js", "smooth_physics_engine.js", "authored_character_rig.js", "authored_art_rig.js", "authored_pose_layers.mjs", "authored_ink_figure.mjs", "authored_graphics.js", "authored_scene.js"):
            shutil.copy2(SCRIPTS / script_name, src / script_name)
        template = Template((SCRIPTS / "authored_scene.html").read_text("utf-8"))
        html = template.substitute(timeline=json_for_html(timeline), font_css=font_css, faces=json_for_html(faces),
                                   artwork_css='<link rel="stylesheet" href="artwork/artwork.css">' if custom_css else "",
                                   **{k: timeline["safeZones"][k] for k in ("width","height","left","right","bottom")})
        (root / "index.html").write_text(html, "utf-8")
    return {"status": "AUTHORED_BUILD_COMPLETE", "html": str(destination / "index.html"),
            "totalFrames": timeline["totalFrames"], "durationSeconds": timeline["durationSeconds"],
            "audioMode": timeline["audioMode"], "visualQaRequired": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Optional artwork/motion-plan.json synchronizes visual tracks, editorial cues and contextual SFX.")
    parser.add_argument("--strict-native", action="store_true", help="Require a complete native artwork declaration")
    parser.add_argument("--three", action="store_true", help="Stage the local Three.js core for authored WebGL2 scenes")
    parser.add_argument("--script-file", required=True)
    parser.add_argument("--artwork", required=True, help="Local authoring directory with artwork.js")
    parser.add_argument("--out-dir", required=True, help="New or empty project directory")
    parser.add_argument("--ratio", choices=["9:16", "16:9"], default="9:16")
    parser.add_argument("--round-seconds", type=float)
    parser.add_argument("--audio-manifest")
    parser.add_argument("--font-profile", choices=["auto", *PROFILES], default="auto")
    parser.add_argument("--audio-profile", choices=AUDIO_PROFILES, default="auto")
    parser.add_argument("--sound-library", help="Approved offline sound asset manifest")
    parser.add_argument("--sound-events", help="Version 1 professional frame-based event sheet")
    parser.add_argument("--sound-plan", help="Version 1 contextual or silent sound plan JSON")
    args = vars(parser.parse_args())
    script = Path(args.pop("script_file")).read_text("utf-8-sig")
    print(json.dumps(build_authored_project(script, **args), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps({"status": "ERROR", "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
