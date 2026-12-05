# Production typography and local fonts

The offline builder copies font faces and their SIL Open Font License notices from `scripts/studio_fonts/` into the project's `assets/fonts/`. Atkinson Hyperlegible Next handles body text and IBM Plex Mono handles numerical detail. The headline depends on `--font-profile` in the CLI or `font_profile` in MCP. [Font provenance](../scripts/studio_fonts/README.md)

| Profile | Headline |
|---|---|
| `tech` | Space Grotesk |
| `editorial` | Instrument Serif |
| `broadcast` | Barlow Condensed |
| `campaign` | Archivo Black |

For TH-05 compositions, the builder stages additional local faces including Caveat from `scripts/portfolio_assets/fonts/`. The speaker display treatment uses a large Archivo Black accent and serif supporting type. Inspect the accent and surrounding words after page fitting, and keep their reading lane clear of the face, hands and foreground cues. [Display captions](display-captions.md) · [Talking-head composition](talking-head-edits.md)

For preset headers, retain `.safe-header-stack` so the headline and subtitle can reflow together. Preset headlines balance lines before bounded fitting. When the block still needs space, edit the copy, widen or move the container within the safe grid, or split the information into another beat. Use optical alignment and verify long words, italic or handwritten accents and captions at every delivery ratio. Browser QA measures text boxes and verifies the staged faces. Use `data-design-font` when a specific face is essential to an authored DOM label.

For authored Canvas, `StudioMotionGraphics.layoutType()` measures the ink and fits a single line between explicit size limits. Author meaningful line breaks for multiline typography. Pass a stable `designId` and style `role` to `paintType()` to include the held face in layout QA. Use established local families according to legibility, language coverage, tone and license. [Creative Design Constitution](creative-design-constitution.md)
