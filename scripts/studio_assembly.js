import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { box, mesh, std } from './geometry.js';
import { productModels } from './studio_product_models.js';

const smooth = value => {
  const unit = Math.max(0, Math.min(1, value));
  return unit * unit * (3 - 2 * unit);
};

function illustration(domain, palette) {
  const group = new THREE.Group();
  const base = std('#30556b', .12, .72);
  const light = std('#dfdbc4', .06, .69);
  const accent = std(palette.accentHero, .12, .56);
  if (Object.hasOwn(productModels, domain)) {
    productModels[domain](group);
    return group;
  }
  switch (domain) {
    case 'city':
    case 'retail': {
      box(group, 3.05, .15, 2.18, base, 0, -.64, 0);
      box(group, 2.74, .11, 1.89, light, 0, -.51, 0);
      const walls = new THREE.Group();
      group.add(walls);
      box(walls, 2.54, 1.05, .13, light, 0, .08, -.87);
      box(walls, .13, 1.05, 1.78, light, -1.22, .08, 0);
      box(walls, .13, 1.05, 1.78, light, 1.22, .08, 0);
      box(walls, .38, 1.05, .11, light, -1.01, .08, .86);
      box(walls, .45, 1.05, .11, light, .99, .08, .86);
      box(walls, .38, 1.05, .11, light, -.1, .08, .86);
      box(walls, 2.56, .18, .13, light, 0, .53, .86);
      box(walls, .91, .32, .10, light, .52, -.27, .86);
      box(walls, .88, .05, .20, base, .52, -.1, .88);
      const roof = new THREE.Group();
      group.add(roof);
      for (const sign of [-1, 1]) {
        const panel = box(roof, 1.63, .11, 2.07, accent, sign * .73, .96, 0, .025);
        panel.rotation.z = -sign * .31;
        for (let row = 0; row < 5; row++) {
          const joint = box(roof, 1.64, .023, .028, base, sign * .73, 1.025, -.82 + row * .41, .008);
          joint.rotation.z = -sign * .31;
        }
      }
      box(roof, .13, .12, 2.12, accent, 0, 1.2, 0, .034);
      break;
    }
    case 'space': {
      box(group, 1, 1.25, .83, light);
      for (const side of [-1, 1]) {
        box(group, 1.28, .62, .10, accent, side * 1.24, 0, 0);
        box(group, .46, .10, .10, base, side * .75, 0, 0);
      }
      mesh(group, new THREE.CylinderGeometry(.30, .08, .3, 32), base, 0, .72, 0);
      break;
    }
    case 'network': {
      const face = std('#1e3441', .08, .64);
      for (let index = 0; index < 3; index++) {
        const rack = new THREE.Group();
        rack.position.y = index * .43;
        group.add(rack);
        box(rack, 2.7, .38, 1.64, base);
        box(rack, 2.32, .23, .05, face, 0, 0, .83, .02);
        for (const y of [-.059, 0, .059]) {
          box(rack, 1.35, .025, .021, base, -.28, y, .86, .008);
        }
        box(rack, .14, .052, .022, index === 1 ? accent : light, .88, 0, .86, .01);
      }
      break;
    }
    default:
      box(group, 2.7, .24, 1.62, base, 0, -.35, 0);
      box(group, 2.24, .22, 1.29, accent, 0, -.035, 0);
      box(group, .87, .18, .70, light, -.49, .39, 0);
      box(group, .66, .18, .50, light, .53, .39, 0);
      break;
  }
  return group;
}

const CLEARANCE_EPSILON = .0001;

