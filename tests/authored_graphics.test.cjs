const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { launchBrowser, serveScene } = require('../scripts/render_runtime');
const { probe } = require('../scripts/render_checks');

const studio = path.resolve(__dirname, '..');

test('authored CLI and MCP stage one measured typography and camera anchor runtime', { timeout: 90000 }, async t => {
  const scratch = mkdtempSync(path.join(tmpdir(), 'amv-graphics-'));
  t.after(() => rmSync(scratch, { recursive: true, force: true }));
  const artwork = path.join(scratch, 'artwork');
  mkdirSync(artwork);
  const script = 'RONDE 1: Printed words register with a dimensional strip.';
  const scriptFile = path.join(scratch, 'script.txt');
  writeFileSync(scriptFile, script);
  writeFileSync(path.join(artwork, 'motion-plan.json'), JSON.stringify({version: 1,
    tracks: {seat: [{frame: 0, value: [0]}, {frame: 17, value: [1]}]},
    events: [{id: 'press', scene: 'registration', frame: 14, action: 'Plate seats', material: 'metal',
      intensity: .6, sfx: 'contact', durationFrames: 6, contactFrame: 17, layers: ['latch', 'paper surface']}],
  }));
  writeFileSync(path.join(artwork, 'artwork.js'), `
    let stage, c, characters, words;
    window.StudioArtwork = {
      async mount(context) {
        const { mountThreeStage, THREE } = await import('../src/authored_three.mjs');
        stage = mountThreeStage(context);
        stage.camera.position.set(-2, 1.3, 7);
        stage.camera.lookAt(0, 0, 0);
        stage.scene.add(new THREE.Mesh(new THREE.BoxGeometry(3, 2, 1), new THREE.MeshBasicMaterial({color:'#227763'})));
        c = new OffscreenCanvas(940,280).getContext('2d',{willReadFrequently:true});
        const config={family:'Space Grotesk',weight:700,minSize:30,maxSize:106,maxWidth:400,tracking:1};
        characters=StudioMotionGraphics.layoutType(c,'A\u0301BC',config);
        words=StudioMotionGraphics.layoutType(c,'Longer editorial response',{...config,unit:'word'});
      },
      paint({frame}) {
        c.clearRect(0,0,940,280);
        const measure=StudioMotionGraphics.paintType(c,words,{x:500,y:160,align:'center',
          progress: frame / 18, fill:'#127654',stagger:.36,lift:70});
        const anchor=stage.worldAt(724,381,1.5);
        window.proof={ measure, anchor: stage.project(anchor), sourceDepth:anchor.z,
          graphemes:characters.spans.map(span=>span.text), wordCount:words.spans.length,
          fitted:words.size, pixels:[...c.getImageData(0,0,940,280).data].filter((_,i)=>i%4===3 && _>0).length,
          image:c.canvas.convertToBlob().then(x=>x.arrayBuffer()).then(x=>[...new Uint8Array(x)]),
        };
        return stage.render();
      },
    };
  `);
  const python = process.env.AMV_TEST_PYTHON || 'python';
  const cli = path.join(scratch, 'cli');
  const mcp = path.join(scratch, 'mcp');
  const options = { cwd: studio, encoding: 'utf8' };
  const build = spawnSync(python, ['scripts/author_motion.py', '--script-file', scriptFile, '--artwork', artwork,
    '--ratio', '16:9', '--three', '--round-seconds', '.5', '--out-dir', cli], options);
  assert.equal(build.status, 0, build.stderr);
  const call = { jsonrpc: '2.0', id: 1, method: 'tools/call', params: {
    name: 'step1_fast_produce_scene', arguments: { prompt_or_script: script, artwork, aspect_ratio: '16:9',
      three: true, round_seconds: .5, out_dir: mcp },
  } };
  const result = spawnSync(python, ['scripts/mcp_server.py'], { ...options, input: JSON.stringify(call) + '\n' });
  assert.equal(result.status, 0, result.stderr);
  assert.notEqual(JSON.parse(result.stdout).result.isError, true, result.stdout);

  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());
  let parity;
  for (const output of [cli, mcp]) {
    const { authoredMotion: { events: [press] } } = JSON.parse(readFileSync(path.join(output, 'src/timeline.json'), 'utf8'));
    assert.equal(press.contactFrame, 17);
    assert.equal(press.contactSeconds, 17 / 60);
    const host = await serveScene(path.join(output, 'index.html'));
    const page = await browser.newPage();
    try {
      await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
      await page.goto(host.url);
      const seek = frame => page.evaluate(async frame => {
        await window.seekToFrame(frame);
        const { image, ...proof } = window.proof;
        return { ...proof, image: await image };
      }, frame);
      const early = await seek(5);
      const settled = await seek(25);
      assert.equal(settled.fitted < 106, true);
      assert.equal(settled.wordCount, 3);
      assert.deepEqual(settled.graphemes, ['A\u0301', 'B', 'C']);
      assert.ok(settled.pixels > early.pixels && early.pixels > 0);
      assert.deepEqual(early.measure, settled.measure);
      assert.ok(settled.measure.width <= 400 && settled.measure.left >= 300);
      assert.deepEqual(await seek(5), early);
      assert.ok(Math.hypot(settled.anchor[0] - 724, settled.anchor[1] - 381) < 1e-8);
      assert.ok(Math.abs(settled.sourceDepth - 1.5) < 1e-8);
      if (parity) assert.deepEqual(parity, settled);
      parity = settled;
    } finally {
      await page.close();
      await host.close();
    }
  }
});

