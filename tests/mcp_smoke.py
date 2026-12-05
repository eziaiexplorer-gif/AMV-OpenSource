"""Exercise the real AMV MCP server over stdio."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def request(identifier, method, params):
    return {"jsonrpc": "2.0", "id": identifier, "method": method, "params": params}


def main():
    with tempfile.TemporaryDirectory(prefix="amv-mcp-") as tmp:
        output = Path(tmp) / "project"
        messages = [
            request(1, "initialize", {
                "protocolVersion": "2024-11-05", "capabilities": {},
                "clientInfo": {"name": "amv-smoke", "version": "1"},
            }),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            request(2, "tools/list", {}),
            request(3, "tools/call", {
                "name": "step3_get_visual_factory_blueprint",
                "arguments": {"blueprint_name": "creative-design-constitution"},
            }),
            request(4, "tools/call", {
                "name": "step1_fast_produce_scene",
                "arguments": {"prompt_or_script": "RONDE 1: Light follows the signal.",
                              "style_preset": "D5", "aspect_ratio": "9:16",
                              "round_seconds": 1, "offline": True, "out_dir": str(output)},
            }),
        ]
        result = subprocess.run(
            [sys.executable, "scripts/mcp_server.py"], cwd=ROOT,
            input="".join(json.dumps(message) + "\n" for message in messages),
            capture_output=True, text=True, check=True, timeout=90,
        )
        responses = {row["id"]: row["result"] for row in map(json.loads, result.stdout.splitlines())}
        assert set(responses) == {1, 2, 3, 4}
        assert responses[1]["protocolVersion"] == "2024-11-05"
        assert responses[1]["serverInfo"]["name"] == "auto-motion-video-editor-mcp"
        assert {tool["name"] for tool in responses[2]["tools"]} == {
            "step0_interactive_wizard_or_direct_route", "step1_fast_produce_scene", "render_brand_motion",
            "step3_get_visual_factory_blueprint", "step4_validate_and_autocorrect_scene",
        }
        for index in (3, 4):
            assert not responses[index].get("isError"), responses[index]
        reference = json.loads(responses[3]["content"][0]["text"])
        assert all(rule in reference["content"] for rule in ("STOP-SLOP", "UNSLOP"))
        timeline = json.loads((output / "src/timeline.json").read_text(encoding="utf-8"))
        assert timeline["fps"] == 60 and timeline["totalFrames"] == 60
        assert (output / "index.html").is_file()
    print("MCP initialized, discovered five tools, returned a reference, and built a 60-frame editable project.")


if __name__ == "__main__":
    main()
