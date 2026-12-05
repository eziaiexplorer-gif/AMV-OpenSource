"""Generate original geometry for the GLB import tests."""

import json
import struct
from pathlib import Path

VERSION = "5.1.0"

def build_minimal_glb(out_path: Path, color_rgba=(0.0, 0.96, 0.83, 1.0), scale_xyz=(1.0, 1.0, 1.0)):
    sx, sy, sz = scale_xyz
    verts = [
        -0.5 * sx, 0.0,      -0.5 * sz,
         0.5 * sx, 0.0,      -0.5 * sz,
         0.5 * sx, 0.0,       0.5 * sz,
        -0.5 * sx, 0.0,       0.5 * sz,
        -0.38 * sx, 1.0 * sy, -0.38 * sz,
         0.38 * sx, 1.0 * sy, -0.38 * sz,
         0.38 * sx, 1.0 * sy,  0.38 * sz,
        -0.38 * sx, 1.0 * sy,  0.38 * sz,
    ]
    indices = [0,2,1, 0,3,2, 4,5,6, 4,6,7, 3,6,2, 3,7,6, 0,1,5, 0,5,4, 0,4,7, 0,7,3, 1,2,6, 1,6,5]
    v_bytes = struct.pack(f"<{len(verts)}f", *verts)
    i_bytes = struct.pack(f"<{len(indices)}H", *indices)
    while len(i_bytes) % 4 != 0:
        i_bytes += b"\x00"
    bin_chunk = v_bytes + i_bytes

    gltf_dict = {
        "asset": {"version": "2.0", "generator": f"AutoMotionVideoStudio-v{VERSION}"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": out_path.stem}],
        "materials": [{
            "name": "PBRNeonMaterial",
            "pbrMetallicRoughness": {"baseColorFactor": list(color_rgba), "metallicFactor": 0.25, "roughnessFactor": 0.35}
        }],
        "meshes": [{"name": out_path.stem, "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "buffers": [{"byteLength": len(bin_chunk)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(v_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(v_bytes), "byteLength": len(indices) * 2, "target": 34963}
        ],
        "accessors": [
            {"bufferView": 0, "byteOffset": 0, "componentType": 5126, "count": 8, "type": "VEC3", "min": [-0.5*sx, 0.0, -0.5*sz], "max": [0.5*sx, 1.0*sy, 0.5*sz]},
            {"bufferView": 1, "byteOffset": 0, "componentType": 5123, "count": len(indices), "type": "SCALAR"}
        ]
    }
    json_bytes = json.dumps(gltf_dict, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_chunk)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(
        struct.pack("<III", 0x46546C67, 2, total_len)
        + struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
        + struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk
    )
