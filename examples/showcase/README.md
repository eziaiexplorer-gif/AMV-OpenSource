# AMV demo gallery

These editable studies use original artwork, scripts, a fictional brand, and a synthetic talking-head plate. Install AMV, activate the virtual environment, and run the commands from the checkout. Each command writes into a fresh directory. For a second run, pass a new path under `work/` as the final argument.

| Study | Editable input | Reproduction |
| --- | --- | --- |
| Pulse Ring, authored motion graphics | [Canvas artwork](motion/artwork.js) and [script](motion.txt) | `bash examples/showcase/reproduce.sh motion` |
| Lumen Relay, original brand motion | [Prism identity brief and score](brand/relay-prism.json) | `bash examples/showcase/reproduce.sh brand` |
| Pulse in Space, native 3D animation | [Three.js artwork](../release/three/artwork.js) and [script](../release/script.txt) | `bash examples/showcase/reproduce.sh three` |
| Notice the Signal, talking-head edit | [Plate generator](plate.py) and [caption timing](captions.json) | `bash examples/showcase/reproduce.sh talking-head` |
| Signal into Shape, kinetic typography | [Kinetic artwork](type/artwork.js) and [script](type.txt) | `bash examples/showcase/reproduce.sh type` |
| Heat after Sunset, documentary explainer | [Illustrated flow diagram](documentary/artwork.js) and [script](documentary.txt) | `bash examples/showcase/reproduce.sh documentary` |

The artwork and demo sources use the repository MIT terms. Font files retain their separate notices.

The standard scene pipeline stages editable HTML, artwork, timeline, runtime code, and audio under the output's `project/` directory. Brand work stays editable in its JSON brief. Each preview uses the renderer's QA, records stream details in `probe.json`, and runs a full FFmpeg decode. The talking-head plate uses a drawn face and test tone, with captions supplied as timing data.

See [test evidence](../../docs/opensource/TEST_REPORT.md) for measurements from the first run and remaining creative review.
