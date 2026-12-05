# Talking-head tracking and compositing

TH-05 uses face boxes, a crown estimate and optional MediaPipe hand landmarks on edited footage. Shot plan v2 binds measured events to cues with an explicit editorial reason. Point and palm holds use a minimum duration of 65 milliseconds. Two open palms held apart for 140 milliseconds can produce a spread event. Sustained downward or horizontal motion for 90 milliseconds can produce a chop or swipe event. Editorial meaning still needs review against the words and image.

MediaPipe Selfie Segmentation can supply a lossless VP9 matte at the edited video's rate and length. The optional MODNet path can also stage only a bounded edited-clock passage with an explicit plate frame offset. The renderer seeks inside the same video sample for plate and mask, then applies the planned camera rectangle to the plate, cutout and tracked anchors. The selected composition controls layer order. Inspect the matte around hair, hands and objects close to the subject before approving depth treatments.

The numbered concepts below are reference examples. Script fields, pixel thresholds, font recipes and reactions in those examples describe design directions. Use the linked production contract for accepted fields, gesture rules and tested behaviour.

[Production workflow and tested options](talking-head-edits.md) · [Demo gallery](../examples/showcase/README.md)

## 1. Smart Head & Forehead Detection for Above-Head / Behind-Head Text Hooks

Never hardcode a static `top: 200px` coordinate for a text hook on a talking-head video—if the speaker stands taller or leans in, static text will collide with their forehead or eyes!

### A. Real-Time Head Bounding-Box Tracking (`headAnchor`)
`scripts/talking_head_auto_editor.py` extracts per-frame head coordinates (`head_center_x`, `head_top_y` [crown/hairline], `face_center_y`, `shoulder_y`) and injects a smoothed spring follower into `src/edit_decisions.json`:

1. **Placement Mode 1 — Above-Head Floating Hook (`above-head-hook`)**:
   - Used when the speaker introduces a hook question, key topic, or numbered point while their head is positioned at `y >= 340px` (leaving open headroom above the crown).
   - **Dynamic Coordinates**:
     ```javascript
     // Follow speaker's head X/Y with silky spring damping so it feels anchored to the person, not glued stiffly
     const targetX = clamp(headTrack.centerX, 180, 900);
     const targetY = Math.max(165, headTrack.crownY - 95); // 95px clearance above hair/forehead
     hookEl.style.transform = `translate3d(${smoothX}px, ${smoothY}px, 0) scale(${entrance.scale})`;
     ```
   - Includes a subtle curved SVG pointer or glowing bracket under the text that points softly toward the speaker's crown (`transform-origin: bottom center`).

2. **Placement Mode 2 — Behind-Head 3D Depth Rotoscope (`behind-head-roto` — `Mode TH-1`)**:
   - Used when headroom is tight (`head_top_y < 320px`) or for dramatic 1–2 word impact hooks (`"RAHASIANYA!"`, `"BONCOS 45%!"`, `"LANGSUNG!"`).
   - **3-Layer Depth Sandwich**:
     - `Layer 0 (z-index: 1)`: Original background video.
     - `Layer 1 (z-index: 2)`: Oversized expressive headline (`Bricolage Grotesque` 800 + `Fraunces Italic` accent) placed at `y = headTrack.crownY - 15px` so the top 65% of the letters are completely readable above the head while the bottom 35% tuck naturally behind the speaker's hair/ears.
     - `Layer 2 (z-index: 3)`: Segmented foreground person cutout (`rembg` `u2net_human_seg` or MediaPipe `SelfieSegmentation`).

---

## 2. Smart Hand-Gesture & Body Pose Recognition (`Gesture-to-Graphic Choreography`)

Instead of spawning cards at random times and random screen positions, `scripts/talking_head_auto_editor.py` detects **5 signature speaker hand gestures** and fuses them with the spoken transcript context:

