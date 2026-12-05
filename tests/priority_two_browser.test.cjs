const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { launchBrowser, serveScene } = require('../scripts/render_runtime');
const { inspectFrame } = require('../scripts/render_checks');
const { sampleAt, contentRect } = require('../scripts/tracking_runtime');
const root = path.resolve(__dirname, '..');

async function fixture(t, ratio, kind='narration') {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(),'amv-visuals-'));
  t.after(() => fs.rm(directory,{ recursive:true,force:true }));
  const build = spawnSync('python',['tests/make_production_fixture.py',directory,'--ratio',ratio,'--kind',kind],
    { cwd:root,encoding:'utf8',timeout:180000 });
  assert.equal(build.status,0,build.stderr);
  const server = await serveScene(JSON.parse(build.stdout).htmlScenePath);
  const browser = await launchBrowser(require('playwright'));
  t.after(async () => { await browser.close(); await server.close(); });
  const [width,height] = ratio==='9:16' ? [1080,1920] : [1920,1080];
  const page = await browser.newPage({ viewport:{ width,height } });
  await page.addInitScript(() => { window.__HEADLESS_RENDER=true; });
  await page.goto(server.url);
  return page;
}

for (const ratio of ['9:16','16:9']) {
  test(`all ten renderers produce distinct, readable, repeatable geometry with identical data and palette in ${ratio}`, { timeout:180000 }, async t => {
    const page = await fixture(t,ratio);
    const result = await page.evaluate(async () => {
      await window.seekToFrame(25);
      const scene = window.__TIMELINE.scenes[0], bp = window.__BLUEPRINT.scenes[0];
      const canvas = document.getElementById('offline-canvas');
      bp.visualPlan = { ...bp.visualPlan,objects:[{kind:'shoe',label:'Sepatu'},{kind:'layers',label:'Lapisan sol'}],
        steps:['Sepatu','Lapisan sol','Busa','Karet'] };
      async function draw(style,frame=25) {
        const d = StudioVisualStyles.render(canvas,frame,scene,bp,window.__BLUEPRINT.archetype.palette,style,window.__TIMELINE);
        const r = d.region;
        const pixels = canvas.getContext('2d').getImageData(Math.ceil(r.x),Math.ceil(r.y),Math.floor(r.w)-1,Math.floor(r.h)-1).data;
        const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256',pixels))].map(n=>n.toString(16).padStart(2,'0')).join('');
        const mini = document.createElement('canvas');mini.width=64;mini.height=48;
        mini.getContext('2d').drawImage(canvas,r.x,r.y,r.w,r.h,0,0,64,48);
        const thumbnail = Array.from(mini.getContext('2d').getImageData(0,0,64,48).data);
        return { hash,thumbnail,diagnostics:d,occupied:pixels.filter((v,i)=>i%4===3 && v>0).length/(pixels.length/4) };
      }
      const styles=[];
      for (const style of StudioVisualStyles.registry) {
        const a=await draw(style);await draw(style,30);const b=await draw(style);
        styles.push({style,...a,repeatHash:b.hash});
      }
      return styles;
    });
    assert.equal(result.length,10);
    assert.equal(new Set(result.map(r=>r.hash)).size,10);
    for (const r of result) {
      assert.equal(r.hash,r.repeatHash,`${r.style} must be deterministic after seeking`);
      assert.ok(r.occupied>.03,`${r.style} must draw visible geometry`);
      for (const label of r.diagnostics.labels) {
        const region=r.diagnostics.region;
        assert.ok(label.fontSize>=16,`${r.style}: ${label.text} too small`);
        assert.ok(label.left>=region.x-2 && label.right<=region.x+region.w+2 && label.top>=region.y-2 && label.bottom<=region.y+region.h+2,`${r.style}: ${label.text} clipped`);
      }
    }
    for (let i=0;i<result.length;i++) for (let j=i+1;j<result.length;j++) {
      const a=result[i],b=result[j];
      const different=a.thumbnail.filter((v,index)=>Math.abs(v-b.thumbnail[index])>20).length/a.thumbnail.length;
      assert.ok(different>.05,`${a.style}/${b.style} must differ by more than a label or accent`);
    }
    assert.equal(result.find(r=>r.style==='SHADER-10').diagnostics.backend,'webgl-shader');
  });

  test(`measured pose moves overlays safely and lost detections hide them in ${ratio}`, { timeout:180000 }, async t => {
    const page = await fixture(t,ratio,'video');
    await page.evaluate(() => {
      window.__TIMELINE.tracking={ backend:'test-measured-trajectory',sourceFps:30,frames:Array.from({length:36},(_,i)=>({
        time:i/30,head:i<24 ? {box:[.15+i*.012,.25,.18,.28]} : null,
        hands:i<24 ? [{id:'hand-1',palm:[.85,.35],indexTip:[.85,.12],stableGesture:'POINT_UP'}] : [],
      })) };
    });
    const first = await inspectFrame(page,10,60);
    const second = await inspectFrame(page,35,60);
    assert.deepEqual(first.issues,[]);
    assert.deepEqual(second.issues,[]);
    assert.ok(first.tracking.boxes.some(b=>b.id==='head-hook'),'A safe tracked head hook must actually appear');
    assert.ok(first.tracking.boxes.some(b=>b.id==='hand-callout-0'),'A stable measured pointing gesture must show a callout');
    assert.ok(second.tracking.headBounds.left>first.tracking.headBounds.left+30,'Overlay coordinates follow actual motion');
    assert.ok(second.tracking.boxes.find(b=>b.id==='head-hook').left>first.tracking.boxes.find(b=>b.id==='head-hook').left+30);
    const lost=await inspectFrame(page,55,60);
    assert.deepEqual(lost.issues,[]);
    assert.equal(lost.tracking.headBounds,null);
    assert.equal(lost.tracking.boxes.length,0);
    assert.equal(await page.locator('#head-hook').isVisible(),false);
    assert.equal(await page.locator('#hand-callout-0').isVisible(),false);
  });
}

