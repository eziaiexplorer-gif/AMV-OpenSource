# Build a local Three.js scene

Choose D2 for the existing exploded assembly and self-contained GLB import.
Choose the authored CLI for a scene that needs its own mesh layout, camera,
section view or lighting. In an offline project, use the staged Three.js
module and its MIT notice. The engine expects WebGL2 and the user provides
the illustration and choreography.

1. Write the visible sequence in one or more RONDEs. Decide which part, contact or transition must read at phone size. In a mechanism show the interface before and after separation. In a world use a path, silhouette and one clear reason for each new detail.
2. Place an editable artwork.js, optional CSS and declared assets in the artwork directory. Supply provenance.json as for other strict native work. Use a silent sound plan for visual QA or place a local cue at a verified event frame.
3. In StudioArtwork.mount, `await import('../src/authored_three.mjs')`, then call `mountThreeStage(context)`. Use its scene and perspective camera. Setup geometry, materials and lights once. Use state from sceneFrame and the final scene duration in paint, then return the result of `stage.render()`. The verifier checks the recorded Three.js backend and rendered triangle count. `stage.project(worldPoint)` maps an actual Three.js Vector3 to stage x/y and normalized depth. Preview the readable extent of the geometry and the text safe zones at both ratios.
4. Use throughPoses for continuous motion with rest intervals. Set absolute transforms every frame. Check the settled contacts, camera angle, optical overlap and light at the authored action frames. Keep geometry and foley in the same edited timeline. A 60 fps export can take longer than real time.

From the installed checkout, run `bash examples/showcase/reproduce.sh three` to check a native Three.js scene and export an editable project. For production, stage your own artwork and use `--start-frame` and `--frames` to review a difficult interval before exporting the full video.

[Demo gallery](../examples/showcase/README.md)

When a scene combines custom shader materials with regular meshes, check the compiled material on the first frame where its object becomes visible. The export verifier treats a Three.js shader link or compile error as a failed render even when other meshes draw valid triangles. This check also applies to an embedded authored project.

## Pencahayaan studio dan refraksi

`stage.useStudioEnvironment({ color, floor, intensity })` membuat pantulan studio yang sudah difilter untuk Three.js. Berikan `color` dan `floor` sebagai warna heksadesimal enam digit. Set sekali pada `mount`. Pantulan memengaruhi material fisik dan membiarkan lighting langsung, kamera, geometri, serta latar diatur oleh artwork.

Untuk kaca, gunakan volume tertutup dengan ketebalan fisik, bevel, `MeshPhysicalMaterial` dengan `transmission`, `thickness`, `ior` dan roughness rendah. Tempatkan garis atau bentuk opaque di belakang kaca agar pembelokan dapat diperiksa. Atur kontras tipografi pada bidang yang tetap terbaca. Transmission Three.js bekerja pada pass latar opaque. Susun beberapa refraktor dengan sadar ketika saling menutup. `--preview` memakai setengah ukuran drawing buffer Three.js dengan ukuran koordinat artwork yang sama. `--preview-detail` dan master memakai drawing buffer penuh. Periksa frame dengan material, bayangan, dan depth paling sulit pada kedua kualitas.
