"""Resolve the optional authored world against the final scene order."""
import json
import math
from pathlib import Path


def local_file(folder, name):
    path = folder / name
    if path.is_symlink() or not path.is_file() or path.resolve().parent != folder:
        raise ValueError(f"Expected a regular artwork file: {name}")
    return path


def pair(values, low, high):
    return (isinstance(values, list) and len(values) == 2 and
            all(type(v) in (int, float) and math.isfinite(v) and low <= v <= high for v in values))


def load_story_world(artwork, scenes):
    folder = Path(artwork).resolve()
    source = folder / "world.json"
    if not source.exists() and not source.is_symlink():
        return None
    world = json.loads(local_file(folder, "world.json").read_text("utf-8-sig"))
    json.dumps(world, allow_nan=False)  # The browser consumes the same JSON.
    if (not isinstance(world, dict) or set(world) != {"version", "characters", "locations", "shots"}
            or type(world["version"]) is not int or world["version"] != 1):
        raise ValueError("Expected story world version 1 with characters, locations and shots.")
    for name in ("characters", "locations"):
        registry = world[name]
        if not isinstance(registry, dict) or not all(
                key.strip() and isinstance(value, dict) for key, value in registry.items()):
            raise ValueError(f"Invalid {name} registry.")
    if not isinstance(world["shots"], list) or len(world["shots"]) != len(scenes):
        raise ValueError("Provide exactly one world shot per retimed scene.")
    for number, shot in enumerate(world["shots"], 1):
        if not isinstance(shot, dict) or set(shot) != {"location", "actors", "camera", "focus"}:
            raise ValueError(f"Shot {number} needs location, actors, camera and focus.")
        if not isinstance(shot["location"], str) or shot["location"] not in world["locations"]:
            raise ValueError(f"Shot {number} references an unknown location.")
        actors = shot["actors"]
        if (not isinstance(actors, list) or any(not isinstance(a, str) or a not in world["characters"] for a in actors)
                or len(actors) != len(set(actors))):
            raise ValueError(f"Shot {number} references an unknown or duplicate actor.")
        if not pair(shot["camera"], 1, 4) or not pair(shot["focus"], 0, 1):
            raise ValueError(f"Shot {number} requires two zoom values (1–4) and a normalized focal point.")
    return world
