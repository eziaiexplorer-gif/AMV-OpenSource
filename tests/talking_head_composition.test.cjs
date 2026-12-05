const test = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {serveScene, launchBrowser} = require('../scripts/render_runtime');
const {inspectFrame, probe, validateExport} = require('../scripts/render_checks');
const {applyAlphaHoldouts, safeHoldouts} = require('../scripts/tracking_runtime');
const {cameraAt, frameComposition} = require('../scripts/talking_head_composition');

test('chapter reserves its transformed visual envelope above the entire moving head', () => {
  const {headExclusion, chapterPlacement} = require('../scripts/talking_head_composition');
  const r = {left: -110, top: -170, width: 1320, height: 2350};
  const a = headExclusion({box:[.4,.33,.15,.09],crown:[.475,.30]}, r);
  const b = headExclusion({box:[.43,.29,.15,.09],crown:[.505,.26]}, r);
  assert.ok(b.top < r.top+.26*r.height);
  assert.ok(b.left < r.left+.43*r.width);
  const safe = {left:100, right:980, top:140, bottom:1700};
  const placement = chapterPlacement(safe, [a,b], [840,250], 35);
  assert.ok(placement.width >= 480);
  assert.ok(placement.top + placement.height + 35 <= b.top);
  assert.equal(chapterPlacement(safe, [a,null,b], [840,250], 35), null);
});

test('localized matte cleanup keeps strong alpha, connected edge detail and tracked subjects', () => {
  const holdout = [.10,.10,.30,.30];
  const pose = {head:{box:[.60,.30,.20,.25]}, hands:[]};
  assert.deepEqual(safeHoldouts([holdout], pose), [holdout]);
  assert.deepEqual(safeHoldouts([holdout], {...pose, hands:[{indexTip:[.37,.39]}]}), []);
  assert.deepEqual(safeHoldouts([holdout], {...pose, head:{box:[.29,.20,.12,.14]}}), []);
  assert.deepEqual(safeHoldouts([holdout], {...pose, head:null}), []);
  const alpha = new Uint8ClampedArray(64*64*4);
  const index = (x,y) => (y*64+x)*4;
  alpha[index(12,14)] = 120;
  alpha[index(19,20)] = 89;
  alpha[index(21,21)] = 202;
  alpha[index(5,20)] = 149;
  applyAlphaHoldouts(alpha,64,64,[holdout]);
  assert.equal(alpha[index(12,14)],0);
  assert.equal(alpha[index(19,20)],89);
  assert.equal(alpha[index(21,21)],202);
  assert.equal(alpha[index(5,20)],149);
});

test('camera returns to wide after a held push and overrides are local', () => {
  const key = (frame, scale) => ({frame, scale, anchor: [.45,.25], easing: 'ease'});
  const move = {startFrame: 0, endFrame: 180, keyframes: [key(0,1),key(45,1.14),key(80,1.14),key(180,1)]};
  assert.equal(cameraAt(move, 0).scale, 1);
  assert.equal(cameraAt(move, 63).scale, 1.14);
  assert.ok(cameraAt(move, 150).scale < cameraAt(move, 100).scale);
  assert.ok(cameraAt(move, 30).scale > 1.1 && cameraAt(move, 30).scale < 1.14);
  assert.deepEqual(cameraAt(move, 30).anchor, [.45,.25]);
  assert.equal(cameraAt(move, 180).scale, 1);
  const treatment = {startFrame: 12, endFrame: 39, effectiveMode: 'notebook-pip'};
  const plan = {treatments: [treatment], camera: [], broll: [], cues: []};
  assert.equal(frameComposition(plan, 11).shot, undefined);
  assert.equal(frameComposition(plan, 12).shot, treatment);
  assert.equal(frameComposition(plan, 39).shot, undefined);
});

