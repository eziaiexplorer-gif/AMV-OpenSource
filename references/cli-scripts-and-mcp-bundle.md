# AMV CLI and MCP production entry points

Run commands from the repository root using the tested local environment. For current arguments, run each command with `--help`. [Installation](../docs/INSTALLATION.md)

| Job | Entry point |
|---|---|
| Build motion from a script or edit local footage | `python scripts/fast_produce.py`, selecting `--out-dir` plus `--script-file`, `--prompt` or `--input-video`. Optional controls include `--scene-plan`, `--shot-plan`, `--sound-plan`, `--font-profile` and `--offline`. |
| Build original editable Canvas, SVG or Three.js | `python scripts/author_motion.py` with `--artwork`, `--script-file` and `--out-dir`. Use `--strict-native` for declared provenance and `--three` when the authored project needs local WebGL2. |
| Review speaker captions and source audio | The footage CLI accepts imported `--captions` or local `--transcribe auto`. Select `--talking-head-style TH-03` for clean editorial or `TH-05` for a high-energy explainer. Optional `--caption-alignment consensus` runs two installed models. `--talking-head-cues` overrides individual choices or `--shot-plan` supplies the complete editorial timing, layout and depth. |
| Audit edited-clock word timing | `python scripts/caption_alignment.py --baseline ... --candidate ... --heldout-whisper ...`. Supply matching edit maps and retain the timestamp provenance. |
| Static audit and browser QA | `python scripts/auto_corrector.py --audit ... --timeline ...` and `node scripts/verify_and_render.js --html ... --check-only`. |
| Short preview or export | `node scripts/verify_and_render.js --html ... --start-frame ... --frames ... --preview --out ...` for a study. Use `--render --out ...` for full-resolution export on the project clock. |
| Local MCP | `python scripts/mcp_server.py` serves JSON-RPC over STDIO. The build tool calls the shared Python runner. Use the renderer above for QA and export. |
| Set up a separate starter directory | `python scripts/init_studio_project.py --dir ...`. Use `scripts/setup.sh` for this checkout's pinned environment. |

Use a fresh path for each movie, its validation sidecar, and any SFX-off export. The renderer publishes validated results only to unclaimed paths. Reproduce a shot from the same saved build with `--start-frame` and `--frames`. For client work, stage permission records, build inputs, and deliverable sizes with the [client brief](client-production-brief.md).

Supply STOP-SLOP notes as `design` in `--scene-plan` for script or footage, the artwork directory's `motion-plan.json` for authored motion, or `--brief` for brand motion. Use `{"version":1,"design":{...}}` when supplying editorial notes alone to a script, footage or authored project. The `designQuality` field reports measured hard failures, warnings, applied exceptions and pending creative review. Inspect and revise a short exported interval before a master. [Fields, overrides and review workflow](creative-design-constitution.md)

[Talking-head and alignment examples](talking-head-edits.md) · [Authoring with action sound](authored-motion-and-action-sound.md) · [MCP arguments](mcp-integration.md)