function mountModel(model, stage, baseHeight) {
  const bounds = new THREE.Box3().setFromObject(model);
  const size = bounds.getSize(new THREE.Vector3());
  const maxSize = Math.max(size.x, size.y, size.z);
  let primitives = 0;
  model.traverse(node => { if (node.isMesh) primitives++; });
  if (!primitives || !Number.isFinite(maxSize) || maxSize <= 0) throw Error('D2 model has no renderable mesh geometry');
  const group = new THREE.Group();
  const scale = 3.05 / maxSize;
  model.position.sub(bounds.getCenter(new THREE.Vector3()));
  group.add(model);
  group.scale.setScalar(scale);
  group.position.y = baseHeight + .002 + size.y * scale / 2;
  stage.add(group);
  let assembly = model;
  while (assembly.children.length === 1 && !assembly.children[0].isMesh) assembly = assembly.children[0];
  group.updateMatrixWorld(true);
  const parts = assembly.children.map(part => ({
    part, position: part.position.clone(), bounds: new THREE.Box3().setFromObject(part),
  })).filter(part => !part.bounds.isEmpty()).sort((a, b) => a.bounds.min.y - b.bounds.min.y);
  const layers = [];
  // Overlapping height intervals travel together so assembled joints keep their original transforms.
  for (const part of parts) {
    const previous = layers.at(-1);
    if (previous && part.bounds.min.y < previous.bounds.max.y - CLEARANCE_EPSILON) {
      previous.parts.push(part);
      previous.bounds.union(part.bounds);
    } else {
      layers.push({ parts: [part], bounds: part.bounds.clone() });
    }
  }
  if (!layers.length) {
    layers.push({ parts: [{ part: model, position: model.position.clone() }], bounds: new THREE.Box3().setFromObject(model) });
  }
  const axis = new THREE.Vector3(0, 1, 0).applyMatrix3(new THREE.Matrix3().setFromMatrix4(assembly.matrixWorld).invert());
  return { group, primitives, components: parts.length || 1, layers, axis };
}

function fitCamera(camera, bounds, yaw) {
  const target = bounds.getCenter(new THREE.Vector3());
  const direction = new THREE.Vector3(Math.sin(yaw), .40, Math.cos(yaw)).normalize();
  const right = new THREE.Vector3().crossVectors(camera.up, direction).normalize();
  const up = new THREE.Vector3().crossVectors(direction, right);
  const vertical = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * .87;
  const horizontal = vertical * camera.aspect;
  const corners = [];
  let distance = 1;
  for (const x of [bounds.min.x, bounds.max.x]) {
    for (const y of [bounds.min.y, bounds.max.y]) {
      for (const z of [bounds.min.z, bounds.max.z]) {
        const world = new THREE.Vector3(x, y, z);
        const relative = world.clone().sub(target);
        distance = Math.max(distance, relative.dot(direction) + Math.max(
          .5, Math.abs(relative.dot(right)) / horizontal, Math.abs(relative.dot(up)) / vertical,
        ));
        corners.push(world);
      }
    }
  }
  camera.position.copy(target).addScaledVector(direction, distance);
  camera.lookAt(target);
  camera.updateMatrixWorld(true);
  return corners.every(corner => {
    const point = corner.project(camera);
    return Math.abs(point.x) < .98 && Math.abs(point.y) < .98 && Math.abs(point.z) < 1;
  });
}