test('crop, cut, camera and caption stay aligned with gesture and matte across seeks', {timeout: 120000}, async t => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-composition-'));
  t.after(() => fs.rm(root, {recursive: true, force: true}));
  const build = spawnSync(process.env.AMV_TEST_PYTHON || 'python',
    ['tests/make_composition_fixture.py', root], {encoding: 'utf8', timeout: 65000});
  assert.equal(build.status, 0, build.stderr);
  const result = JSON.parse(build.stdout);
  const timeMap = result.videoEditReport.timeMap;
  assert.equal(timeMap.length, 2);
  const cut = Math.round(timeMap[1].outputStart * 60);
  const server = await serveScene(result.htmlScenePath);
  const browser = await launchBrowser(require('playwright'));
  t.after(async () => { await browser.close(); await server.close(); });
  const page = await browser.newPage({viewport: {width: 1080, height: 1920}});
  await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
  await page.goto(server.url);
  const sample = async frame => {
    const value = await inspectFrame(page, frame, 60);
    assert.deepEqual(value.issues, []);
    const pixels = await page.locator('#foreground-cutout').evaluate(canvas => {
      const context = canvas.getContext('2d', {willReadFrequently:true});
      return [.25,.75].map(x => [...context.getImageData(canvas.width * x, 10, 1, 1).data]);
    });
    return {value, pixels, caption: await page.locator('#caption-dock').textContent()};
  };
  const firstWord = await sample(6);
  assert.match(firstWord.caption, /Pertama/);
  assert.ok((await page.locator('#caption-dock').boundingBox()).y < 500);
  assert.equal(firstWord.value.tracking.composition.mode, 'speaker');
  const bground = await sample(20);
  assert.equal(bground.value.tracking.composition.broll, 'background');
  assert.equal(bground.value.tracking.foreground.drawn, true);
  assert.equal(bground.value.tracking.anchors[0].id, 'gesture-001');
  const before = await sample(cut - 2);
  assert.deepEqual(before.pixels.map(p => p[3]), [255,0]);
  assert.ok(before.pixels[0][0] > 215);
  assert.equal(before.value.tracking.anchors.length, 0);
  assert.equal(await page.locator('#th-gesture-line').isVisible(), false);
  await sample(20);
  assert.equal(await page.locator('#th-gesture-line').isVisible(), true);
  await sample(cut - 2);
  const after = await sample(cut + 17);
  assert.deepEqual(after.pixels.map(p => p[3]), [0,255], JSON.stringify({cut, frame: after.value.frame, composition: after.value.tracking.composition}));
  assert.ok(after.pixels[1][2] > 215);
  assert.match(after.caption, /Kedua/);
  assert.ok(before.value.tracking.cameraScale > 1.08);
  assert.deepEqual(await sample(cut - 2), before);
  const cutaway = await inspectFrame(page, 78, 60);
  assert.deepEqual(cutaway.issues, []);
  assert.equal(cutaway.tracking.composition.wholeCut, true);
  assert.equal(cutaway.tracking.foreground, null);
  const paper = await inspectFrame(page, 98, 60);
  assert.deepEqual(paper.issues, []);
  assert.equal(paper.tracking.composition.mode, 'paper-kinetic-whip');

  // Exercise the compiled speaker path using synthetic observations solely for placement.
  await page.evaluate(() => {
    const timeline = window.__TIMELINE;
    timeline.talkingHead.shotPlan.treatments[0].captionBand = 'tracked';
    for (const f of timeline.tracking.frames)
      f.head = {box:[.4,.24,.2,.14],center:[.5,.31],crown:[.5,.20]};
  });
  await sample(6);
  const tracked = await page.locator('#caption-dock').evaluate(el => ({
    enabled:el.hasAttribute('data-tracked'), top:el.getBoundingClientRect().top,
    planned:parseFloat(el.style.getPropertyValue('--speaker-lane'))}));
  assert.equal(tracked.enabled,true);
  assert.ok(Math.abs(tracked.top-tracked.planned) < 1);
  await sample(20);
  assert.equal(await page.locator('#caption-dock').getAttribute('data-tracked'),null);
  await sample(6);
  assert.equal((await page.locator('#caption-dock').boundingBox()).y,tracked.top);

  await page.evaluate(() => {
    const plan = window.__TIMELINE.talkingHead.shotPlan;
    plan.productionStyle = 'TH-02';
    Object.assign(plan.treatments[1], {title:'Pertama', accent:'Pertama', textStyle:'orchid',
      captionDesign:'display', captionAccent:'Pertama', captionReveal:'word', gradient:['#ffa9cd','#ac74ff']});
  });
  const depth = await sample(33);
  assert.equal(depth.value.tracking.foreground.titleVisible, true);
  assert.equal(await page.locator('#caption-dock').getAttribute('data-display'), '');
  assert.equal(await page.locator('#th-title').textContent(), 'Pertama');
  assert.equal(await page.locator('#th-title').evaluate(el => getComputedStyle(el).zIndex), '4');
  assert.ok((await page.locator('#foreground-cutout').boundingBox()).width >= 1080);
  await sample(6);
  assert.deepEqual(await sample(33), depth);

  const preview = path.join(root, 'preview.mp4');
  const render = spawnSync(process.execPath, ['scripts/verify_and_render.js', '--html', result.htmlScenePath,
    '--preview', '--start-frame', '13', '--frames', '8', '--out', preview], {encoding: 'utf8', timeout: 45000});
  assert.equal(render.status, 0, render.stderr);
  validateExport(probe(preview), {width: 540, height: 960, fps: 30, totalFrames: 4});

  const oddPreview = path.join(root, 'preview-odd.mp4');
  const odd = spawnSync(process.execPath, ['scripts/verify_and_render.js', '--html', result.htmlScenePath,
    '--preview', '--start-frame', '13', '--frames', '7', '--out', oddPreview], {encoding: 'utf8', timeout: 45000});
  assert.equal(odd.status, 0, odd.stderr);
  validateExport(probe(oddPreview), {width: 540, height: 960, fps: 60, totalFrames: 7});

  const paddedPreview = path.join(root, 'preview-padded.mp4');
  const padded = spawnSync(process.execPath, ['scripts/verify_and_render.js', '--html', result.htmlScenePath,
    '--preview', '--preview-detail', '--pad-preview', '--start-frame', '13', '--frames', '7', '--out', paddedPreview],
    {encoding: 'utf8', timeout: 45000});
  assert.equal(padded.status, 0, padded.stderr);
  validateExport(probe(paddedPreview), {width: 1080, height: 1920, fps: 30, totalFrames: 4});
  const metadata = JSON.parse(padded.stdout);
  assert.equal(metadata.paddedSourceFrames, 1);
  assert.equal(metadata.sourceFrames, 7);

  const mask = path.join(path.dirname(result.htmlScenePath), 'out/foreground_mask.webm');
  const shortMask = path.join(root, 'short.webm');
  const trim = spawnSync('ffmpeg', ['-v', 'error', '-i', mask, '-frames:v', '20',
    '-c:v', 'libvpx-vp9', '-threads', '1', shortMask], {encoding: 'utf8'});
  assert.equal(trim.status, 0, trim.stderr);
  await fs.copyFile(shortMask, mask);
  const check = spawnSync(process.execPath, ['scripts/verify_and_render.js', '--html', result.htmlScenePath,
    '--check-only'], {encoding: 'utf8', timeout: 40000});
  assert.equal(check.status, 1);
  assert.match(check.stderr, /Foreground mask must match/);
});

