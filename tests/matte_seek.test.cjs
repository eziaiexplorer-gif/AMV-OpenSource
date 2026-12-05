const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('matte seek waits for the requested decoded frame before composition', async () => {
  class Mask extends EventTarget {
    readyState = 4;
    duration = 3;
    time = 0;
    get currentTime() { return this.time; }
    set currentTime(value) {
      this.time = value;
      queueMicrotask(() => this.dispatchEvent(new Event('seeked')));
    }
    requestVideoFrameCallback(cb) {
      this.present = cb;
      return 1;
    }
    cancelVideoFrameCallback() { this.present = null; }
  }
  const source = new Mask(), mask = new Mask();
  const selector = { 'source-video': source, 'foreground-mask': mask };
  const context = {window: {}, document: {getElementById: id => selector[id]}, setTimeout, clearTimeout};
  vm.runInNewContext(fs.readFileSync('scripts/scene_runtime.js', 'utf8'), context);
  let complete = false;
  const timeline = {sourceVideo: {foregroundMask: 'mask.webm', fps: 60}};
  const pending = context.window.StudioSceneRuntime.prepareVideo(timeline,60,60).then(() => { complete = true; });
  const tick = () => new Promise(resolve => setImmediate(resolve));
  await tick();
  assert.equal(complete, false, 'seeked may fire while the compositor still holds stale alpha');
  mask.present(0,{mediaTime: .983});
  await tick();
  assert.equal(complete, false);
  mask.present(0,{mediaTime: 1});
  await pending;
  assert.equal(complete, true);
});

test('a bounded matte seeks on its local sample clock and rejects missing coverage', async () => {
  class Video extends EventTarget {
    readyState=4; duration=5; time=0;
    get currentTime() { return this.time; }
    set currentTime(t) { this.time=Math.round(t * 1e6) / 1e6; queueMicrotask(()=>this.dispatchEvent(new Event('seeked'))); }
  }
  const source=new Video(), mask=new Video();
  const elements={'source-video':source,'foreground-mask':mask};
  const plan={version:2,broll:[]};
  const window={StudioTalkingHeadComposition:{frameComposition:()=>({shot:{effectiveMode:'smart-roto-hook'},cues:[]})}};
  vm.runInNewContext(fs.readFileSync('scripts/scene_runtime.js','utf8'),{
    window,document:{getElementById:id=>elements[id]},setTimeout,clearTimeout});
  const info={sourceStartFrame:30,frames:6,fps:30};
  const timeline={sourceVideo:{foregroundMask:'interval.webm',foregroundMaskInfo:info},talkingHead:{shotPlan:plan}};
  const runtime=window.StudioSceneRuntime;
  for (const [frame,local] of [[67,3],[60,0],[71,5],[62,1]]) {
    await runtime.prepareVideo(timeline,frame,60);
    assert.ok(Math.abs(mask.currentTime-(local+.5)/30) < 1e-6);
    assert.equal(runtime.maskInSync(mask.currentTime,source.currentTime,info,1/60),true);
  }
  await assert.rejects(runtime.prepareVideo(timeline,72,60),/outside measured matte coverage/);
  // At 60 fps, the quarter-frame sampling offset hits 59.94 fps packet 250 exactly.
  Object.assign(info,{sourceStartFrame:80,frames:359,fps:60000/1001});
  for (const frame of [249,250,251,250]) {
    await runtime.prepareVideo(timeline,frame,60);
    assert.equal(runtime.maskInSync(mask.currentTime,source.currentTime,info,1/60),true);
    assert.equal(Math.floor(mask.currentTime*info.fps)+80, Math.floor((frame+.25)/60*info.fps+1e-6));
  }
});
