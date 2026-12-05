# Context-Aware Visual Intelligence, ZERO Corner Text Leak Rule & OpenMontage Atelier System (`v5.0`)
*Integrated Standards from `OpenMontageInc/OpenMontage`, `blader/humanizer`, `miqdadbadjuber/anti-slop`, & `yihui-dev/awesome-opus5-5-videos`*

Use this reference whenever translating a user prompt, reference video, or multi-round script into visual scenes and voiceover narration.

---

## 0. CRITICAL HARD RULE: ZERO CORNER TEXT LEAKS, ZERO REFERENCE BRAND LEAKS & ZERO OVERLAP!

> **WHY THIS RULE EXISTS**:
> Coding agents must NEVER leak internal script metadata (`HARI 01 / 30`, `RONDE 1`, `FAKTA 01`), visual technique names (`X-RAY CUTAWAY`, `TWIN-TRACK DYNO`, `ISOMETRIC VIEW`, `STYLE VS-01`), or past reference channel names onto the video screen!

### A. Strictly Forbidden On-Screen Text (NEVER Render These in HTML/Canvas/SVG!)
1. **Production Schedule & Batch Counters**:
   - **FORBIDDEN**: `HARI 01 / 30`, `HARI 1`, `DAY 01/30`, `EPISODE 01`, `KONTEN #1`, `RONDE 1`, `ROUND 1`, `SCENE 1`, `FAKTA 01`, `BAGIAN 1`, `HOOK`, `RECAP`, `INTRO`, `OUTRO`.
2. **Visual Style, Camera & Effect Names ("Show, Don't Label!")**:
   - **FORBIDDEN**: `X-RAY CUTAWAY`, `X-RAY MODE`, `TWIN-TRACK DYNO`, `ISOMETRIC TELEMETRY`, `BREAK-EVEN VERDICT`, `STYLE VS-01`, `STYLE REF-04`, `PRESET A1`, `MODE TH-1`, `MACRO ZOOM`, `SPLIT SCREEN`, `BENTO GRID`, `CAMERA PAN`.
   - **What to do instead**: When a blueprint or script specifies `X-Ray Cutaway`, **execute the transparent 3D/SVG cutaway animation visually on the object** (`SmoothPhysicsEngine.applyXRayCutaway()`)—NEVER write the words `"X-RAY CUTAWAY"` on screen!
3. **Corner Eyebrow Capsule Badges (`anti-slop R-09`)**:
   - **FORBIDDEN**: Do NOT put a small rounded pill with a glowing dot (`[ ● CATEGORY ]` or `[ ● HARI 01 / 30 ]`) in the top-left corner above the headline. Start directly with the `.safe-header-stack` flex column containing the **Topic Headline** in expressive typography (`SF Pro Display` / `Bricolage Grotesque` + `Fraunces Italic`).

### B. Audience-Only Text Whitelist (The ONLY 3 Text Types Allowed on Screen)
1. **Natural Topic Headline & Subtitle (`.safe-header-stack`)**: Written for the human viewer (e.g., `"Motor Listrik vs Matic Bensin"`, `"Adu Total Biaya 5 Tahun"`), stacked in a single flex container so lines NEVER overlap.
2. **In-Scene Object & Data Callouts**: Concrete physical/financial facts tied to the prop (e.g., `"Rp 18.000 / bln"`, `"Pemanas 350W Nyala 24 Jam"`, `"Sisa 12% Menempel di Botol"`).
3. **Synchronized Spoken Captions**: 4–5 word subtitle chunks matching the voiceover audio.

---

## 1. OpenMontage "Atelier Mode" vs. "Templated Slop" (`OpenMontageInc/OpenMontage`)

- **Templated Mode (Forbidden for Hero Reels)**: Assembling generic stock `text_card`, `stat_card`, or plain boxes with static Ken Burns pans.
- **Atelier Mode (`composition_mode: "atelier"` — Mandatory Default)**:
  - **Reuse Engine Mechanics, Never Frozen Visual Templates**: Build bespoke compound 3D/2.5D props (`8–12 sub-parts` minimum), custom shader cutaways, and choreography tailored specifically to the nouns, numbers, and verbs in the script.
  - **Motion-Required Hard Rule**: Never downgrade a motion-graphics video into a static slide show or still-image Ken Burns pan.

---

## 2. Blader's `humanizer` v4.0 Rules for Natural Scripts, Captions & Voiceover (`blader/humanizer`)

Apply these mandatory `blader/humanizer` rules to every generated or normalized script and UI card:
1. **Ban §1 "Not X, but Y" / `"Bukan sekadar X, tapi Y"` Contrasts**: State the concrete fact or Rupiah difference directly.
2. **Ban §2 Dramatic One-Line Closers & Fragments**: Cut empty closers (`"Biarkan itu meresap."`, `"Let that sink in."`).
3. **Ban §4 Staged Run-Ups (While Honoring Creator Catchphrases)**: Strip chatbot throat-clearing (`"Mari kita selami lebih dalam"`), while preserving the user's explicit catchphrases (such as `"Mari kita bongkar!"` when requested).
4. **Ban §8 Em-Dashes (`—`) & Double Hyphens (`--`) (`anti-slop R-02`)**: Replace `—` with commas, colons, or periods.
5. **Ban §12 & §16 Inflated AI Buzzwords (`anti-slop R-16`)**: Never use `krusial`, `lanskap`, `revolusioner`, `menjadi bukti nyata`, `delve`, `tapestry`, `pivotal`, or `seamless`.

---

## 3. Semantic Trigger-to-Choreography Matrix

| Script Semantic Trigger (Indonesian / English) | Mandatory Visual & Camera Action (Execute Visually, NEVER Print the Action Name!) |
| :--- | :--- |
| **Unmasking / Dissecting** (`"bongkar"`, `"kita bedah"`, `"isi dalamnya"`, `"di balik"`) | **Visual Action**: Outer shell fades to `opacity: 0.25`, emissive laser plane sweeps Y-axis to expose internal core, camera dollies in `1.22x` using `--ease-in-out`. *(Do NOT print `"X-RAY CUTAWAY"`!)* |
| **Head-to-Head Comparison** (`"vs"`, `"dibanding"`, `"mana lebih hemat"`, `"pilih A atau B"`) | **Visual Action**: Left (`#00F5D4`) vs Right (`#F43F5E`) pedestals with synchronized proportional bar growth (`staggerFrames: 4`). |
| **Myth / Negation / Loss** (`"bukan"`, `"jangan"`, `"tanpa"`, `"salah"`, `"boncos"`, `"rugi"`) | **Visual Action**: `6px` animated `#EF4444` brush line strikes across myth text with dampened horizontal shake (`±6px`) and `[✘]` badge. |
| **Extreme Metric / Surge** (`"naik"`, `"tembus"`, `"Rp"`, `"%"`, `"meter"`, `"juta"`) | **Visual Action**: Digits roll (`formatRollingMetric`) with `--ease-expo-out` while telemetry bar spikes with subtle overshoot (`backOut`). |
| **Process / System Flow** (`"pertama"`, `"mengalir"`, `"sistem"`, `"alur"`) | **Visual Action**: Connected SVG/3D nodes (`Style NODE-08`) with glowing data packet pulses traveling along spline paths. |
| **Verdict / Conclusion** (`"kesimpulannya"`, `"pemenangnya"`, `"save video ini"`, `"follow"`) | **Visual Action**: Losing side dims to `0.35`, winning side gets rim spotlight + `✔ UNGGUL` badge + clean CTA dock. |
