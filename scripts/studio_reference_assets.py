"""Package only the local runtime files required by the selected reference style."""
import json
import shutil
import struct
from pathlib import Path

from semantic_visual_architect import REFERENCE_STYLES


SCRIPT_ROOT = Path(__file__).resolve().parent
STUDY_SCRIPTS = {
    "D2": ("portfolio_models/geometry.js",),
    "D7": ("portfolio_shorts/canvas.js",),
    "D8": ("portfolio_shorts/canvas.js",),
}
FONT_ASSETS = tuple(
    f"portfolio_assets/fonts/{family}{suffix}"
    for family in ("BricolageGrotesque", "SpaceMono")
    for suffix in (".woff2", "-LICENSE.txt")
)
THREE_CORE = ["build/three.module.js", "LICENSE"]


def reference_packages(style, has_model=False):
    if style == "D2":
        files = [*THREE_CORE, "examples/jsm/geometries/RoundedBoxGeometry.js",
                 "examples/jsm/environments/RoomEnvironment.js"]
        if has_model:
            files += ["examples/jsm/loaders/GLTFLoader.js", "examples/jsm/utils/BufferGeometryUtils.js"]
        return {"three": files}
    if style == "D6":
        return {"matter-js": ["build/matter.min.js", "LICENSE"]}
    return {}


def missing_reference_packages(style, has_model=False):
    return [package for package, files in reference_packages(style, has_model).items()
            if any(not (SCRIPT_ROOT.parent / "node_modules" / package / file).is_file() for file in files)]


def copy_reference_assets(root, style, has_model=False, legacy_fonts=True):
    if style not in REFERENCE_STYLES:
        return
    scripts = ["studio_reference_styles.js", *STUDY_SCRIPTS.get(style, ())]
    packages = reference_packages(style, has_model)
    if style == "D2":
        scripts.extend(["studio_assembly.js", "studio_product_models.js"])
    elif style == "D3":
        scripts.append("studio_shader.js")
    elif style in ("D7", "D8"):
        scripts.append("studio_characters.js")
    elif style in ("D4", "D6"):
        scripts.append("studio_particles.js")
    assets = [(SCRIPT_ROOT / file, root / "src" / Path(file).name) for file in scripts]
    if legacy_fonts:
        assets.extend((SCRIPT_ROOT / file, root / "assets" / "fonts" / Path(file).name) for file in FONT_ASSETS)
    for source, destination in assets:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    for package, files in packages.items():
        copy_local_package(root, package, files, f"Style {style}")


def copy_local_package(root, package, files, route):
    for file in files:
        source = SCRIPT_ROOT.parent / "node_modules" / package / file
        if not source.is_file():
            raise ValueError(f"{route} requires {package}. Run npm ci in the studio project.")
        destination = root / "vendor" / package / file
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def validate_glb(path):
    if path.suffix.lower() != ".glb" or not path.is_file():
        raise ValueError("Supply an existing self-contained .glb file.")
    with path.open("rb") as model:
        header = model.read(20)
        if len(header) != 20:
            raise ValueError("Incomplete GLB header.")
        magic, version, size, json_size, chunk_type = struct.unpack("<4sIII4s", header)
        if (magic, version, chunk_type) != (b"glTF", 2, b"JSON") or size != path.stat().st_size or json_size > size - 20:
            raise ValueError("Model must be a valid glTF 2.0 binary (.glb).")
        data = json.loads(model.read(json_size).decode("utf-8"))
    for section in ("buffers", "images"):
        if any("uri" in entry and not entry["uri"].startswith("data:") for entry in data.get(section, [])):
            raise ValueError("GLB buffers and images must be embedded for offline rendering.")
