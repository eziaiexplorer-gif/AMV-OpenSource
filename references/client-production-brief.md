# From client brief to reproducible review

Start with the [Demo gallery](../examples/showcase/README.md). Copy its structure into the private project folder. The brief is an editorial and delivery record. Pass the selected settings to the existing CLI or MCP build tool.

| Brief field | How to review and apply it |
| --- | --- |
| `title`, `objective`, `audience`, `category` | Confirm the audience, intended effect and acceptance criteria. Choose the production route and write the storyboard before drafting art. |
| `references`, `brand`, `visualStyle` | Pin or document the source and intended technique for each reference. Use approved visual identity and on-screen copy. Put editable geometry, illustration and motion in the artwork folder. |
| `durationSeconds`, `deliverables` | Choose a distinct composition per ratio. Use the timeline's integer frame rate and dimensions as the export clock. Verify duration against the declared range or the measured narration. |
| `language`, `narration`, `captions` | Choose original speech, verified local voice, a caption-led document or no voice. Archive the word-timing provenance. Select phrase-level emphasis when word boundaries are estimated. |
| `audio`, `authorization` | Verify the license and permitted use of each image, sound, recording, voice and reference. Resolve action cues against the output clock. Select a commercial-authorized engine explicitly for client narration. |
| `outputDirectory`, `production` | Use private, fresh output paths for source builds, studies and masters. Retain the brief, editable inputs, approved assets with checksums, mixer manifest, build logs and QA beside the versioned delivery. |

1. Review copy and references, choose the route and record any missing permission or prerequisite. Keep that item pending until it is resolved. Choose authorized recorded narration or a caption-led delivery.
2. Build a storyboard and keyframes. Use the [shared production entry points](cli-scripts-and-mcp-bundle.md) for a preset, original authored artwork or a footage edit. Inspect `styleDecision` and `unmetPrerequisites` where emitted, plus the mix and timeline manifests. Approve any fallback explicitly before treating it as a delivery.
3. Render the most difficult beat at reduced resolution. Check action, touch and readable typography at size. Run a short caption/matte check for a talking-head, or a grip/pose check for a character. Open the encoded study to verify seek and audio sync.
4. Work from the saved build offline once assets are staged. Use a unique `--out` for each proof and master. `--start-frame` and `--frames` let you retry a scene deterministically. The renderer requires free output paths for the main export, its validation report, and any SFX comparison. Never run concurrent renders into the same build's `qa_keyframes` folder.
5. Keep a partial project's source, version and logs on interruption. For browser renders stop the terminal job and check the log. A forcibly terminated process may leave PID-tagged `.partial-*` files. After confirming that process is gone, inspect or discard its own partial files, then retry a new frame range or versioned path with the same build. The validated encoder output is published only after decode. Render continuation starts at the frame range level. Studio talking-head jobs have their own cancel control.
6. Record ffprobe dimensions, frame count, duration, audio, full decode and SHA-256. Log a human visual and listening review separately. Confirm owner approval and distribution rights before publication. Enter the authorized deliverables in the private catalogue with their exact source version, comparison group and accessibility status.

## Reproduce an authored example

Run `bash examples/showcase/reproduce.sh three` to build an editable native scene and render a checked export. For your own brief, substitute authorized artwork and the approved script. The `step1_fast_produce_scene` MCP tool accepts the same script, artwork directory, aspect ratio, timing, and native rendering options.
