# Test report

Linux instance with Python 3.12, Node.js 24, FFmpeg 7.1, and Chromium 156.

- Python unittest discovery ran 214 tests. 212 passed and two optional tracking tests were skipped because the external fixtures and worker were unavailable.
- The JavaScript suite ran 80 tests with 80 passing. After revising the demo brief, all five brand tests and six Python reference tests passed again.
- The CLI smoke runner passed nine checks. A fresh copy of the allowlisted files passed locked installation, WebGL 2, the README tutorial, and full decode of Canvas and native Three.js samples.
- The live stdio MCP smoke test initialized, discovered five tools, returned the STOP-SLOP and UNSLOP design reference, and built a 60-frame editable project.
- Claude Code 2.1.337 discovered the project skill through its local agent session and connected to the shipped project server after explicit test approval. OpenCode 1.19.6 found the project skill and connected using its project configuration. Codex accepted the stdio registration and retains its project skill entry point.
- Repository-local Markdown links, dependency and font notices, and the GitHub Actions workflow passed their local checks. Action pins matched upstream releases. npm and PyPI advisory checks returned no findings for the retained base pins. No remote workflow run occurred.

## Demo export measurements

| Demo | Dimensions | FPS | Video frames | Audio stream | Full decode | SHA-256 |
| --- | --- | ---: | ---: | --- | --- | --- |
| motion | 1080 × 1920 | 60 | 180 | Present | Pass | `4f8c52203ba018f9350be912566e809fed5d4586c5891319335210f2fa361822` |
| brand | 960 × 540 | 30 | 360 | Present | Pass | `780a64ac30cf1452def6edc604c03930b3b6f5af52c5415353c6c414ce3e2cc6` |
| three | 1920 × 1080 | 60 | 60 | Present | Pass | `747cb8055205b283cd2cf0cd9e4e7ae71c59a3440b1eee436ba6e6c3304363ff` |
| talking-head | 1920 × 1080 | 60 | 120 | Present | Pass | `b1955b0ae60ef61a4a4f5bdff0421a177fc63e3a86b1224813c73f3f3b016863` |
| type | 1080 × 1920 | 60 | 240 | Present | Pass | `035acd2f98bc8fc0466e7cd85102b98a1dbd07fcd04eea85dbef4688766a1fb1` |
| documentary | 1920 × 1080 | 60 | 240 | Present | Pass | `c04369e5db777b65eda03d7e51e84613363aa37952371eb594d0564e47cc185a` |

The talking-head test used supplied captions. Its edited 60 FPS timeline placed the three tokens at frames 12–27, 28–42, and 43–71.
Repeat renders produced byte-identical MP4 files on this machine for motion, brand, three, talking-head, type, documentary.

## Visual review

| Demo | Sampled visual observations |
| --- | --- |
| Motion graphics | The numbered frame samples show a continuing accent trace, centered rings, and title separation. Secondary labels are small at thumbnail scale. |
| Brand motion | The revised wordmark fits on its settled frame with the original two-part symbol. Small secondary type remained flagged at two sample points. |
| Native 3D | The torus silhouette stays centered across sampled camera views. Highlights and occlusion change with its angle. |
| Talking-head | The synthetic subject stays inside the clip and clear of captions. The active token changes in the timed interval and the caption clears after it. |
| Kinetic typography | The two phrases occupy clean, stable positions after the reveal, with distinct color emphasis. |
| Documentary | The final authored diagram shows collection and release in separate beats and avoids an unlabeled data series. |

Three frames per demo were inspected for layout, contrast, legibility and framing. Owner playback and listening review, Windows installation, a signed-in Claude Code production turn, and a GitHub-hosted workflow run remain pending.
