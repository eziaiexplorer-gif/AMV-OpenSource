# Third-party notices

The [MIT license](LICENSE) covers eligible original AMV code. Dependencies and fonts retain their own license terms.

## Redistributed fonts

AMV includes six unmodified Google Fonts files with the SIL Open Font License 1.1. The exact upstream paths and paired notices are listed in the [studio-font inventory](scripts/studio_fonts/README.md). The distribution also contains three Latin WOFF2 builds from the Fontsource 5.3.0 packages for Bricolage Grotesque, Caveat, and Space Mono. Their notices accompany the files in [the local font directory](scripts/portfolio_assets/fonts/).

## Installed dependencies and generated projects

| Component | License and distribution |
| --- | --- |
| Three.js 0.170.0 | MIT. Installed by npm. When staged into an editable project, its upstream license file is staged with the code. |
| Matter.js 0.20.0 | MIT. Installed by npm. Its upstream license accompanies staged builds. |
| Playwright and Playwright Core | Apache-2.0. Installed by npm. The Chromium executable is separately installed. |
| NumPy | BSD-3-Clause. Wheels also carry bundled component notices in their distribution metadata. |
| OpenCV Python | Apache-2.0 package metadata. See wheel notices for packaged third-party components. |
| FFmpeg and FFprobe | License depends on the build and enabled codecs. The user supplies these executables separately. |

The optional tracking environment separately pins MediaPipe and OpenCV Contrib, whose PyPI metadata identifies Apache licensing, and NumPy, whose metadata identifies BSD licensing. Optional model weights, cloud services, and external audio have separate terms. Review licenses before using or redistributing them.

## Design and engineering influences

The upstream AMV attribution record credits these sources as design and engineering influences:

- Motion engineering principles. [Emil Kowalski's skills](https://github.com/emilkowalski/skills)
- Anti-slop design rules. [Miqdad Badjuber's Anti-Slop](https://github.com/miqdadbadjuber/anti-slop)
- Atelier composition architecture. [OpenMontage](https://github.com/calesthio/OpenMontage)
- Natural prose techniques. [Blader's Humanizer](https://github.com/blader/humanizer)
- Generative 3D and shader references. [Yihui-dev's collection](https://github.com/Yihui-dev/awesome-opus5-5-videos) · [Vincent Wei's Video Shotcraft](https://github.com/Vincentwei1021/video-shotcraft)

Reference media from these projects is outside the distribution.
