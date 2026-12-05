const assert = require('node:assert/strict');
const test = require('node:test');
const {inspectFrame, validateTimeline} = require('../scripts/render_checks');
const {inspectDesign, validateOverrides} = require('../scripts/design_gate');
const {launchBrowser} = require('../scripts/render_runtime');

const zone = {width:360,height:640,top:30,bottom:45,left:20,right:20};
const word = {word:'ingat',startFrame:1,endFrame:12};
const timeline = {fps:60,totalFrames:60,durationSeconds:1,safeZones:zone,scenes:[{
  startFrame:0,endFrame:60,wordTokens:[word],captionChunks:[{startFrame:1,endFrame:12,words:[word]}],
}]};

test('timeline rejects invalid safe geometry and edited-clock caption data', () => {
  validateTimeline(timeline);
  assert.throws(() => validateTimeline({...timeline,safeZones:{...zone,left:250,right:120}}), /Invalid stage safe area/);
  assert.throws(() => validateTimeline({...timeline,scenes:[{...timeline.scenes[0],wordTokens:[{...word,endFrame:61}]}]}), /outside its scene/);
});

test('scope an exact overlap to its authored frame range and retain independent problems', () => {
  const layer = {id:'echo',rect:{left:30,right:170,top:35,bottom:75},size:34};
  const title = {...layer,id:'title',missingFont:'Custom Serif'};
  const overrides = [{rule:'overlap',targets:['echo','title'],startFrame:10,endFrame:21,reason:'An intentional match cut'}];
  const snapshot = {width:360,height:640,safe:zone,labels:[title,layer],pairs:[[title,layer]]};
  validateOverrides(overrides, 60);
  assert.throws(() => validateOverrides([{...overrides[0],endFrame:61}],60), /bounded frame range/);
  assert.throws(() => validateOverrides([{...overrides[0],rule:'caption-face'}],60), /allowed rule/);
  assert.deepEqual(inspectDesign(snapshot,10,overrides).appliedOverrides,overrides);
  assert.deepEqual(inspectDesign(snapshot,20,overrides).hardFails,['Required font not used: title (Custom Serif)']);
  assert.ok(inspectDesign(snapshot,21,overrides).hardFails.includes('Text blocks overlap: title / echo'));
});

test('browser measures clipped text, actual caption ink, font fallback and safe areas in both orientations', {timeout:30000}, async t => {
  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());
  const page = await browser.newPage({viewport:{width:360,height:640}});
  await page.setContent(`<style>
    body { margin:0; font:24px Arial; }
    div { position:absolute; }
    #clip { left:25px; top:90px; width:50px; height:19px; overflow:hidden; }
    #ink { width:180px; }
    #scroll { left:25px; top:180px; width:48px; height:35px; white-space:nowrap; overflow:hidden; }
    #fallback { left:25px; top:245px; font-family:"Missing Display", Arial; }
    #caption-dock { left:40px; top:345px; width:210px; }
    #thumbnail { right:24px; top:310px; font-size:12px; }
    #bleed { left:440px; top:30px; }
  </style>
  <div id="clip" data-design-clip><div id="ink" data-motion-label>Visible ink clipped by its parent</div></div>
  <div id="scroll" data-motion-label>Overflow of one unbroken line</div>
  <div id="fallback" data-motion-label data-design-font="Missing Display">Typeface</div>
  <div id="caption-dock"><span class="cap-word">Caption ink</span></div>
  <div id="thumbnail" data-motion-label>tiny</div>
  <div id="bleed" data-motion-label>landscape</div>`);
  await page.evaluate(safe => {
    window.seekToFrame = async () => {};
    window.__TIMELINE = {scenes:[],safeZones:safe};
    window.__trackingDiagnostics = {headBounds:{left:65,top:346,right:140,bottom:373}};
  }, zone);
  const portrait = await inspectFrame(page, 10, 60);
  for (const wanted of ['Text clipped: ink','Text clipped: scroll','Required font not used: fallback (Missing Display)',
                         'Caption text covers tracked face','Text too small: thumbnail','Text outside viewport: bleed']) {
    assert.ok(portrait.issues.includes(wanted), JSON.stringify(portrait.issues));
  }
  await page.setViewportSize({width:640,height:360});
  await page.evaluate(() => {
    document.getElementById('caption-dock').style.top = '285px';
    window.__trackingDiagnostics.headBounds = {left:190,top:286,right:230,bottom:310};
    document.getElementById('fallback').removeAttribute('data-design-font');
    document.getElementById('fallback').style.fontFamily = 'Arial';
  });
  const landscape = await inspectFrame(page,10,60);
  assert.ok(!landscape.issues.some(issue => /tracked face|outside viewport: bleed|font not used/.test(issue)));
  assert.ok(landscape.issues.includes('Text clipped: ink'));
});
