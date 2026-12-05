# Direct a character from a brief

Choose a medium from the action. Use flowing native SVG contours for a portrait or fine hand silhouette, Canvas strokes for clearly staged physical comedy, or the existing 3D route when a spatial camera move is essential. For an imported painting, ask for or record explicit asset-assisted scope and rights. Keep that character out of native artwork claims.

1. Write the change the audience should see and identify the contact that makes it believable. Choose camera distance, silhouette and negative space around that contact. Record each asset's editable source and origin.
2. Draw the complete figure before binding. Inspect the face axis, neck into collar, wrist into palm, direction of the thumb, loaded hip and sole. Compare the first assembled body against this master at the same scale. The builder takes local artwork.js and an optional world.json and sound-plan.json.
3. Measure lengths and register bind landmarks on the art. Use StudioArtRig for fixed world targets. Use throughPoses from src/authored_pose_layers.mjs for a path passing through intermediate poses. Equal consecutive values hold a contact exactly. Use a separate curve for a free fall or an intentional impact.
4. Stage attention before the hand reaches. Give the prop a world path before pickup and after release. Allow the receiving arm and torso to yield after impact. Keep the camera still during contact QA. Check the painted contour as well as the solved anchor.
5. Build using author_motion.py. Inspect a 2–3 second production preview, a contact crop before/during/after, a profile of the visible silhouettes and a reverse seek. Render accepted internal previews using verify_and_render.js. Keep timestamps of any defects and record whether sound and playback at 1× were reviewed.
6. A native agent-authored project includes new art or choreography authored by an agent. A native procedural claim requires a documented input and a fresh build that changes output without editing the art or renderer. Name the bounded input family. An asset-assisted project retains the origin of its supplied artwork through rasterization, rigging and export.

[Demo gallery](../examples/showcase/README.md)

## Build an original shot

Thumbnail three moments at phone size first. Establish the action line in the neutral pose, the change of supporting foot or hip, and the direction of the other actor's gaze. Keep the outline of the working hand clear of the face and the prop. Draw the hand relaxed, pointing, gripping, releasing and open in the chosen medium. Measure the original artwork before registering the joints. Compare the complete master, bind and first production frame at the same scale. For a planted character, fit pelvis height to leg reach and allow compression where the load changes. Inspect both feet and the painted cuff around the wrist.

For a large silhouette or a change of viewpoint, evaluate the existing low-poly/Three.js route. For a two-person ink scene, import `../src/authored_ink_figure.mjs` from the artwork entry. Its register, figure and palm functions take cast measurements and solved pose data. Keep the location, props, beats and foot targets in the project. Direct the wrists, gaze and torso independently. Show the middle of a movement, the contact and the reaction with a fixed QA camera. Review the result at phone size and crop the critical joint at source size.

For example, from the repository root with the project environment active:

```bash
project=work/my-original-character
python scripts/author_motion.py --script-file "$project/script.txt" --artwork "$project/artwork" --strict-native --round-seconds 4.5 --out-dir /tmp/amv-night-stop
node scripts/verify_and_render.js --html /tmp/amv-night-stop/index.html --check-only
```

Keep `provenance.json` alongside `artwork.js`. Declare version 1, the mode and one files entry per staged artwork input, including optional world.json and sound-plan.json. Each entry records origin, creator, method, upstream, rights and SHA-256. Review licensed runtime, fonts and audio separately. The builder marks legacy projects without a declaration unverified. A checked declaration still requires human source and rights review.

[Demo gallery](../examples/showcase/README.md)

## Draw and review the next brief

| Medium | Construction decision to test on the master |
|---|---|
| Editorial 2D | Group the jacket, jaw and hair into readable masses. Taper the contour at the wrist; reserve the strongest line for the near hand. Test the face centerline and brow/ear levels from front, three-quarter and profile; shorten the far cheek and far eye as the head turns. |
| Ink stickman | Set stroke width against torso length. Keep a gap between hand and torso at phone size. Round the elbow along the solved chain. Use a single thumb break on a small palm and a distinct index silhouette on a point. |
| Low-poly / voxel | Block the rib cage and pelvis as oriented volumes, with shoulder and hip landmarks at their edges. Rotate a neutral master before binding. Check silhouette and wrist contact under the actual camera and light. |

For a fully drawn hand, establish the palm plane, thumb pad and opposing thumb first. Place four unequal finger arcs across the knuckles. Draw the cuff around the forearm, keep an overlap through the wrist turn, and allow the prop to hide individual fingers. In neutral, drop the shoulders and place the pelvis over the planted soles. At contact, shift the loaded hip, angle the shoulder and let the receiving arm yield. Inspect anticipation, grip, release, cushion and recovery at their actual frames. Lead with the eyes and preserve negative space past the pointing finger. A correct wrist anchor can still put a folder over the eyes.

Compare a full phone frame with a face/hand crop. If a watch disappears in the wide view, change the staging or scale before export. If a hurried walk reads as waiting, compare contact spacing and root travel before increasing playback speed. These are artist review procedures. The solver enforces geometry; the owner judges the result. Record the reference source, permitted use and distribution status before importing any asset.

## Strict native builds

Pass `--strict-native` on every new native benchmark and production native claim. A missing declaration or assisted mode fails. The builder checks the staged inventory, metadata files and known assisted digests. Put the effective score at artwork/sound-plan.json and referenced local cue files in inventoried assets. Strict builds use the checked copies. External narration/alignment, fonts, runtime, encoded output, inline data, dynamic requests, origin authenticity and legal rights require separate review. Legacy builds without the flag retain unverified status when the declaration is absent. Use assisted mode only with explicit asset authorization.

## Volumetric SVG characters

Use `tools/extract_svg_character.cjs` to sample a supplied local SVG silhouette and its negative spaces. The extractor uses the existing Three.js SVG loader for nested transforms and records a user-space linear gradient plus the source digest. Keep the original file and asset-assisted provenance. With `author_motion.py --three`, use `authored_svg_volume.mjs` to turn the contour into a bevelled body with separately poseable inlays. Use the spatial chain and world-space foot sampler in `authored_pose_layers.mjs` for art-directed limbs. Keep contact tracks shared with the sound timeline. Before a complete export, compare front, three-quarter and side views and inspect short idle, walk and object-contact proofs. [Demo gallery](../examples/showcase/README.md) · [Demo gallery](../examples/showcase/README.md)
