"""Check the author's declaration against the artwork actually selected for staging."""
import hashlib
import json
from pathlib import Path

MODES = {"NATIVE_AGENT_AUTHORED", "NATIVE_PROCEDURAL", "ASSET_ASSISTED"}
ORIGINS = {"authored", "procedural", "imported", "generated", "unknown"}
QUARANTINE = Path(__file__).resolve().parents[1]/"config/asset-assisted-digests.json"


def check_declaration(source, staged, *, strict_native=False):
    manifest = source/"provenance.json"
    if manifest.is_symlink():
        raise ValueError("Expected a local provenance declaration")
    if not manifest.exists():
        if strict_native:
            raise ValueError("Strict native builds require a provenance declaration")
        return {"mode": "UNSPECIFIED", "status": "unverified"}, None
    spec = json.loads(manifest.read_text("utf-8"))
    if (not isinstance(spec, dict) or type(spec.get("version")) is not int or spec["version"] != 1
            or not isinstance(spec.get("mode"), str) or spec["mode"] not in MODES):
        raise ValueError("Invalid artwork provenance mode or version")
    if strict_native and spec["mode"] == "ASSET_ASSISTED":
        raise ValueError("ASSET_ASSISTED cannot pass strict native policy")
    inputs = {p.relative_to(staged).as_posix():p for p in staged.rglob("*") if p.is_file()}
    for name in ("world.json", "sound-plan.json"):
        if not strict_native and (source/name).is_file():
            inputs[name] = source/name
    entries = spec.get("files")
    if not isinstance(entries, dict) or set(inputs) != set(entries):
        raise ValueError("Artwork provenance inventory differs from staged input")
    known = json.loads(QUARANTINE.read_text())
    for name, path in inputs.items():
        row = entries[name]
        if not isinstance(row, dict) or not all(isinstance(row.get(k),str) and row[k].strip()
                for k in ("origin","sha256","creator","method","upstream","rights")):
            raise ValueError(f"Incomplete artwork origin for {name}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise ValueError(f"Artwork hash differs for {name}")
        if row["origin"] not in ORIGINS or (spec["mode"] != "ASSET_ASSISTED" and
                (row["origin"] not in {"authored","procedural"} or digest in known)):
            raise ValueError(f"Artwork origin conflicts with mode for {name}")
    result = {"mode": spec["mode"], "status": "declaration-checked"}
    if strict_native:
        result["policy"] = "strict-native"
        score = inputs.get("sound-plan.json")
        if score:
            for cue in json.loads(score.read_text("utf-8-sig"))["events"]:
                if "file" in cue and cue["file"] not in inputs:
                    raise ValueError("Strict native cues must reference an inventoried artwork asset")
    return result, spec
