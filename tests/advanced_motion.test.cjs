const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { spawnSync } = require('node:child_process');
const { launchBrowser, serveScene } = require('../scripts/render_runtime');
const { inspectFrame } = require('../scripts/render_checks');

async function directory(t) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-advanced-'));
  t.after(() => fs.rm(root, {recursive: true, force: true}));
  return root;
}

function build(args) {
  const result = spawnSync(process.env.AMV_TEST_PYTHON || 'python', args, {
    cwd: path.resolve(__dirname, '..'), encoding: 'utf8', timeout: 30000,
  });
  assert.equal(result.status, 0, result.stderr || result.error?.message);
}

async function openScene(t, project, viewport) {
  const server = await serveScene(path.join(project, 'index.html'));
  const browser = await launchBrowser(require('playwright'));
  t.after(async () => {
    await browser.close();
    await server.close();
  });
  const page = await browser.newPage({viewport, serviceWorkers: 'block'});
  await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
  const external = [];
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === new URL(server.url).origin) return route.continue();
    external.push(url.origin);
    return route.abort();
  });
  await page.goto(server.url);
  return {page, external};
}

test('the authored CLI stages a licensed local Three.js runtime and renders perspective on seek', {timeout:60000}, async t => {
  const root = await directory(t);
  const project = path.join(root, 'project');
  const artwork = path.join(root, 'artwork');
  await fs.mkdir(artwork);
  await fs.writeFile(path.join(root, 'script.txt'), 'RONDE 1: View the ring from two angles.');
  await fs.writeFile(path.join(artwork, 'artwork.js'), `
    let stage, ring;
    window.StudioArtwork = {
      async mount(context) {
        const { THREE, mountThreeStage } = await import('../src/authored_three.mjs');
        stage = mountThreeStage(context);
        ring = new THREE.Mesh(new THREE.TorusGeometry(.8,.2,12,28), new THREE.MeshNormalMaterial());
        stage.scene.add(ring);
      },
      paint({ frame }) {
        stage.camera.position.set(4 * frame / 59, 1, 4);
        stage.camera.lookAt(ring.position);
        return stage.render();
      }
    };
  `);
  build(['scripts/author_motion.py', '--script-file', path.join(root,'script.txt'), '--artwork', artwork,
    '--three', '--ratio', '16:9', '--round-seconds', '1', '--out-dir', project]);
  assert.match(await fs.readFile(path.join(project,'vendor/three/LICENSE'),'utf8'), /MIT License/);
  const {page, external} = await openScene(t, project, {width:1920, height:1080});
  const start = await inspectFrame(page, 0, 60);
  assert.deepEqual(start.issues, []);
  assert.equal(start.three.backend, 'three-webgl2');
  assert.ok(start.three.triangles > 100);
  const first = await page.screenshot();
  const end = await inspectFrame(page, 59, 60);
  assert.deepEqual(end.issues, []);
  assert.notDeepEqual(end.three.cameraPosition, start.three.cameraPosition);
  assert.notDeepEqual(await page.screenshot(), first);
  await inspectFrame(page, 0, 60);
  assert.deepEqual(await page.screenshot(), first);
  assert.deepEqual(external, []);
});

test('SHADER-10 reports and paints Canvas when an initialized WebGL context is lost', {timeout:60000}, async t => {
  const root = await directory(t);
  const project = path.join(root, 'project');
  build(['scripts/fast_produce.py', '--prompt', 'RONDE 1: Riak cahaya.', '--style', 'SHADER-10',
    '--round-seconds', '1', '--offline', '--out-dir', project]);
  const {page, external} = await openScene(t, project, {width:1080, height:1920});
  await page.evaluate(() => {
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
      const context = getContext.call(this, kind, ...args);
      if (kind === 'webgl') window.testGL = context;
      return context;
    };
  });
  const before = await inspectFrame(page, 4, 60);
  assert.equal(before.visual.backend, 'webgl-shader');
  await page.evaluate(() => new Promise(resolve => {
    window.testGL.canvas.addEventListener('webglcontextlost', resolve, {once: true});
    window.testGL.getExtension('WEBGL_lose_context').loseContext();
  }));
  const after = await inspectFrame(page, 9, 60);
  assert.equal(after.visual.backend, 'canvas-particles');
  assert.match(after.visual.warning, /context lost/i);
  assert.deepEqual(after.issues, []);
  assert.deepEqual(external, []);
});

test('export rejects a failed material even when another mesh renders and moves', {timeout:60000}, async t => {
  const root=await directory(t);
  const art=path.join(root,'artwork'), project=path.join(root,'project');
  await fs.mkdir(art);
  await fs.writeFile(path.join(root,'script.txt'),'RONDE 1: Inspect two surfaces.');
  await fs.writeFile(path.join(art,'artwork.js'),`
    let stage, ring;
    window.StudioArtwork={
      async mount(context){
        const {THREE,mountThreeStage}=await import('../src/authored_three.mjs');
        stage=mountThreeStage(context);
        const geometry=new THREE.TorusGeometry(.7,.2,8,18);
        ring=new THREE.Mesh(geometry,new THREE.MeshNormalMaterial());
        const invalid=new THREE.Mesh(geometry,new THREE.ShaderMaterial({
          fragmentShader:'void main() { gl_FragColor = unboundColor; }'
        }));
        invalid.position.x=1;
        stage.scene.add(ring,invalid);
        stage.camera.position.z=4;
      },
      paint({frame}) {ring.rotation.y=frame/30; return stage.render();}
    };
  `);
  build(['scripts/author_motion.py','--script-file',path.join(root,'script.txt'),'--artwork',art,
    '--three','--ratio','16:9','--round-seconds','1','--out-dir',project]);
  const result=spawnSync(process.execPath,['scripts/verify_and_render.js','--html',path.join(project,'index.html'),
    '--check-only'],{encoding:'utf8', timeout:40000});
  assert.notEqual(result.status,0);
  assert.match(result.stderr,/THREE\.WebGLProgram: Shader Error/);
});