test('topic objects, word-timed cutaway, and measured audio energy change rendered pixels', { timeout:180000 }, async t => {
  const page=await fixture(t,'16:9');
  const result=await page.evaluate(async () => {
    await window.seekToFrame(25);
    const timeline=window.__TIMELINE,scene=timeline.scenes[0],bp=window.__BLUEPRINT.scenes[0],canvas=document.getElementById('offline-canvas');
    const draw=(kind,style='VS-01',cutFrame=100,energy=0)=>{
      bp.visualPlan={...bp.visualPlan,objects:[{kind,label:'Topik'}],cues:[{action:'cutaway',frame:cutFrame,durationFrames:10}]};
      timeline.audioEnvelope=[];timeline.audioEnvelope[25]=energy;
      StudioVisualStyles.render(canvas,25,scene,bp,window.__BLUEPRINT.archetype.palette,style,timeline);
      return canvas.toDataURL();
    };
    return {coffee:draw('cup'),network:draw('server'),before:draw('shoe'),cutaway:draw('shoe','VS-01',0),
      quiet:draw('document','SHADER-10',100,0),loud:draw('document','SHADER-10',100,1)};
  });
  assert.notEqual(result.coffee,result.network);
  assert.notEqual(result.before,result.cutaway);
  assert.notEqual(result.quiet,result.loud);
});

test('pose interpolation respects source time, contain letterboxing, and detection gaps',()=>{
  const head=x=>({box:[x,.2,.1,.1]});
  const tracking={sourceFps:10,frames:[{time:0,head:head(.1),hands:[]},{time:.1,head:head(.3),hands:[]},{time:.2,head:null,hands:[]}]};
  assert.ok(Math.abs(sampleAt(tracking,.05).head.box[0]-.2)<1e-9);
  assert.equal(sampleAt(tracking,.2).head,null);
  assert.equal(sampleAt(tracking,1).head,null);
  assert.equal(sampleAt(tracking,-.01).head,null);
  const rect=contentRect({left:0,top:0,width:100,height:100},200,100);
  assert.deepEqual(rect,{left:0,top:25,width:100,height:50});
});

test('unavailable WebGL uses visible particles and a hidden illustration fails QA', {timeout:180000}, async t=>{
  const page=await fixture(t,'9:16');
  const fallback=await page.evaluate(async()=>{
    await window.seekToFrame(25);
    const original=HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext=function(type,...args){
      return type==='webgl' ? null : original.call(this,type,...args);
    };
    return StudioVisualStyles.render(document.getElementById('offline-canvas'),25,window.__TIMELINE.scenes[0],
      window.__BLUEPRINT.scenes[0],window.__BLUEPRINT.archetype.palette,'SHADER-10',window.__TIMELINE);
  });
  assert.equal(fallback.backend,'canvas-particles');
  assert.ok(fallback.primitives>=95);
  await page.locator('#offline-canvas').evaluate(canvas=>{canvas.style.visibility='hidden';});
  const hidden=await inspectFrame(page,25,60);
  assert.ok(hidden.issues.includes('Style illustration is missing'));
});
