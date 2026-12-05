# 10 Brand-Neutral Studio Style Archetypes, Color Tokens & Safe-Zone Matrix (`v5.0`)
*Covers `VS-01`, `ISO-02`, `RAD-03`, `PAN-04`, `TH-05`, `DOC-06`, `BENTO-07`, `NODE-08`, `SIM-09`, & `SHADER-10`*

The treatment sketches below describe visual direction. Actual routing and staged fonts come from the builder. [Production typography](typography-and-font-system.md)

> **Production layout guidance**:
> 1. **Zero Corner Meta-Pills or Technique Labels**: Never display schedule counters (`HARI 01 / 30`, `DAY 1/30`, `RONDE 1`, `FAKTA 01`) or technique names (`X-RAY CUTAWAY`, `TWIN-TRACK DYNO`, `STYLE VS-01`) on screen.
> 2. **Zero Text Overlap (`.safe-header-stack`)**: Always stack headlines and subtitles inside a single flex column (`display: flex; flex-direction: column; gap: 14px;`), never separate `position: absolute; top: ...px` elements.
> 3. **Expressive typography**: Use the chosen local font profile for offline builds and review legibility in the actual output ratio.

---

## 1. Style `VS-01`: Isometric X-Ray Telemetry & Dual-Track Comparison (`xray-telemetry-versus`)
- **Best For**: Head-to-head product/cost/efficiency comparisons, appliance teardowns, and financial break-even analysis.
- **Typography**: `Bricolage Grotesque` (800) / `SF Pro Display` (800) + `Fraunces Italic` accent words + `JetBrains Mono` (`tabular-nums`) for rolling currency/percentage odometers.
- **Palette**: Deep Obsidian-Emerald (`#071713` -> `#020806`), Optimal Cyan (`#00F5D4`), Contender Rose (`#F43F5E`), Highlight Gold (`#FACC15`).
- **4-Round Progression (`RHYTHM 3`)**:
  - *Round 1*: Clean `.safe-header-stack` headline + twin-podium 3D hero showcase + `1.18x` camera punch-in.
  - *Round 2*: Twin-track physical simulation + proportional bar chart + live rolling currency odometer.
  - *Round 3*: Visual X-ray cutaway (`applyXRayCutaway`: outer shell fades to `25%` opacity while an emissive laser plane exposes internal coils/residue, with **zero** `"X-RAY CUTAWAY"` text leak).
  - *Round 4*: Losing side dims to `0.35`, winning side gets rim spotlight + clean Verdict Scorecard (`✔ EFISIEN` vs `✘ BOROS`).

## 2. Style `ISO-02`: Dark-Neon 3D Isometric Cutaway Diorama (`dark-neon-cutaway`)
- **Best For**: Business psychology, spatial design mechanisms, retail strategies, and behavioral explainers.
- **Palette**: `#0A221C` -> `#030907`, Neon Cyan (`#00F5D4`), Electric Lime (`#A3E635`), Rose (`#F43F5E`).
- **Structure**: Smooth-shaded Three.js 3D Isometric Cutaway Room (`createCutawayRoomStage`), articulated 3D human character (`createStylizedCharacter3D`), 3 neon-ring podiums, and 3D-to-2D SVG callout lines.

## 3. Style `RAD-03`: Orbital Vector Radar & Scale-Reference Engineering (`orbital-scale-telemetry`)
- **Best For**: Space technology, mega-structures, bridges, deep-earth tunnels, and physics phenomena.
- **Palette**: `#041B15` -> `#020B08`, Electric Lime (`#A3E635`), Cyan (`#00F5D4`).
- **Structure**: Rotating radar sweep + dashed orbital vectors, ghosted landmark scale silhouette beside the mega-structure, and 3-column telemetry summary cards.

## 4. Style `PAN-04`: Continuous Horizontal Panning Workbench (`panning-workbench-tracks`)
- **Best For**: 3-station physical comparisons, lab inspections, and step-by-step hardware breakdowns.
- **Structure**: Wide continuous horizontal canvas (`width: 3240px` for 3 stations) where the camera pans smoothly (`translate3d`) using `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)` between stations with X-ray magnifying loupes and checklist finales.

