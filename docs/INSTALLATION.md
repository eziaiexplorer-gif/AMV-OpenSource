# Installation

Install 64-bit Python 3.12, Node.js 20 or newer with npm, FFmpeg and FFprobe in PATH, and a Chromium-compatible browser. The default setup uses the Python and npm lockfiles. Keep installation, projects, and tests in the same checkout.

## Linux

```sh
bash scripts/setup.sh
. .venv/bin/activate
python scripts/check_installation.py --render-samples
```

Set `AMV_BROWSER_EXECUTABLE` to an installed browser executable if automatic detection picks the wrong one. The readiness check exercises WebGL 2 and the stdio server. The sample check creates Canvas and native Three.js MP4s under `work/` and fully decodes them.

## Windows

From a user-owned checkout run `INSTALL-AMV.cmd`, then `TEST-AMV.cmd -RenderSamples` from PowerShell or run `./TEST-AMV.ps1 -RenderSamples`. Invoke the CLI through `.venv\Scripts\python.exe`. When using agents, activate `.venv` in their parent shell so the stdio command resolves the correct interpreter.

## Local assets and optional workers

Use `--offline` with an authored scene or a preset to keep the project self-contained. Supply WAV or MP3 narration through `--audio-manifest` with authorized paths. Talking-head edits preserve source audio. See the [CLI and MCP guide](../references/cli-scripts-and-mcp-bundle.md) for commands and [talking-head edits](../references/talking-head-edits.md) for worker and timing options. Review each optional model's terms before downloading or distributing it. See [agent setup](MCP.md) for clients.
