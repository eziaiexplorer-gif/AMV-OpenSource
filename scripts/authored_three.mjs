import * as THREE from '../vendor/three/build/three.module.js';

export { THREE };

function studioReflectionTarget(renderer, color, floor) {
  const rig = new THREE.Scene();
  rig.background = new THREE.Color(floor);
  const geometry = new THREE.PlaneGeometry(1, 1);
  const panels = [
    { place: [-5, 3.6, 6], size: [7, 3], power: 5 },
    { place: [5, 1.6, 3], size: [2, 6], power: 3.4 },
    { place: [0, 6, -2], size: [8, 3.5], power: 4.6 },
    { place: [-1, 1.4, -7], size: [8, 2.4], power: 2 },
  ];
  for (const { place, size, power } of panels) {
    const material = new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), toneMapped: false });
    const panel = new THREE.Mesh(geometry, material);
    panel.position.set(...place);
    panel.scale.set(...size, 1);
    panel.lookAt(0, 0, 0);
    rig.add(panel);
  }
  const generator = new THREE.PMREMGenerator(renderer);
  try {
    return generator.fromScene(rig, .035);
  } finally {
    generator.dispose();
    geometry.dispose();
    for (const panel of rig.children) panel.material.dispose();
  }
}

export function mountThreeStage({root, width, height, alpha = false}) {
  const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true, alpha});
  renderer.setPixelRatio(globalThis.__AMV_AUTHORED_PREVIEW_SCALE ?? 1);
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const canvas = renderer.domElement;
  Object.assign(canvas.style, { display: 'block', width: `${width}px`, height: `${height}px` });
  canvas.dataset.motionObject = 'three-scene';
  root.append(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 150);
  const gl = renderer.getContext();
  const point = new THREE.Vector3();
  let reflections;
  addEventListener('pagehide', event => {
    if (!event.persisted) {
      reflections?.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
    }
  });

  return {
    scene, camera, renderer,
    useStudioEnvironment({color = '#eef6f4', floor = '#26332e', intensity = 1} = {}) {
      if (![color, floor].every(value => typeof value === 'string' && /^#[a-f\d]{6}$/i.test(value)) ||
          !Number.isFinite(intensity) || intensity < 0) {
        throw new Error('Studio environment needs two hex colors and nonnegative intensity');
      }
      const target = studioReflectionTarget(renderer, color, floor);
      reflections?.dispose();
      reflections = target;
      scene.environment = reflections.texture;
      scene.environmentIntensity = intensity;
    },
    project(worldPoint) {
      camera.updateMatrixWorld();
      point.copy(worldPoint).project(camera);
      return [(point.x + 1) * width / 2, (1 - point.y) * height / 2, point.z];
    },
    worldAt(pixelX, pixelY, z = 0) {
      if (![pixelX, pixelY, z].every(Number.isFinite)) throw new Error('World anchor needs finite coordinates');
      camera.updateMatrixWorld();
      const ray = new THREE.Vector3(pixelX * 2 / width - 1, 1 - pixelY * 2 / height, .5).unproject(camera);
      ray.sub(camera.position);
      if (Math.abs(ray.z) < 1e-9) throw new Error('Camera ray does not intersect the depth plane');
      return ray.multiplyScalar((z - camera.position.z) / ray.z).add(camera.position);
    },
    render() {
      if (gl.isContextLost()) throw new Error('Authored Three.js lost its WebGL2 context');
      renderer.render(scene, camera);
      return {
        backend: 'three-webgl2',
        revision: THREE.REVISION,
        triangles: renderer.info.render.triangles,
        drawCalls: renderer.info.render.calls,
        cameraPosition: camera.position.toArray(),
      };
    },
  };
}