## 5. Style `TH-05`: Smart Pose, Head-Crown & Hand-Gesture Talking-Head Suite (`smart-pose-talking-head`)
- **Best For**: Creator talking-head videos with dynamic B-roll cards, rotoscoped hooks, and gesture-driven graphics (`references/talking-head-engine.md`).
- **4 Context-Switched Sub-Modes**:
  - **`TH-Roto`**: Tracks speaker head crown (`crownY - 95px`) to float **Above-Head Text Hooks** or **3-Layer Behind-Head Extruded Typography** + fingertip-spawned badges (`POINT_UP`).
  - **`TH-PaperWhip`**: Floating 3D cream paper card (`#F5F0E6`) + animated `6px` crimson brush strikethrough + hand-swipe whip-blur exit (`SWIPE_REJECT`).
  - **`TH-EditorialSplit`**: 32/68 Swiss B&W split screen (`grayscale(100%) contrast(1.16)`) + palm-hovering numbered index card (`PALM_HOLD`).
  - **`TH-NotebookPiP`**: Lined binder notebook canvas + taped Polaroid PiP frame + self-drawing SVG flowchart.

## 6. Style `DOC-06`: Chiaroscuro 3D Relief Map & Archival Chrono-Documentary (`chiaroscuro-chrono-map`)
- **Best For**: History, geopolitics, economic timelines, and investigative documentaries.
- **Palette**: Obsidian Parchment (`#0E0B08` -> `#050403`), Antique Gold (`#D4AF37`), Crimson Seal (`#B91C1C`), Warm Cream (`#F5F0E6`).
- **Structure**: 3D relief terrain map with glowing trajectory path, parallax archival frames, and rolling year odometer in `Fraunces` serif.

## 7. Style `BENTO-07`: 3D Tilted Apple Bento Grid & Spotlight Telemetry (`apple-bento-kinetic`)
- **Best For**: Tech specs, SaaS launches, multi-metric breakdowns, and productivity frameworks.
- **Palette**: Deep Midnight (`#090D16` -> `#030509`), Sky Cyan (`#38BDF8`), Violet Accent (`#A855F7`), Gold (`#FACC15`).
- **Structure**: 3D perspective-tilted Bento mosaic (`perspective(1400px) rotateY(-12deg) rotateX(6deg)`) where the active card scales up (`1.04x`) with glowing border while non-active cards dim smoothly to `opacity: 0.28`.

## 8. Style `NODE-08`: Contextual Flowchart, Animated Spline Pipeline & System Nodes (`contextual-flowchart-node`)
- **Best For**: Explaining algorithms, AI workflows, financial money flows, and cause-and-effect chains.
- **Palette**: Deep Forest (`#061512` -> `#020806`), Emerald (`#10B981`), Cyan (`#06B6D4`), Amber (`#F59E0B`).
- **Structure**: Connected interactive node graph with self-drawing cubic-bezier SVG connector pipes (`strokeDashoffset`), glowing data packets traveling between nodes, and smooth camera tracking from Node 1 -> Node 2 -> Node 3.

## 9. Style `SIM-09`: 3D Low-Poly Interactive World & Modular Time-Lapse Builder (`lowpoly-world-timelapse`)
- **Best For**: Community-driven 3D world/town/island building series where viewer comments trigger new constructions (`references/lowpoly-world-sim-engine.md`).
- **Structure**: Customizable low-poly characters (`createTownMayor3D`, `createCitizenBuilder3D`), 3-phase Day/Sunset/Night sky cycle, `x24 TIME-LAPSE` 5-stage modular building assembly, live population odometer gate, and floating community comment cards.

## 10. Style `SHADER-10`: Generative WebGL Shaders, Audio-Reactive Particles & Shotcraft (`webgl-shader-shotcraft`)
- **Best For**: Abstract physics visualizations, neural network cores, FEA stress simulations, and kinetic launch reels (`references/opus55-styles-and-api.md`).

---

## Strict Dual-Ratio Safe-Zone Matrix

| Zone | 9:16 Vertical (`1080x1920` Reels/TikTok/Shorts) | 16:9 Horizontal (`1920x1080` YouTube) |
| :--- | :--- | :--- |
| **Safe Padding** | `top: 160px, bottom: 380px, left/right: 80px` | `top: 64px, bottom: 72px, left/right: 96px` |
| **Header Stack (`.safe-header-stack`)** | `y: 160px – 400px` (Flex column, zero overlap, zero corner pills) | Left column top (`width: 44%`, `x: 96px`) |
| **3D / Main Visual Stage** | Center canvas (`y: 400px – 1320px`) | Right column stage (`width: 52%`, `x: 920px`) |
| **Caption Dock** | Bottom safe dock (`y: 1360px – 1540px`) | Bottom-left column or centered lower-third |