test('ASR phrase containing a mismatch keeps every word in phrase mode', () => {
  const vm = require('node:vm');
  const dock = {style: {}, replaceChildren(...words) { this.words = words; }};
  const context = {window: {}, document: {getElementById: () => dock,
    createElement: () => ({dataset: {}})}};
  vm.runInNewContext(require('node:fs').readFileSync('scripts/scene_runtime.js', 'utf8'), context);
  const words = [
    {id: 'a', word: 'Pakai', startFrame: 0, endFrame: 4, timestampOrigin: 'asr'},
    {id: 'b', word: 'React', startFrame: 4, endFrame: 8, timestampOrigin: 'estimated'},
  ];
  const scene = {captionTiming: 'asr', captionChunks: [{startFrame: 0, endFrame: 8, words}]};
  context.window.StudioSceneRuntime.renderCaption(scene, 2);
  assert.deepEqual(dock.words.map(word => word.className), ['cap-word','cap-word']);
});

test('tracked caption lane stays fixed through a late hand entry and a reverse seek', () => {
  const {captionLane} = require('../scripts/talking_head_composition');
  const timeline = {fps:10, sourceVideo:{width:1000,height:1600},
    safeZones:{width:1000,height:1600,left:80,right:80,top:80,bottom:140},
    tracking:{backend:'mediapipe',sourceFps:10,frames:Array.from({length:10}, (_,i) => ({
      time:i/10,head:{box:[.4,.22,.2,.13]},hands:i<7?[]:[
        {id:'Left',wrist:[.4,.58],indexTip:[.45,.56],palm:[.42,.57]}]}))}};
  const shot = {startFrame:0,endFrame:10};
  const plan = {camera:[],cues:[],broll:[]};
  const early = captionLane(timeline,plan,{...shot,endFrame:6},185);
  const whole = captionLane(timeline,plan,shot,185);
  assert.ok(early > 580 && early < 1000);
  assert.ok(whole > 1030 && whole+185 <= 1460);
  assert.equal(captionLane(timeline,plan,shot,185),whole);
  timeline.tracking.frames[8].head=null;
  assert.equal(captionLane(timeline,plan,{...shot},185),null);
});

test('cutaway aperture exposes moving plate at both ends and covers the middle', () => {
  const vm = require('node:vm');
  const env = {window:{}};
  vm.runInNewContext(require('node:fs').readFileSync('scripts/scene_runtime.js','utf8'),env);
  const inset = env.window.StudioSceneRuntime.cutawayInset;
  const shot = {startFrame:12,endFrame:42,apertureFrames:6};
  assert.equal(inset(shot,12),50);
  assert.equal(inset(shot,18),0);
  assert.equal(inset(shot,41),50);
  assert.ok(inset(shot,15)>0 && inset(shot,15)<50);
  assert.equal(inset(shot,15),inset(shot,38));
  assert.equal(inset({...shot,apertureFrames:0},14),0);
});