test('authored Three preview keeps layout anchors while rendering filtered reflections and stereo AAC', { timeout: 90000 }, async t => {
  const scratch = mkdtempSync(path.join(tmpdir(), 'amv-material-'));
  t.after(() => rmSync(scratch, { recursive: true, force: true }));
  const artwork = path.join(scratch, 'artwork');
  mkdirSync(artwork);
  const script = path.join(scratch, 'script.txt');
  writeFileSync(script, 'RONDE 1: The prism folds toward the light.');
  writeFileSync(path.join(artwork, 'artwork.js'), `
    let stage, prism, ratio;
    window.StudioArtwork = {
      async mount(context) {
        const { mountThreeStage, THREE } = await import('../src/authored_three.mjs');
        stage = mountThreeStage(context);
        stage.camera.position.z = 6;
        stage.useStudioEnvironment({ color: '#daedeb', floor: '#20352c', intensity: .8 });
        if (!stage.scene.environment?.isTexture || stage.scene.environment.mapping !== THREE.CubeUVReflectionMapping) {
          throw Error('Expected a filtered studio reflection texture');
        }
        ratio = stage.renderer.getDrawingBufferSize(new THREE.Vector2()).toArray();
        prism = new THREE.Mesh(new THREE.BoxGeometry(2.7, 1.9, .5),
          new THREE.MeshStandardMaterial({ color: '#eff5ee', roughness: .26, metalness: 1 }));
        stage.scene.add(prism);
      },
      paint({ frame }) {
        if (String(ratio) !== '960,540' || stage.renderer.domElement.getBoundingClientRect().width !== 1920) {
          throw Error('Expected a half-size drawing buffer with the original design coordinates');
        }
        prism.rotation.y = -.6 + frame * .12;
        return stage.render();
      },
    };
  `);
  const project = path.join(scratch, 'project');
  const options = { cwd: studio, encoding: 'utf8' };
  const build = spawnSync(process.env.AMV_TEST_PYTHON || 'python', ['scripts/author_motion.py', '--script-file', script,
    '--artwork', artwork, '--ratio', '16:9', '--three', '--round-seconds', '.5', '--out-dir', project], options);
  assert.equal(build.status, 0, build.stderr);
  const output = path.join(scratch, 'preview.mp4');
  const run = spawnSync(process.execPath, ['scripts/verify_and_render.js', '--html', path.join(project, 'index.html'),
    '--start-frame', '2', '--frames', '12', '--preview', '--audio-channels', '2', '--out', output], options);
  assert.equal(run.status, 0, run.stderr);
  const proof = JSON.parse(run.stdout);
  assert.equal(proof.authoredMotion.seek, 'exact');
  const audio = probe(output).streams.find(stream => stream.codec_type === 'audio');
  assert.deepEqual([audio.codec_name, audio.sample_rate, audio.channels], ['aac', '48000', 2]);
});
