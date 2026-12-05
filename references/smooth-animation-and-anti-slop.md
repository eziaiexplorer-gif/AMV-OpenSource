# Smooth Animation Choreography, Emil Kowalski Motion System & Miqdad Anti-Slop Rules
*Integrated Standards from `emilkowalski/skills` (`animate`), `miqdadbadjuber/anti-slop` (`R-01..R-40`), & 60fps RK4 Spring Physics*

Start with the [Creative Design Constitution](creative-design-constitution.md). Use these motion techniques for CSS, SVG, Canvas or Three.js according to the brief and the beat.

---

## 1. Emil Kowalski's Design-Engineering Animation Rules (`emilkowalski/skills/animate`)

These defaults suit interactive cards and certain on-screen graphics. In authored motion, choose the timing that fits the object's behavior and the editorial cue.

### A. UI motion defaults
| Pattern to inspect | Starting point | What to check |
| :--- | :--- | :--- |
| **Full scale-up from zero** | Start close to final size for a physical or UI object. | Growth from zero can illustrate a particle, vector stroke or explicit shape transformation. |
| **`ease-in` on entrances or UI** | **Strong custom `ease-out` or analytical spring** | `ease-in` starts slow, delaying the exact frame the viewer's eye is watching. |
| **Default CSS easing** | **`cubic-bezier(0.23, 1, 0.32, 1)` (`--ease-out`)** for a quick UI landing. | Use linear timing where constant speed is the intended behavior. |
| **`transition: all`** | **Explicitly name `transform, opacity`** | `transition: all` animates unintended layout properties and causes frame drops. |
| **Animating `width`, `height`, `top`, `left`, `margin`, `padding`** | **GPU-only: `transform`, `opacity`, `clip-path`** | Layout/paint properties thrash the main thread; `transform` & `opacity` run on the GPU at 60fps. |
| **Everything entering on the same frame** | **Staggered cascade (`30–80ms` / `2–5 frames` @ 60fps)** | Simultaneous movement looks like a static wall; staggered cascades guide the viewer's eye. |
| **Excessive rubbery bounce (`bounce > 0.35`)** | **Controlled physical bounce (`0.10–0.25`)** | Over-bouncing looks cartoonish; controlled damping (`zeta = 0.72–0.88`) feels weighted and premium. |

### B. Reusable easing tokens
```css
:root {
  /* Strong ease-out for entering/exiting cards, badges, and callouts (Emil Kowalski) */
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  /* Strong ease-in-out for on-screen camera pans, morphs, and position shifts */
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  /* Apple / iOS sheet & kinetic card whip curve */
  --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);
  /* Snappy editorial expo-out for odometer digits & telemetry bars */
  --ease-expo-out: cubic-bezier(0.16, 1, 0.3, 1);
}
```

### C. Named Motion Purpose Gate (Step 2 of `emilkowalski/skills/animate`)
Every animated element in a video scene must serve one of these 5 explicit purposes (if you cannot name its purpose, do not animate it):
1. **Spatial Consistency**: Showing where an object/part came from and how it fits into the 3D/2.5D assembly.
2. **State Indication**: Making a transformation legible (e.g., solid shell -> ghosted X-ray cutaway, or `Ikuti` -> `Mengikuti ✔`).
3. **Preventing a Jarring Cut**: Bridging round transitions via shared-axis camera pan (`translateX`) or Z-axis zoom-through.
4. **Explanation**: Demonstrating how a physical or financial mechanism works in real time (e.g., heating coil wattage draw, liquid residue stuck on bottle walls).
5. **Delight & Visual Hook**: High-craft hero choreography in the first `3.0 seconds` (`0–180 frames`) to lock viewer retention.

---

## 2. Miqdad Badjuber's `anti-slop` Visual & UI Filter (`miqdadbadjuber/anti-slop`)

Use the principles below to critique a draft. Use the shared rendered-frame gate for measured defects and the creative review for taste, density and rhythm.

### A. Pre-build intent (`R-37` & Part 3)
Record audience, archetype, motion and pacing in the existing plan's `design` block. A bold hook can be followed by a quiet explanation and a held closing frame. Decide where movement will shift attention.

### B. Composition and effects review (`R-01` to `R-31`)

1. Use a coherent palette and accents with clear jobs. Check a gradient at the point where text needs to read.
2. Choose symbols, shapes and materials with meaning in the scene. Keep the eye on the subject when adding glow, reflections or glass.
3. Give rounds distinct camera distances, layouts and motion hierarchies when the narrative changes. Maintain recognizable anchors across the cut.
4. Apply radius, spacing, weight and type contrast according to the role of each element.

---

## 3. Deterministic 60fps Physics & Emil-Easing Runtime (`scripts/smooth_physics_engine.js`)

Use `SmoothPhysicsEngine` when the route calls for its curves, springs or subtle secondary movement. Calculate motion from the current frame for deterministic seeking. Include intentional holds, particularly during a read or after a strong accent:

```javascript
// 1. A close-to-final-scale UI entrance
const entrance = SmoothPhysicsEngine.emilEntrance(frame, startFrame, {
  durationFrames: 22,
  fromScale: 0.94,
  fromY: 28,
});
cardEl.style.opacity = entrance.opacity;
cardEl.style.transform = `translate3d(0, ${entrance.y}px, 0) scale(${entrance.scale})`;

// 2. Staggered 3D / UI Cascade (3-5 frames stagger per child)
items.forEach((item, idx) => {
  const p = SmoothPhysicsEngine.staggeredSpring(frame, roundStartFrame + 10, idx, {
    staggerFrames: 4,
    preset: SmoothPhysicsEngine.SPRING_PRESETS.heavy3DProp,
  });
  const scale = 0.94 + 0.06 * p;
  item.position.y = (1 - p) * 1.8;
  item.scale.setScalar(scale);
});

// 3. Optional secondary movement during a motivated beat
const alive = SmoothPhysicsEngine.computeAliveMicroMotion(frame, roundIndex, 60);
heroGroup.position.y = baseHeight + alive.bobY;
heroGroup.rotation.z = alive.tiltZ;
camera.position.x = baseCamX + Math.sin(alive.cameraOrbitAngle) * 0.6;
```