| Detected Hand Gesture | Pose / Keypoint Signature | Automatic Motion Graphic Reaction |
| :--- | :--- | :--- |
| **1. Index Finger Point (`POINT_UP` / `POINT_SIDE`)** | Index fingertip (`landmark 8`) extended above wrist (`landmark 0`) with low velocity hold (`> 8 frames`). | **Fingertip-Anchored Callout / Hook Pop**: The text hook or stat badge spawns directly from `transform-origin: (fingertipX, fingertipY)` using `SmoothPhysicsEngine.emilEntrance()` (`fromScale: 0.92 -> 1.0`). |
| **2. Open Palm Lift (`PALM_HOLD_LEFT` / `PALM_HOLD_RIGHT`)** | Wrist raised to chest/shoulder level (`shoulder_y - 40px .. +120px`) with palm facing up/camera. | **Palm-Hovering 3D Prop / Context Card**: Spawns the relevant 3D compound prop or mini glass data card hovering `70px` above the speaker's open palm, bobbing gently (`computeAliveMicroMotion`) as the hand moves! |
| **3. Two-Hand Comparison Spread (`TWO_HAND_COMPARE`)** | Both left and right wrists raised simultaneously on opposite sides of the torso (`|leftX - rightX| > 360px`). | **Twin-Palm Split Comparison (`A vs B`)**: Places `Option A` badge (`#00F5D4`) above the left hand and `Option B` badge (`#F43F5E`) above the right hand, synchronized with spoken `"vs"` / `"dibanding"`. |
| **4. Downward Beat Chop (`EMPHASIS_CHOP`)** | Rapid downward wrist velocity (`dy/dt > 900px/s`) coinciding with a vocal energy peak. | **Camera Spring Punch-In (`1.14x`) + Keyword Accent Flash**: Camera zooms in smoothly (`cubic-bezier(0.23, 1, 0.32, 1)`) and the active spoken keyword switches to italic `Fraunces` `#FACC15` gold. |
| **5. Dismissive Hand Swipe (`SWIPE_REJECT`)** | Rapid horizontal wrist sweep across body (`|dx/dt| > 1100px/s`) during negation words (`"bukan"`, `"tanpa"`, `"jangan"`). | **Crimson Strikethrough + Whip-Blur Exit (`Mode TH-2`)**: Draws a `6px` `#EF4444` brush strikethrough across the floating paper card and whips the card off-screen in the exact direction of the hand swipe! |

---

## 3. The 4 Signature Talking-Head Visual Modes (Context-Switched Every `3.5s – 6.0s`)

### Mode TH-1: Above-Head / Behind-Head Hook + Fingertip Stickers (`smart-roto-hook`)
- **Typography**: `SF Pro Display` / `Bricolage Grotesque` 800 + `Fraunces Italic` accent word (never `Arial`).
- **Behavior**: Tracks `headTrack` to place the hook cleanly above the head (or rotoscoped behind the crown) while fingertip-pointed badges pop in at the speaker's hand coordinates.

### Mode TH-2: Gesture-Swiped 3D Paper Card + Crimson Strikethrough (`paper-kinetic-whip`)
- **Behavior**: Warm cream paper card (`#F5F0E6`, `Plus Jakarta Sans` 700 + `Caveat` handwritten note) floats beside the speaker's raised hand, strikes out myths with a `6px` `#DC2626` brush line, and whips off-screen when the speaker swipes their hand.

### Mode TH-3: Swiss-Grid 32/68 Editorial Split (`swiss-bw-guidebook`)
- **Behavior**: Triggered when explaining structured steps (`"langkah pertama"`, `"sistemnya"`). Top 32% dark showcase stage (`SF Pro Display` + live diagram) + bottom 68% high-contrast B&W speaker (`grayscale(100%) contrast(1.16)`) with numbered index cards.

### Mode TH-4: Binder Notebook Doodle B-Roll + Taped Polaroid PiP (`notebook-doodle-pip`)
- **Behavior**: Triggered during deep mechanism explanations or calculations. Speaker sits inside a tilted white Polaroid frame (`aku :)` in `Caveat` handwritten font) taped to lined binder paper while self-drawing SVG diagrams and yellow highlighter sweeps animate across the page.

Pada footage portrait, worker lokal menggabungkan coverage model selfie general dan landscape melalui minimum lalu menggunakan guided filter luminans dari plate. Per-frame refinement menghindari carry-over alpha dan lag dari frame sebelumnya. Renderer menggunakan lebar video sumber dan alpha kontinu untuk matte dengan metadata guided-frame-local. Mask lama tetap terbaca. Kesalahan klasifikasi yang disepakati kedua model masih perlu dinilai pada komposit kontras. Pisahkan gate kualitas setiap interval dari status decode. [Demo gallery](../examples/showcase/README.md)

The optional `pose-consensus` matte profile uses the full Pose model already bundled with MediaPipe Solutions. It reduces alpha outside body support and restores body-supported pixels near measured hand hulls before the guided filter. Pose inference is frame-local. If pose is unavailable on a frame, that frame falls back to the existing selfie consensus. Inspect the profile and pose coverage in the private tracking report, then compare hair, held props, fingers and motion at production resolution.

A locally supplied `Systran/faster-whisper-small` snapshot can be checked against its trusted upstream `?blobs=true` model API response using `AMV_ASR_MANIFEST`. This opt-in verification checks size, Git object IDs or LFS SHA-256 for loader files before inference or cache reuse. Keep upstream license, revision and metadata together. The supplied manifest must come from the publisher. It is not a signature. Without verified weights or measured timestamps, retain phrase estimates. The `pose-flow` matte profile uses already installed MediaPipe and OpenCV. [Production controls](talking-head-edits.md)
