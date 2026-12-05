# Normalize a script, build a project and audit the result

Use explicit RONDE blocks for supplied narration. The builder retains the script text and records word tokens and caption chunks on the project clock. For source footage, use imported captions or local ASR and retain timing provenance. A topic-only prompt produces a draft that needs factual and editorial review. [Talking-head workflow](talking-head-edits.md)

```bash
python scripts/fast_produce.py --script-file "$SCRIPT" --style auto --ratio 9:16 --offline --out-dir "$PROJECT"
python scripts/auto_corrector.py --audit "$PROJECT/index.html" --timeline "$PROJECT/src/timeline.json"
node scripts/verify_and_render.js --html "$PROJECT/index.html" --check-only
node scripts/verify_and_render.js --html "$PROJECT/index.html" --render --out "$PROJECT/final.mp4"
```

Use a new or empty project directory. The build stages the timeline, blueprint, HTML, local font assets and audio mix. Choose a reviewed narration manifest if supplying a voice track. The optional voiceover modes have their own runtime and network requirements. [CLI and production routes](cli-scripts-and-mcp-bundle.md)

## Style ideas for the onboarding menu

The production MCP menu lists the current preset routes. These ten design sketches offer starting points for the visual brief. [Preset coverage](style-presets.md)
- **[1] `Style VS-01` (`xray-telemetry-versus`)**: Isometric X-Ray Telemetry, Dual-Track Dyno & Rolling Currency Odometer.
- **[2] `Style ISO-02` (`dark-neon-cutaway`)**: 3D PBR Isometric Cutaway Room, Stylized 3D Character & 3 Neon Podiums.
- **[3] `Style RAD-03` (`orbital-scale-telemetry`)**: Vector Radar Sweep, Landmark Scale Silhouette & Engineering Telemetry.
- **[4] `Style PAN-04` (`panning-workbench-tracks`)**: Continuous Horizontal Panning 3-Station Comparison Workbench.
- **[5] `Style TH-05` (`smart-pose-talking-head`)**: Smart Head-Crown & 5 Hand-Gesture Talking-Head Suite (`TH-Roto`, `TH-PaperWhip`, `TH-EditorialSplit`, `TH-NotebookPiP`).
- **[6] `Style DOC-06` (`chiaroscuro-chrono-map`)**: 3D Relief Map, Glowing Trajectory & Archival Chrono-Documentary.
- **[7] `Style BENTO-07` (`apple-bento-kinetic`)**: 3D Tilted Apple Bento Grid, Spotlight Dimming & Live Odometer Cards.
- **[8] `Style NODE-08` (`contextual-flowchart-node`)**: Contextual Flowchart, Animated Spline Data Packets & System Nodes.
- **[9] `Style SIM-09` (`lowpoly-world-timelapse`)**: 3D Low-Poly Interactive World & 5-Stage Modular Time-Lapse Builder.
- **[10] `Style SHADER-10` (`webgl-shader-shotcraft`)**: Generative WebGL Shaders, Audio-Reactive Particles & 124 Shotcraft Recipes.
