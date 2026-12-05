# Auto Motion Video Editor 5.1

AMV is a local toolkit that turns a script, authored artwork, or footage you own into an editable video project. A coding agent can work directly with the source, revise a scene at a known frame, and inspect the export before delivery. The same commands also work without an agent.

[Bahasa Indonesia](README.id.md) · [Installation](docs/INSTALLATION.md) · [Demo gallery](examples/showcase/README.md) · [Agent and MCP setup](docs/MCP.md)

| Workflow | Entry point |
| --- | --- |
| Motion graphics, kinetic typography, and explainers | `scripts/fast_produce.py` for presets or `scripts/author_motion.py` for authored scenes |
| Original brand animation | `scripts/brand_motion.js` with a local identity brief |
| Native Three.js and character animation | `scripts/author_motion.py --three` for native 3D, and the authored rig or D7/D8 presets for characters |
| Talking-head editing | `scripts/fast_produce.py --input-video` with local captions, tracking, and camera direction |
| Documentary and editorial work | DOC-06 and authored scene plans |
| Sound design | Procedural effects and imported user-authorized narration or sound effects |

Python plans scenes, times captions, processes footage, and builds an editable project. Chromium runs Canvas, CSS, and Three.js against the project frame clock. FFmpeg encodes the video and audio. The MCP server exposes the same production and validation paths to agents. [Architecture](ARCHITECTURE.md)

## Make your first video

Install Python 3.12, Node.js 20+, FFmpeg, FFprobe, and Chromium. Run this example from the checkout in a Linux shell. For Windows commands and optional workers, see the [installation guide](docs/INSTALLATION.md).

```sh
bash scripts/setup.sh
. .venv/bin/activate
mkdir -p work
python scripts/fast_produce.py --script-file examples/showcase/type.txt --style D5 --ratio 9:16 --round-seconds 2 --offline --out-dir work/first
node scripts/verify_and_render.js --html work/first/index.html --render --out work/first.mp4
```

The example produces a four-second portrait MP4 at `work/first.mp4`. Edit the HTML, scene code, timeline, and staged assets in `work/first/`. Preserve the original script and any authored artwork beside the project, and use a fresh directory for each build.

## Work with an agent

Claude Code and Codex discover the repository skill. The root [SKILL.md](SKILL.md) holds the production instructions. OpenCode can use those same instructions and the shipped MCP configuration. The stdio MCP tools cover production routing, reference lookup, validation, and brand rendering. [Setup and example calls](docs/MCP.md)

## Quality and limits

STOP-SLOP and UNSLOP guide clear composition, readable type, intentional motion, and sound synchronized to the picture. Inspect frames in context and listen to the full mix. Technical QA checks the export and supplements this review. [Design constitution](references/creative-design-constitution.md)

Optional tracking, matting, and transcription workers require separate installations and model licenses. Word-level caption accuracy depends on timing evidence. Aspect-ratio changes can require a revised layout. Video rendering speed depends on the browser, encoder, and host.

Contributions are welcome in rendering reliability, original examples, accessible captions, and MCP compatibility. See the [contributor guide](CONTRIBUTING.md), [roadmap](ROADMAP.md), and [third-party notices](THIRD_PARTY_NOTICES.md).
