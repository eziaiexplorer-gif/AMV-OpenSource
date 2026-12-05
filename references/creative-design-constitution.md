# Creative Design Constitution

Apply this workflow to every AMV project, including talking head, documentary, explainer, social, product, brand and logo motion, kinetic type, Canvas, Three.js, character, stickman and cinematic work. Choose the aesthetic from the brief. The same discipline supports restrained editorial work, maximalist campaigns and expressive animation.

## STOP-SLOP before production

Record the audience, communication objective, central message, visual archetype and art direction. Define typography, color, grid, focal hierarchy, motion language, editorial rhythm, visual storytelling and sound. Separate reference observations, selected design decisions and source rights. Study framing, timing and visual principles from references, then create original work suited to the brief.

For each scene, record what the viewer should understand, where they should look first, the hero and supporting elements, what motivates movement, how picture and narration relate and how attention passes to the next scene. Remove elements without a clear role in communication, aesthetics or story. Place internal instructions and engine attribution in source and reports. Confirm that any visible brand, badge, handle or watermark belongs in the delivery.

Persist these decisions in the existing production input. Put `design` in `--scene-plan` for preset and footage builds, or in the artwork directory's `motion-plan.json` for authored Canvas or Three.js. Keep the normal layout, motion or audio plan in that same file. Use `{"version":1,"design":{...}}` for a design-only file. The resulting `src/timeline.json` records provided decisions and pending fields. For brand motion, put `design` in the version 1 brand brief and describe the beat in each existing chapter. Production notes can contain private project details. Keep them with the editable project unless cleared for delivery.

```json
{
  "version": 1,
  "design": {
    "brief": {
      "audience": "First-time commuters",
      "objective": "Explain where to transfer",
      "message": "Change lines at the river station",
      "archetype": "Editorial wayfinding",
      "artDirection": "One legible route with recognizable stations",
      "typography": "Display serif for the hook and plain sans for directions",
      "color": "Paper and ink with green reserved for the active route",
      "grid": "Left text column with clear space around the route",
      "hierarchy": "Station name, the link, then the platform number",
      "motion": "A traveling highlight follows the order of the stops",
      "rhythm": "Hold the transfer beat long enough to read it",
      "storytelling": "Show the viewer's journey from departure to transfer",
      "sound": "Keep the narrator clear and use a soft tick at the handoff"
    },
    "scenes": [{
      "round": 1,
      "understanding": "The two lines share a station",
      "focus": "The station at the intersection",
      "hero": "Shared station node",
      "support": "Line names and route segments",
      "motionPurpose": "Trace the approach to the interchange",
      "narrationLink": "The reveal follows the spoken station name",
      "transition": "Carry the route color into the platform shot"
    }]
  }
}
```

## Design the sequence

