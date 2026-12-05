# Test report

Linux instance with Python 3.12, Node.js 24, FFmpeg 7.1, and Chromium 156.

- Python unittest discovery ran 214 tests. 212 passed and two optional tracking tests were skipped because the external fixtures and worker were unavailable.
- The JavaScript suite ran 80 tests with 80 passing. The final rerun covered the revised prism typography.
- The CLI smoke runner passed nine checks. A fresh copy of the allowlisted files passed locked installation, WebGL 2, the README tutorial, and full decode of Canvas and native Three.js samples.
- The live stdio MCP smoke test initialized, discovered five tools, returned the STOP-SLOP and UNSLOP design reference, and built a 60-frame editable project.
- Claude Code 2.1.337 discovered the project skill through its local agent session and connected to the shipped project server after explicit test approval. OpenCode 1.19.6 found the project skill and connected using its project configuration. Codex accepted the stdio registration and retains its project skill entry point.
- Repository-local Markdown links, dependency and font notices, and the GitHub Actions workflow passed their local checks. Action pins matched upstream releases. npm and PyPI advisory checks returned no findings for the retained base pins. No remote workflow run occurred.

## Demo export measurements

| Demo | Dimensions | FPS | Video frames | Peak audio | Full decode | SHA-256 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| motion | 1080 × 1920 | 60 | 180 | -2.9 dBFS | Pass | `56100d2581f3b438592429526bfe52ef9a69105d5e51607499544f801505181e` |
| brand | 960 × 540 | 30 | 360 | -2.7 dBFS | Pass | `64e103371ee68779f6fbd2c865badb653114edd03df555997b1468ab39901743` |
| three | 1920 × 1080 | 60 | 60 | -4.2 dBFS | Pass | `747cb8055205b283cd2cf0cd9e4e7ae71c59a3440b1eee436ba6e6c3304363ff` |
| talking-head | 1920 × 1080 | 60 | 120 | -10.0 dBFS | Pass | `b1955b0ae60ef61a4a4f5bdff0421a177fc63e3a86b1224813c73f3f3b016863` |
| type | 1080 × 1920 | 60 | 240 | -3.4 dBFS | Pass | `035acd2f98bc8fc0466e7cd85102b98a1dbd07fcd04eea85dbef4688766a1fb1` |
| documentary | 1920 × 1080 | 60 | 240 | -3.4 dBFS | Pass | `c04369e5db777b65eda03d7e51e84613363aa37952371eb594d0564e47cc185a` |

Every export contains H.264 video and an AAC audio stream. Repeat renders of all six were byte-identical on this machine.

The talking-head test used supplied captions. Its edited 60 FPS timeline placed the three tokens at frames 12–27, 28–42, and 43–71. Export QA passed with a small-type advisory for the caption dock.

## Visual review

| Demo | Sampled visual observations |
| --- | --- |
| Motion graphics | The accent trace advances to its locked position. The enlarged secondary labels stay inside the frame at the sampled points. |
| Brand motion | The settled wordmark fits beside the two-part symbol. Enlarging the chapter labels and tagline cleared all six sampled brand layout checks. |
| Native 3D | The torus silhouette stays centered across sampled camera views. Highlights and occlusion change with its angle. |
| Talking-head | The synthetic subject stays inside the clip and clear of captions. The active token changes in the timed interval and the caption clears after it. |
| Kinetic typography | The two phrases occupy clean, stable positions after the reveal, with distinct color emphasis. |
| Documentary | The final authored diagram shows collection and release in separate beats and avoids an unlabeled data series. |

Three frames per demo were inspected for layout, contrast, legibility and framing. Owner playback and listening review, Windows installation, a signed-in Claude Code production turn, and a GitHub-hosted workflow run remain pending.
