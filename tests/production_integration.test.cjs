const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const {launchBrowser, serveScene} = require('../scripts/render_runtime');
const {inspectFrame, probe, validateExport} = require('../scripts/render_checks');

test('MCP builds one timed project with native Three.js, video B-roll, retained captions and SFX', {timeout:90000}, async t => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(),'amv-integration-'));
  t.after(() => fs.rm(root,{recursive:true,force:true}));
  const build = spawnSync(process.env.AMV_TEST_PYTHON || 'python',['tests/make_production_integration.py',root],{encoding:'utf8'});
  assert.equal(build.status,0,build.stderr);
  const result = JSON.parse(build.stdout);
  const mix = JSON.parse(await fs.readFile(path.join(root,'project/assets/audio/mix_manifest.json')));
  assert.equal(mix.speechSidechain,true);
  assert.equal(mix.shotSfx.length,1);
  assert.equal(mix.narrationTracks.length,1);
  const server = await serveScene(result.htmlScenePath);
  const browser = await launchBrowser(require('playwright'));
  t.after(async() => { await browser.close(); await server.close(); });
  const page = await browser.newPage({viewport:{width:1080,height:1920}});
  await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
  const external=[];
  await page.route('**/*', route=>{
    if (new URL(route.request().url()).origin === new URL(server.url).origin) return route.continue();
    external.push(route.request().url());
    return route.abort();
  });
  await page.goto(server.url);
  await assert.rejects(page.evaluate(() => window.seekToFrame(30,30)),/frame rate/);
  const frame = async f => {
    const report = await inspectFrame(page,f,60);
    assert.deepEqual(report.issues,[],JSON.stringify(report));
    return report;
  };
  const speaker = await frame(29);
  assert.equal(speaker.authoredCutaway,undefined);
  const a = await frame(30);
  assert.equal(a.authoredCutaway.frame,12);
  assert.equal(a.authoredCutaway.backend,'three-webgl2');
  assert.equal(a.videoTime,speaker.videoTime);
  assert.ok(a.authoredCutaway.triangles>0);
  assert.match(await page.locator('#caption-dock').innerText(),/Klip/);
  assert.equal(await page.locator('iframe').count(),1);
  assert.equal((await frame(65)).authoredCutaway.frame,47);
  assert.equal((await frame(66)).authoredCutaway,undefined);
  assert.equal(await page.locator('iframe').count(),0);
  assert.equal((await frame(75)).tracking.composition.broll,'cutaway');
  const inset = await frame(105);
  assert.equal(inset.authoredCutaway.frame,18);
  assert.equal(inset.tracking.composition.broll,'pip');
  assert.ok(Math.abs(inset.videoTime-105/60)<1/60);
  const box = await page.locator('iframe').boundingBox();
  assert.ok(box.width>100 && box.width<540 && Math.abs(box.width/box.height-16/9)<.01);
  assert.equal(await page.locator('iframe').count(),1);
  assert.deepEqual((await frame(30)).authoredCutaway,a.authoredCutaway);
  assert.equal((await frame(153)).authoredCutaway,undefined);
  assert.equal(await page.locator('iframe').count(),0);
  assert.deepEqual(external,[]);
  const iframe = page.locator('iframe');
  await frame(30);
  await iframe.evaluate(node => { node.contentWindow.seekToFrame = async () => { throw new Error('fixture renderer failure'); }; });
  await assert.rejects(page.evaluate(() => window.seekToFrame(31,60)),/Authored cutaway 1: fixture renderer failure/);
  assert.equal(await page.locator('iframe').count(),0);
  assert.equal((await frame(30)).authoredCutaway.frame,12);
  await page.close();
  const mp4=path.join(root,'part.mp4');
  const render=spawnSync(process.execPath,['scripts/verify_and_render.js','--html',result.htmlScenePath,
    '--preview','--start-frame','27','--frames','12','--out',mp4],{encoding:'utf8',timeout:45000});
  assert.equal(render.status,0,render.stderr);
  validateExport(probe(mp4),{width:540,height:960,fps:30,totalFrames:6});
});

test('authored motion follows its keyframes and cutaway sound exports a matching dry comparison', {timeout:90000}, async t => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(),'amv-action-sound-'));
  t.after(() => fs.rm(root,{recursive:true,force:true}));
  const build = spawnSync(process.env.AMV_TEST_PYTHON || 'python',
    ['tests/make_production_integration.py',root,'--action-sound'],{encoding:'utf8'});
  assert.equal(build.status,0,build.stderr);
  const project = path.join(root,'project');
  const result = JSON.parse(build.stdout);
  const mix = JSON.parse(await fs.readFile(path.join(project,'assets/audio/mix_manifest.json')));
  assert.equal(mix.speechSidechain,true);
  const shot = mix.shotSfx.find(shot => shot.source === 'authored-action');
  assert.deepEqual([shot.startFrame, shot.endFrame, shot.offsetFrame], [30,66,12]);
  // Inspect PCM in the second action window. An earlier click alone makes
  // whole-file hashes differ even if the final authored stem goes missing.
  function lateAudio(file) {
    const decoded=spawnSync('ffmpeg',['-v','error','-ss','1.78','-i',path.join(project,'assets/audio',file),
      '-t','0.48','-ac','1','-ar','16000','-f','s16le','-']);
    assert.equal(decoded.status,0);
    return decoded.stdout;
  }
  const wet=lateAudio('master_mix.wav'), dry=lateAudio('sfx_off.wav');
  assert.equal(wet.length,dry.length);
  let peak=0;
  for(let i=0;i<wet.length;i+=2) peak=Math.max(peak,Math.abs(wet.readInt16LE(i)-dry.readInt16LE(i)));
  assert.ok(peak>8,'late authored cue must survive the dialogue key');
  const server = await serveScene(result.htmlScenePath);
  const browser = await launchBrowser(require('playwright'));
  try {
    const page = await browser.newPage({viewport:{width:1080,height:1920}});
    await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
    await page.goto(server.url);
    const position = frame => page.evaluate(async value => {
      await window.seekToFrame(value);
      return document.querySelector('iframe').contentWindow.__authoredThreeDiagnostics.cameraPosition[0];
    },frame);
    assert.deepEqual([await position(30),await position(54),await position(42),await position(30)], [1,3,1.5,1]);
  } finally {
    await browser.close();
    await server.close();
  }
  const on=path.join(root,'on.mp4'), off=path.join(root,'off.mp4');
  const render=spawnSync(process.execPath,['scripts/verify_and_render.js','--html',result.htmlScenePath,
    '--preview','--start-frame','44','--frames','28','--out',on,'--sfx-off-out',off],{encoding:'utf8',timeout:60000});
  assert.equal(render.status,0,render.stderr);
  const hash = (file,stream) => {
    const result=spawnSync('ffmpeg',['-v','error','-i',file,'-map',stream,'-c','copy','-f','hash','-hash','sha256','-'],{encoding:'utf8'});
    assert.equal(result.status,0,result.stderr);
    return result.stdout;
  };
  validateExport(probe(off),{width:540,height:960,fps:30,totalFrames:14});
  assert.equal(hash(on,'0:v:0'),hash(off,'0:v:0'));
  assert.notEqual(hash(on,'0:a:0'),hash(off,'0:a:0'));
});