- **Composition.** Establish one clear first read. Use a grid, optical alignment, visual scale, proximity, figure-ground and negative space. Use thirds or an asymmetric subject position when they help. Vary shot scale, density, layout, emphasis and transitions while carrying core identity across the cut. Set safe margins for the actual aspect ratio and check after camera moves. Reserve room for captions and important hand movements.
- **Typography.** Assign separate roles to the headline, support, body, caption, value, annotation, CTA and micro-label. Choose type by voice, licensing, language coverage and legibility. Set weights, tracking, kerning, leading, line rhythm and optical margins in context. Check actual glyphs, including accents, italic overhang and numerals. Simplify copy with the meaning intact, reflow, adjust the container, move it, revise the grid or split the beat before reducing size. Inspect meaningful wraps at delivery size. Introduce kinetic words with purpose and hold until readable. Keep phrase layouts stable and preserve timestamp provenance, using phrase fallback where word evidence is weak.
- **Color and material.** Use a coherent palette keyed to subject, audience, brand and mood. Reserve accent color, luminance and motion for a reason. Review type against its changing local background and check natural skin, highlights, shadows and consistency between cuts. Use neon, glass, gradients, particles, bento, reflections and flare when they reinforce the treatment. Treat generic glows, decorative floating shapes, stock AI icons, identical cards, unsupported charts and repetitive compositions as review prompts.
- **Motion and editorial.** Use anticipation, spacing, weight, follow-through, secondary action and motivated camera changes. Lead the eye from the primary beat to a secondary beat. A hold, a cut and linear movement can each be deliberate. Use bounded bounce and a curve suited to the object. Add blur where it clarifies direction or speed. Let image and sound honor the arc of the narration, from hook through development to resolution.
- **Talking head.** Default to a medium close-up or a crop ending near the waist. Pull back briefly for important gestures. Project measured hand direction through the edited crop and keep typography clear of face and hands. Use contextually informative B-roll and foreground composition when hair or hand mattes fail close inspection. Protect original speech and skin tone.
- **Character and 3D.** Establish identity, silhouettes, proportions, expression, anatomy suited to the style and clear physical contacts. Inspect feet, weight transfer and reach/grasp/release through the action. Give the camera a specific job. Use lighting to separate planes, keep materials coherent, and preserve the product or character silhouette during motion.
- **Sound.** Place licensed local sounds where an action, material, gesture, transition or narrative beat calls for them. Check synchronization, levels, repetitive cues and intelligibility. Keep source dialogue and external audio import available. SuaraBox remains a separate program.

## UNSLOP after a short preview

Build an editable draft. Render a short difficult interval. Inspect actual frames from the opening, intended readable hold, densest typography, gesture/contact, transition and ending as applicable. Review hierarchy, balance, alignment, color, whitespace, context, originality, motion, pacing, matte and clutter. At normal playback check continuity, reading time, sync and listening quality. Choose the highest-impact defect, change the source, rerender its interval and inspect again. Record frames, findings, decisions and unresolved items. Mark unavailable picture or sound review pending. Render a master once the agreed preview gate is cleared.

## Read the three kinds of evidence

1. **Hard fails** stop delivery for measured defects. `verify_and_render.js` checks the scene clock, caption timing and supported geometry, profile fonts, assets, audio, frame size, encode and full decode. The shared gate checks visible DOM labels, registered authored Canvas text and tracked caption/face intersections. Brand export checks measured Canvas ink during readable holds, validates its asset/score contracts and verifies video streams and decode. Review the exact scope in `designQuality` and use the current renderer's own diagnostics as evidence.
2. **Design warnings** prompt review. Current signals include small type at 360 px viewing width, dense registered text, specifically declared flat low-contrast surfaces, and an authored artwork hold shared across all sampled frames. Treat palette complexity, animation simultaneousness, layout repetition and hierarchy as picture judgments where renderer evidence is absent. A warning is compatible with a documented creative choice.
3. **Creative review** covers picture, originality, storytelling, composition, character appeal, finish and listening. Store decisions independently of technical pass status. Automated reports leave picture and listening pending. Owner approval and publication authorization have their own records.

For a deliberately cropped inscription, bleed or overlapping text layer, identify the exact render labels and the source-frame interval using the inclusive `startFrame` and exclusive `endFrame`. For example, `"overrides":[{"rule":"overlap","targets":["title","ghost-title"],"startFrame":48,"endFrame":61,"reason":"Align the outgoing ghost with the incoming title during the match cut."}]`. Use `safe-area`, `viewport` or `clipping` with one label, or `overlap` with two. Use stable DOM `data-design-id` values or Canvas `paintType(...,{designId:'title',role:'headline'})`. Applied exceptions appear in the render report. Caption-to-face collision, missing declared fonts, frame clocks and rights remain independent checks. Mark text frames with `data-design-clip` for measured ink inspection and flat opaque surfaces with `data-design-flat` for a contrast advisory. For native Three.js, use measured DOM overlays alongside WebGL diagnostics. Inspect unregistered raster text, masks, gradients, complex materials and creative overlaps in the actual frames.
