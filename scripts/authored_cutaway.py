"""Stage the visual portion of a trusted, offline AMV authored build."""

import json
from pathlib import Path
import shutil
import wave

from sound_design import RATE, frame_sample, sha
from timeline_tools import require_valid_timeline


def stage_authored_cutaway(source, root, index):
    if source.is_symlink() or not source.is_dir():
        raise ValueError("An authored cutaway requires a local AMV build directory.")
    timeline_path = source / "src/timeline.json"
    if not timeline_path.is_file() or timeline_path.is_symlink() or timeline_path.parent.is_symlink():
        raise ValueError("Build the authored cutaway with the AMV authored builder first.")
    timeline = json.loads(timeline_path.read_text("utf-8"))
    if (not isinstance(timeline, dict) or timeline.get("compositionMode") != "authored"
            or timeline.get("offline") is not True or timeline.get("sourceVideo")
            or not isinstance(timeline.get("authoredMotion"), dict)
            or timeline["authoredMotion"].get("version") != 1):
        raise ValueError("Authored cutaways require an offline authored timeline v1.")
    require_valid_timeline(timeline)
    frame = timeline["safeZones"]
    if (frame.get("width"), frame.get("height")) not in {(1080, 1920), (1920, 1080)}:
        raise ValueError("Unsupported authored cutaway raster.")
    for entry in ("index.html", "artwork/artwork.js", "src/authored_scene.js"):
        if not (source / entry).is_file():
            raise ValueError("Authored cutaway is missing a production entry point.")
    relative = Path("assets") / "projects" / f"project-{index:02d}"
    destination = root / relative
    for name in ("index.html", "src", "artwork", "assets", "vendor"):
        entry = source / name
        paths = [entry, *entry.rglob("*")] if entry.is_dir() and not entry.is_symlink() else [entry]
        for path in paths:
            sub = path.relative_to(source)
            if sub.parts[:2] in {("assets", "audio"), ("assets", "sfx")}:
                continue
            if path.is_symlink():
                raise ValueError("Authored cutaway build must contain local files without symlinks.")
            if path.is_file():
                target = destination / sub
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
    # Use the matching production frame adapter even for a previously built v1 scene.
    shutil.copy2(Path(__file__).with_name("authored_scene.js"), destination / "src/authored_scene.js")
    return dict(file=(relative / "index.html").as_posix(), fps=timeline["fps"],
                totalFrames=timeline["totalFrames"], width=frame["width"], height=frame["height"],
                three=timeline["authoredMotion"].get("three", False),
                provenance=timeline["authoredMotion"].get("provenance", {}).get("mode", "UNSPECIFIED"))


def stage_action_sound(source, root, index, project):
    """Copy only an inventoried, premaster action stem from the child."""
    path = source / "assets/audio/action_sfx.wav"
    timeline = json.loads((source / "src/timeline.json").read_text("utf-8"))
    declaration = timeline["authoredMotion"].get("actionSfx", {})
    if (not isinstance(declaration, dict) or declaration.get("file") != "assets/audio/action_sfx.wav" or not path.is_file()
            or path.resolve() != path or declaration.get("sha256") != sha(path)):
        raise ValueError("Authored sound_gain needs the child's verified action stem. Rebuild its motion plan.")
    with wave.open(str(path), "rb") as audio:
        expected = frame_sample(project["totalFrames"], project["fps"])
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()) != (RATE, 1, 2, expected):
            raise ValueError("Authored action stem does not match the child frame clock.")
    relative = Path("assets/shot-sfx") / f"action-{index:02d}.wav"
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, root / relative)
    return dict(file=relative.as_posix(), assetSha256=declaration["sha256"])
