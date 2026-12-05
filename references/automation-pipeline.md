# Build, visual QA, and export

1. Choose the production route in [SKILL.md](../SKILL.md). Establish a visual purpose, a time window and the source of each important action. The selected ratio determines safe zones.
2. Build into a new or empty directory with the [preset or talking-head CLI](cli-scripts-and-mcp-bundle.md) or the authored builder. The build places the timeline at `src/timeline.json`. Keep any word timing, edited clock and sound cue tied to their source.
3. Run visual QA using `node scripts/verify_and_render.js --html "$PROJECT/index.html" --check-only`. Compare sampled keyframes with the storyboard. For timing-sensitive work, use a short preview around the edit, including the first and last active frames. Inspect skin, hair, fingertips, important glyphs, layer order and the original voice where relevant.
4. Export using the project's native frame rate, then inspect the MP4 and audio mix. The verifier checks sampled visuals and encoded media. Editorial rhythm, artistic appeal and dialogue clarity also need review. [Installation and commands](../docs/INSTALLATION.md)

## Frame clock

The renderer awaits `window.seekToFrame(frame, fps)` on the built project. Authored artwork implements `StudioArtwork.mount` and `StudioArtwork.paint` on the staged runtime. Evaluate state from the passed frame and time so a reverse or repeated seek produces the same picture. Embedded B-roll has its own child clock; use the shot plan to set its placement and offset. [Local Three.js production](authored-three-production.md) · [Authored choreography and SFX](authored-motion-and-action-sound.md) · [Talking-head edit contract](talking-head-edits.md)
