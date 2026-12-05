#!/usr/bin/env python3
"""
One-Command Auto-Motion Studio Project Scaffolder (`init_studio_project.py` v5.1.0)
Fixes AMV-11 & AMV-12:
- Auto-detects `"python"` on Windows (`os.name == "nt"`) vs `"python3"` on POSIX so `opencode.json` and `.mcp.json`
  start cleanly on Windows PowerShell and Linux/macOS.
- Generates `README.md`, `LICENSE`, `VERSION`, `requirements.txt`, `package.json`, and `.env.example`.
"""

import argparse
import json
import os
import shutil
from pathlib import Path

VERSION = "5.1.0"


def scaffold_project(target_dir: Path):
    skill_root = Path(__file__).resolve().parent.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "src").mkdir(exist_ok=True)
    (target_dir / "assets" / "audio").mkdir(parents=True, exist_ok=True)
    (target_dir / "assets" / "sfx").mkdir(parents=True, exist_ok=True)
    (target_dir / "assets" / "models").mkdir(parents=True, exist_ok=True)
    (target_dir / "qa_keyframes").mkdir(exist_ok=True)
    (target_dir / "out").mkdir(exist_ok=True)

    dst_scripts = target_dir / "scripts"
    dst_scripts.mkdir(exist_ok=True)
    for src_file in (skill_root / "scripts").glob("*"):
        if src_file.is_file() and not src_file.name.endswith(".pyc"):
            shutil.copy2(src_file, dst_scripts / src_file.name)

    for doc_name in ["LICENSE", "VERSION", "README.md", "requirements.txt", "requirements-tracking.txt", "requirements.lock.txt", "package.json", "package-lock.json"]:
        src_doc = skill_root / doc_name
        if src_doc.exists():
            shutil.copy2(src_doc, target_dir / doc_name)

    py_cmd = "python" if os.name == "nt" else "python3"

    (target_dir / ".env.example").write_text(
        "# Never commit your real .env file to version control!\n"
        "# Optional online adapter. Local projects use a recorded audio manifest.\n"
        "ELEVENLABS_API_KEY=\n"
        "ELEVENLABS_VOICE_ID=\n",
        encoding="utf-8",
    )

    opencode_cfg = {
        "$schema": "https://opencode.ai/config.json",
        "mcp": {
            "auto-motion-video-editor": {
                "type": "local",
                "command": [py_cmd, "scripts/mcp_server.py"],
                "enabled": True,
            }
        },
    }
    (target_dir / "opencode.json").write_text(json.dumps(opencode_cfg, indent=2), encoding="utf-8")

    mcp_cfg = {
        "mcpServers": {
            "auto-motion-video-editor": {
                "command": py_cmd,
                "args": ["scripts/mcp_server.py"],
            }
        }
    }
    (target_dir / ".mcp.json").write_text(json.dumps(mcp_cfg, indent=2), encoding="utf-8")

    print(json.dumps({
        "version": VERSION,
        "status": "STUDIO_PROJECT_SCAFFOLDED",
        "directory": str(target_dir),
        "pythonCommandConfigured": py_cmd,
    }, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Scaffold a standalone Auto-Motion Video Studio project (v5.1.0)")
    parser.add_argument("--dir", default="./auto-motion-studio", help="Target directory")
    args = parser.parse_args()
    scaffold_project(Path(args.dir).resolve())


if __name__ == "__main__":
    main()
