const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');
const test = require('node:test');

const studio = path.resolve(__dirname, '..');

test('authored CLI draws deterministic frames and rejects a blank or unsafe composition', {timeout: 90000}, t => {
  const root = mkdtempSync(path.join(tmpdir(), 'amv-authored-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const artwork = path.join(root, 'artwork');
  mkdirSync(artwork);
  const script = path.join(root, 'script.txt');
  const project = path.join(root, 'built');
  writeFileSync(script, 'RONDE 1: A dot slides.');
  writeFileSync(path.join(artwork, 'artwork.js'), [
    "window.StudioArtwork = { paint({ root, frame }) {",
    "  if (!root.firstChild) root.innerHTML = '<svg width=\"100%\" height=\"100%\"><circle data-motion-object=\"dot\" r=\"84\" cy=\"570\" fill=\"orange\"/></svg>';",
    "  root.querySelector('circle').setAttribute('cx', 540 + frame * 6);",
    "} };",
  ].join('\n'));
  const built = spawnSync(process.env.AMV_TEST_PYTHON || 'python', [
    'scripts/author_motion.py', '--artwork', artwork, '--script-file', script,
    '--ratio', '16:9', '--round-seconds', '1', '--out-dir', project,
  ], { cwd: studio, encoding: 'utf8' });
  assert.equal(built.status, 0, built.stderr || built.error?.message);
  const qa = () => spawnSync(process.execPath, [
    'scripts/verify_and_render.js', '--html', path.join(project, 'index.html'), '--check-only',
  ], { cwd: studio, encoding: 'utf8' });
  const valid = qa();
  assert.equal(valid.status, 0, valid.stderr || valid.error?.message);
  const result = JSON.parse(valid.stdout);
  assert.equal(result.authoredMotion.seek, 'exact');
  assert.ok(result.authoredMotion.distinctSamples >= 3);
  const timeline = JSON.parse(readFileSync(path.join(project, 'src/timeline.json'), 'utf8'));
  assert.equal(timeline.authoredMotion.captions, false);
  const authorScript = path.join(project, 'artwork/artwork.js');
  writeFileSync(authorScript, 'window.StudioArtwork = { paint() {} };');
  const blank = qa();
  assert.notEqual(blank.status, 0);
  assert.match(blank.stderr, /Missing visible authored artwork/i);
  writeFileSync(authorScript, [
    "window.StudioArtwork = { paint({ root }) {",
    "  root.innerHTML = '<div data-motion-object style=\"position:absolute;top:20px;left:0;font-size:40px\"><span data-motion-label>Outside</span></div>';",
    "} };",
  ].join('\n'));
  const unsafe = qa();
  assert.notEqual(unsafe.status, 0);
  assert.match(unsafe.stderr, /Text outside safe area/i);
  writeFileSync(authorScript, [
    "window.StudioArtwork = { paint({ root }) {",
    "  if (!root.firstChild) root.innerHTML = '<img data-motion-object width=\"240\" height=\"240\" src=\"artwork/assets/absent.png\">';",
    "} };",
  ].join('\n'));
  const missing = qa();
  assert.notEqual(missing.status, 0);
  assert.match(missing.stderr, /Asset HTTP 404|Asset failed.*absent\.png/i);
});

test('isolated shutter samples follow the track, respect cuts and reproduce after a reverse seek', {timeout: 45000}, async t => {
  const { launchBrowser, serveScene } = require('../scripts/render_runtime');
  const root = mkdtempSync(path.join(tmpdir(), 'amv-exposure-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const artwork = path.join(root, 'artwork');
  mkdirSync(artwork);
  const script = path.join(root, 'script.txt'), project = path.join(root, 'built');
  writeFileSync(script, 'RONDE 1: Prepare.\nRONDE 2: Cut.');
  writeFileSync(path.join(artwork, 'artwork.js'), `
    let layer, context;
    window.StudioArtwork = {
      mount({root}) {
        layer = document.createElement('canvas');
        layer.width = 256;
        layer.height = 8;
        layer.dataset.motionObject = 'test-layer';
        context = layer.getContext('2d', {willReadFrequently:true});
        root.append(layer);
      },
      paint({frame, motion}) {
        motion.expose(context, (surface, sample) => {
          surface.fillStyle = 'red';
          surface.fillRect(Math.floor(sample.at('slide')[0]), 0, 3, 8);
        }, {angle:frame === 6 ? 0 : 360, samples:4});
        window.pixelCheck = [...context.getImageData(0,0,256,1).data]
          .filter((_, i) => i % 4 === 3);
        window.easeCheck = motion.at('cubic')[0];
      }
    };
  `);
  writeFileSync(path.join(artwork, 'motion-plan.json'), JSON.stringify({version:1, tracks:{slide:[
    {frame:0,value:[20]}, {frame:10,value:[220],ease:'linear'},
    {frame:29,value:[55],ease:'linear'}, {frame:30,value:[239],ease:'linear'}, {frame:59,value:[239]},
  ],cubic:[{frame:0,value:[0]}, {frame:10,value:[1],ease:[1/3,0,2/3,0]}]}}));
  const built = spawnSync(process.env.AMV_TEST_PYTHON || 'python', [
    'scripts/author_motion.py', '--artwork', artwork, '--script-file', script,
    '--ratio', '16:9', '--round-seconds', '.5', '--out-dir', project,
  ], {cwd:studio, encoding:'utf8'});
  assert.equal(built.status, 0, built.stderr || built.error?.message);
  const server = await serveScene(path.join(project, 'index.html'));
  let browser;
  try {
    browser = await launchBrowser(require('playwright'));
    const page = await browser.newPage();
    await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
    await page.goto(server.url);
    const seek = frame => page.evaluate(async requested => {
      await window.seekToFrame(requested);
      return window.pixelCheck.flatMap((alpha,x) => alpha > 0 ? [[x,alpha]] : []);
    }, frame);
    const blur = await seek(5);
    assert.ok(Math.abs(await page.evaluate(() => window.easeCheck)-.125) < 1e-6);
    assert.deepEqual(blur.map(([x])=>x), [112,113,114,117,118,119,122,123,124,127,128,129]);
    assert.ok(blur.every(([,alpha]) => alpha >= 62 && alpha <= 65));
    assert.deepEqual(await seek(6), [[140,255],[141,255],[142,255]]);
    assert.deepEqual(await seek(30), [[239,255],[240,255],[241,255]]);
    assert.ok((await seek(29)).every(([x]) => x < 68));
    assert.deepEqual(await seek(5), blur);
  } finally {
    await browser?.close();
    await server.close();
  }
});
