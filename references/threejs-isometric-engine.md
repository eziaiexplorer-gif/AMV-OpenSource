# True 3D Three.js Isometric Diorama, Universal 3D Model Loader & Procedural Prop Engine (`Style ISO-02` & `Style VS-01`)
*Smooth-Shaded PBR Isometric Stage, Multi-Part Compound Props & External `.glb`/`.gltf`/`.obj`/`.fbx` Loader*

Use the local authored route for a custom camera, mesh groups and exact frame
control in a production export. D2 already stages a local core and optional
GLB loader. The examples below are design references. [Local Three.js production](authored-three-production.md)

## CRITICAL VISUAL QUALITY RULES (NO FLAT 2D OR WIREFRAME BOXES)

1. **NEVER put `EdgesGeometry` wireframes on every 3D mesh**: Putting thick wireframe outlines on characters, trees, or props makes them look like flat CAD boxes. Use **smooth PBR / Toon shading (`MeshStandardMaterial` / `MeshPhysicalMaterial`)** with soft shadows, specular highlights, and **selective emissive neon strips** only where real neon tubes exist (floor perimeter trim, ceiling cornice, sign frames, and podium rings).
2. **Use ACESFilmic Tone Mapping & 4-Light Studio Rig**:
   - `renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.18;`
   - Combine a soft hemisphere light (`HemisphereLight(0xe0f2fe, 0x04100c, 0.8)`), a shadow-casting warm key light (`DirectionalLight(0xffffff, 1.15)`), a cool cyan rim light (`PointLight(0x00f5d4, 1.6, 26)`), and a magenta fill light (`PointLight(0xf43f5e, 1.2, 26)`).
3. **Build Multi-Part Compound 3D Objects or Load External `.glb` Models**: Every hero prop must be either a multi-part `THREE.Group()` (`8–12 sub-parts`) or an external `.glb`/`.gltf`/`.obj`/`.fbx` 3D model normalized via `loadAndNormalize3DModel()`.

---

## 1. Universal 3D Model Loader & Bounding-Box Auto-Normalizer (`.glb`, `.gltf`, `.obj`, `.fbx`)

Include these CDN loaders in `index.html` when loading external 3D models from `assets/models/` or URLs:
```html
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/DRACOLoader.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/OBJLoader.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/FBXLoader.js"></script>
```

Use this deterministic helper to load, auto-scale, center, ground (`min.y = 0`), and animate any 3D model at 60fps:
```javascript
window.__modelsLoadedPromises = window.__modelsLoadedPromises || [];
window.__activeModelMixers = window.__activeModelMixers || [];

export function loadAndNormalize3DModel(sceneOrGroup, url, {
  targetSize = 2.4,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  clipIndex = 0,
} = {}) {
  const ext = url.split('?')[0].split('.').pop().toLowerCase();
  const promise = new Promise((resolve, reject) => {
    const onLoaded = (rootObj, animations = []) => {
      rootObj.traverse((child) => {
        if (child.isMesh) {
          child.castShadow = true;
          child.receiveShadow = true;
        }
      });

      const box = new THREE.Box3().setFromObject(rootObj);
      const size = new THREE.Vector3();
      box.getSize(size);
      const maxDim = Math.max(size.x, size.y, size.z, 0.001);
      const scaleFactor = targetSize / maxDim;
      rootObj.scale.setScalar(scaleFactor);

      const scaledBox = new THREE.Box3().setFromObject(rootObj);
      const center = new THREE.Vector3();
      scaledBox.getCenter(center);
      rootObj.position.x += position[0] - center.x;
      rootObj.position.y += position[1] - scaledBox.min.y;
      rootObj.position.z += position[2] - center.z;
      rootObj.rotation.set(rotation[0], rotation[1], rotation[2]);

      const wrapper = new THREE.Group();
      wrapper.add(rootObj);
      sceneOrGroup.add(wrapper);

      if (animations && animations.length > 0) {
        const mixer = new THREE.AnimationMixer(rootObj);
        const action = mixer.clipAction(animations[Math.min(clipIndex, animations.length - 1)]);
        action.play();
        window.__activeModelMixers.push(mixer);
      }
      resolve(wrapper);
    };

    if (ext === 'glb' || ext === 'gltf') {
      const loader = new THREE.GLTFLoader();
      if (typeof THREE.DRACOLoader !== 'undefined') {
        const draco = new THREE.DRACOLoader();
        draco.setDecoderPath('https://www.gstatic.com/draco/v1/decoders/');
        loader.setDRACOLoader(draco);
      }
      loader.load(url, (gltf) => onLoaded(gltf.scene, gltf.animations), undefined, reject);
    } else if (ext === 'obj') {
      new THREE.OBJLoader().load(url, (obj) => onLoaded(obj, []), undefined, reject);
    } else if (ext === 'fbx') {
      new THREE.FBXLoader().load(url, (fbx) => onLoaded(fbx, fbx.animations || []), undefined, reject);
    } else {
      reject(new Error('Unsupported 3D format: ' + ext));
    }
  });

  window.__modelsLoadedPromises.push(promise);
  return promise;
}

export function stepAll3DModelMixers(timeInSeconds) {
  for (const mixer of window.__activeModelMixers) {
    mixer.setTime(timeInSeconds);
  }
}
```

---

## 2. Copy-Paste Three.js 3D Isometric Factory (`iso3d-factory.js`)

```javascript
export function createIsometricStageRenderer(container, width = 1080, height = 1920) {
  const scene = new THREE.Scene();
  const aspect = width / height;
  const frustum = 14.5;
  const camera = new THREE.OrthographicCamera(
    (-frustum * aspect) / 2,
    (frustum * aspect) / 2,
    frustum / 2,
    -frustum / 2,
    0.1,
    1000
  );
  camera.position.set(18, 14.8, 18);
  camera.lookAt(0, 0.2, 0);

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.18;
  container.appendChild(renderer.domElement);

  const hemi = new THREE.HemisphereLight(0xe0f2fe, 0x04100c, 0.8);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xffffff, 1.15);
  keyLight.position.set(14, 26, 12);
  keyLight.castShadow = true;
  scene.add(keyLight);

  const cyanRim = new THREE.PointLight(0x00f5d4, 1.6, 26);
  cyanRim.position.set(-7, 6, 7);
  scene.add(cyanRim);

  const pinkRim = new THREE.PointLight(0xf43f5e, 1.2, 26);
  pinkRim.position.set(7, 7, -6);
  scene.add(pinkRim);

  return { scene, camera, renderer };
}
```
