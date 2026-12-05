# Architecture

1. `fast_produce.py` routes CLI requests. `production_pipeline.py` builds preset projects and plans talking-head edits. `author_motion.py` stages original Canvas and Three.js source and its provenance. Scene and motion plans are reviewable JSON.
2. The production engine stages timeline, HTML, runtime modules, local fonts, recorded audio, and optional assets. The browser draws a requested frame against the project clock. Caption provenance distinguishes supplied timing, model estimates, and phrase fallback.
3. `verify_and_render.js` checks the staged project, seeks through the browser, and encodes with FFmpeg. `render_checks.js` checks the resulting streams. `brand_motion.js` uses a separate authored identity brief and emits MP4s or stills.
4. `mcp_server.py` adapts the production engine to local JSON-RPC over stdio. Agent skill files point to one [canonical workflow](SKILL.md).

Keep build artifacts under `work/`. See [the reference index](references/INDEX.md) for production contracts.