export async function createAssembly(stage, timeline, palette, { width, height, wide }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power', preserveDrawingBuffer: true });
  const renderScale = wide ? 1.2 : 1;
  renderer.setSize(Math.ceil(width * renderScale), Math.ceil(height * renderScale), false);
  Object.assign(renderer.domElement.style, { width: '100%', height: '100%' });
  stage.append(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#adc5ce');
  scene.fog = new THREE.Fog('#adc5ce', 10, 24);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const room = new RoomEnvironment();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(room, .04).texture;
  scene.environmentIntensity = .53;
  room.dispose();
  pmrem.dispose();
  scene.add(new THREE.HemisphereLight('#e7f3ff', '#6b7b77', 1.72));
  const key = new THREE.DirectionalLight('#fff1d0', 2.36);
  key.position.set(2, 6, 4);
  scene.add(key);
  const rim = new THREE.DirectionalLight('#aee3ff', 1.3);
  rim.position.set(-4, 2, -4);
  scene.add(rim);
  const camera = new THREE.PerspectiveCamera(wide ? 34 : 40, width / height, .1, 40);
  const surface = mesh(scene, new THREE.PlaneGeometry(80, 80), std('#a7bcc9', 0, .97), 0, -1.40, 0);
  surface.rotation.x = -Math.PI / 2;
  const plinth = box(scene, 4.18, .18, 3.05, std('#456575', .12, .68), 0, -1.27, 0, .04);
  const plinthBounds = new THREE.Box3().setFromObject(plinth);
  const grid = new THREE.GridHelper(26, 52, '#6e8b99', '#829da9');
  grid.position.y = -1.394;
  grid.material.transparent = true;
  grid.material.opacity = .35;
  scene.add(grid);
  const models = new Map();
  if (timeline.modelFile) {
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const result = await new GLTFLoader().loadAsync(new URL(timeline.modelFile, document.baseURI).href);
    models.set(timeline.modelFile, mountModel(result.scene, scene, plinthBounds.max.y));
  }
  let activeModel;
  return state => {
    const domain = state.plan.domain;
    const energyObject = domain === 'energy' && state.plan.objects.find(({ kind }) => kind === 'battery' || kind === 'solar');
    const id = timeline.modelFile || (domain === 'energy' ? energyObject?.kind || 'battery' : domain);
    if (!models.has(id)) models.set(id, mountModel(illustration(id, palette), scene, plinthBounds.max.y));
    if (activeModel) activeModel.group.visible = false;
    activeModel = models.get(id);
    activeModel.group.visible = true;
    const cut = state.plan.cues.find(cue => cue.action === 'cutaway');
    const disassembly = cut ? smooth((state.frame - cut.frame) / cut.durationFrames) :
      smooth((state.progress - .42) / .21) * (1 - smooth((state.progress - .74) / .22));
    const { layers, axis } = activeModel;
    const gap = Math.min(.58, 1.30 / Math.max(1, layers.length - 1));
    let lift = 0;
    for (const [index, layer] of layers.entries()) {
      if (index) {
        const assemblyEntrance = cut ? 0 : 1 - smooth((state.progress - index / layers.length * .12) / .27);
        lift += gap * Math.max(disassembly, .55 * assemblyEntrance);
      }
      for (const { part, position } of layer.parts) part.position.copy(position).addScaledVector(axis, lift);
    }
    activeModel.group.updateMatrixWorld(true);
    const modelBounds = new THREE.Box3();
    let previousTop;
    let minimumGap = Infinity;
    let baseClearance;
    for (const layer of layers) {
      const bounds = new THREE.Box3();
      for (const { part } of layer.parts) bounds.expandByObject(part);
      if (previousTop === undefined) baseClearance = bounds.min.y - plinthBounds.max.y;
      else minimumGap = Math.min(minimumGap, bounds.min.y - previousTop);
      previousTop = bounds.max.y;
      modelBounds.union(bounds);
    }
    const frameFits = fitCamera(camera, modelBounds.union(plinthBounds), .29 + smooth(state.progress) * .61);
    const violations = [];
    if (Math.min(baseClearance, minimumGap) < -CLEARANCE_EPSILON) violations.push('D2 geometry intersects an adjacent assembly layer or the plinth');
    if (!frameFits) violations.push('D2 model or plinth leaves the camera frame');
    renderer.render(scene, camera);
    if (renderer.getContext().isContextLost()) violations.push('D2 lost its WebGL context');
    return { backend: 'three-webgl', real3D: true, primitives: activeModel.primitives,
      components: activeModel.components, model: timeline.modelFile || null, assembly: timeline.modelFile ? 'glb' : id, disassembly,
      clearance: { layers: layers.length, minimumGap: Number.isFinite(minimumGap) ? minimumGap : null, baseClearance, frameFits }, violations };
  };
}
