const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {launchBrowser} = require('../scripts/render_runtime');

test('kinetic words reserve wrapped slots and reveal only at their ASR onset', async t => {
  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent('<style>#caption-dock {display:flex;flex-wrap:wrap;width:180px;gap:5px} .cap-word {font: 24px serif}</style><footer id="caption-dock"></footer>');
  await page.addScriptTag({path:'scripts/scene_runtime.js'});
  const estimatedActive = await page.evaluate(() => {
    const words=[{word:'Tunggu', id:'w', startFrame:0,endFrame:20}];
    StudioSceneRuntime.renderCaption({captionTiming:'estimated',endFrame:20,
      captionChunks:[{startFrame:0,endFrame:20,words}]},5);
    return document.querySelector('.cap-word').classList.contains('active');
  });
  assert.equal(estimatedActive,false);
  const positions = await page.evaluate(() => {
    const scene = {captionTiming:'asr',captionReveal:'word',endFrame:40,captionChunks:[{
      startFrame:9,endFrame:28,words:['Buka','ruang','tangan','pembicara'].map((word,i) => (
        {id:String(i),word,startFrame:9+i*4,endFrame:13+i*4,timestampOrigin:'estimated'}))
    }]};
    const options = StudioSceneRuntime.captionOptions(scene,9,null);
    return [9,13,17,21,9,31].map(frame => {
      StudioSceneRuntime.renderCaption(scene,frame,false,undefined,{...options,entrance:'fade'});
      return [...document.querySelectorAll('.cap-word')].map(el => [el.offsetLeft,el.offsetTop,
        el.style.visibility!=='hidden',el.dataset.timing]);
    });
  });
  assert.deepEqual(positions[0],positions[4]);
  assert.deepEqual(positions[3],positions[5]);
  assert.ok(positions[0][3][1]>positions[0][0][1]);
  for (let i=0;i<4;i++) {
    assert.deepEqual(positions[i].map(v => v.slice(0,2)),positions[0].map(v => v.slice(0,2)));
    assert.equal(positions[i].filter(v => v[2]).length,i+1);
    assert.ok(positions[i].every(v => v[3]==='estimated'));
  }
});

test('speaker gradient preserves the ink of the solid italic glyph at both review sizes', async t => {
  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());
  const css = fs.readFileSync('scripts/talking_head_composition.css','utf8');
  const font = fs.readFileSync('scripts/studio_fonts/InstrumentSerif.ttf').toString('base64');
  for (const [width,height] of [[540,960],[1080,1920],[960,540],[1920,1080]]) {
    const page = await browser.newPage({viewport:{width,height}});
    await page.setContent(`<style>${css}
      @font-face {font-family:'TH Instrument';src:url(data:font/ttf;base64,${font})}
      body {margin:0;background:black} #caption-dock {display:flex;position:absolute;top:20px}
      body[data-th-mode] .cap-word.phrase-accent {background-image:linear-gradient(white,white);filter:none}
      </style><body data-th-mode="speaker" style="--th-caption-size:${width>1000?48:32}px;--th-safe-left:24px;--th-safe-right:24px">
      <footer id="caption-dock"><span class="cap-word phrase-accent">AI?</span>
      <span class="cap-word phrase-accent">gƒj?</span></footer>`);
    await page.evaluate(() => document.fonts.ready);
    const clip = {x:0,y:0,width,height:170};
    const gradient = await page.screenshot({clip});
    await page.locator('.phrase-accent').evaluateAll(words => words.forEach(w => {
      w.style.color='white'; w.style.background='none';
    }));
    const solid = await page.screenshot({clip});
    const missing = await page.evaluate(async data => {
      async function pixels(encoded) {
        const im = new Image(); im.src='data:image/png;base64,'+encoded; await im.decode();
        const c=document.createElement('canvas'); c.width=im.width;c.height=im.height;
        const ctx=c.getContext('2d');ctx.drawImage(im,0,0);return ctx.getImageData(0,0,c.width,c.height).data;
      }
      const [a,b]=await Promise.all(data.map(pixels));let lost=0, ink=0;
      for(let i=0;i<a.length;i+=4) if(b[i]>128){ink++;if(a[i]<32)lost++;}
      return {ink,lost};
    },[gradient,solid].map(b=>b.toString('base64')));
    assert.ok(missing.ink>100);
    assert.equal(missing.lost,0,JSON.stringify({width,...missing}));
    await page.close();
  }
});

test('a pinned target retains one track through reverse seeks, collision and offscreen states', () => {
  require('../scripts/tracking_runtime');
  const {placeGesture} = require('../scripts/talking_head_composition');
  const timeline={fps:60,safeZones:{width:1080,height:1920,left:80,right:80,top:160,bottom:380},
    sourceVideo:{width:540,height:960},tracking:{sourceFps:60,frames:[]}};
  for(let f=0;f<10;f++) timeline.tracking.frames.push({time:f/60,head:null,hands:[
    {id:'Left',palm:[.30,.55],indexTip:[.3,.48]}]});
  const binding={target:'pin',pinnedAnchor:[.30,.48],triggerFrame:2,endFrame:9,
    event:{hands:['Left'],anchor:'indexTip'},offset:[0,-.10]};
  const placements=placeGesture(timeline,{camera:[]},binding,120,60);
  assert.equal(placements.size,7);
  assert.deepEqual(placements.get(8),placements.get(2));
  assert.equal(placeGesture(timeline,{camera:[]},{...binding,pinnedAnchor:[2,.48]},120,60).size,0);
  for(const sample of timeline.tracking.frames) sample.head={box:[.05,.06,.70,.65]};
  assert.equal(placeGesture(timeline,{camera:[]},{...binding},120,60).size,0);
});

test('directional graphics are suppressed when only a mirrored placement would fit', () => {
  const {placeGesture} = require('../scripts/talking_head_composition');
  const head = {box:[.55,.35,.19,.10], center:[.645,.40], crown:[.645,.33]};
  const timeline = {fps:60, safeZones:{width:1080,height:1920,left:80,right:80,top:160,bottom:380},
    sourceVideo:{width:1080,height:1920},tracking:{backend:'mediapipe',sourceFps:60,
      frames:[0,1,2,3,4].map(f => ({time:f/60,head,hands:[{id:'Right',indexTip:[.45,.39],palm:[.44,.43]}]}))}};
  const binding = {target:'pin',pinnedAnchor:[.45,.39],triggerFrame:1,endFrame:4,
    event:{hands:['Right'],anchor:'indexTip'},offset:[.18,0]};
  assert.equal(placeGesture(timeline,{camera:[]},binding,170,70).size,3);
  assert.equal(placeGesture(timeline,{camera:[]},{...binding,requireDirection:true},170,70).size,0);
});

test('a low portrait keeps captions above the head and below the gesture graphic', () => {
  const {captionLane, placeGesture} = require('../scripts/talking_head_composition');
  const head = {box:[.40,.62,.19,.07]};
  const hand = {id:'Right',indexTip:[.76,.42],palm:[.76,.47]};
  const timeline = {fps:60, safeZones:{width:1080,height:1920,left:80,right:80,top:160,bottom:380},
    sourceVideo:{width:1080,height:1920},tracking:{backend:'mediapipe',sourceFps:60,
      frames:Array.from({length:12},(_,f) => ({time:f/60,head,hands:[hand]}))}};
  const shot = {startFrame:0,endFrame:12};
  const binding = {cueId:'point',target:'pin',pinnedAnchor:hand.indexTip,triggerFrame:2,endFrame:10,
    event:{hands:['Right'],anchor:'indexTip'},offset:[0,-.29],requireDirection:true,enabled:true};
  const plan = {camera:[],broll:[],productionStyle:'TH-05',gestureBindings:[binding],
    cues:[{id:'point',assetId:'diagram',enabled:true,startFrame:2,endFrame:10,handWidth:.44}],
    assets:{diagram:{template:'drawing',viewBox:[480,190]}}};
  const chartHeight = 920*.44*190/480;
  const chart = placeGesture(timeline,plan,binding,920*.44,chartHeight);
  assert.equal(chart.size,8);
  const lane = captionLane(timeline,plan,shot,278);
  assert.ok(lane > chart.get(2)[1]+chartHeight);
  assert.ok(lane+278 < .58*1920);
  assert.equal(captionLane(timeline,{...plan,productionStyle:undefined},{...shot},278),null);
});

test('consensus reading changes mode per page and retains estimated timing metadata', async t => {
  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent('<footer id="caption-dock"></footer>');
  await page.addScriptTag({path:'scripts/scene_runtime.js'});
  const pages = await page.evaluate(() => {
    const chunks = [[0,'perkiraan'],[18,'tanpa bukti']].map(([start,text],i) => ({startFrame:start,endFrame:start+18,
      words:[{id:String(i),word:text,startFrame:start,endFrame:start+18,timestampOrigin:'estimated',
        timingEvidence:i ? 'asr-estimate' : 'cross-model-acoustic-estimate'}]}));
    const scene = {captionTiming:'supplied',captionReveal:'auto',endFrame:36,captionChunks:chunks};
    return [7,20,7].map(frame => {
      const opts = StudioSceneRuntime.captionOptions(scene,frame,null,30);
      StudioSceneRuntime.renderCaption(scene,frame,false,[],{...opts,fps:30});
      return [opts.reveal,document.querySelector('.cap-word').dataset.timing ?? null];
    });
  });
  assert.deepEqual(pages,[['word','cross-model-acoustic-estimate'],['phrase',null],['word','cross-model-acoustic-estimate']]);
});

test('display hierarchy fits at review sizes and keeps future words in stable slots', async t => {
  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());
  const css = fs.readFileSync('scripts/talking_head_composition.css','utf8');
  const fontCss = [['TH Archivo','ArchivoBlack'],['TH Instrument','InstrumentSerif'],['TH Barlow','BarlowCondensed']]
    .map(([family,file])=>`@font-face{font-family:'${family}';src:url(data:font/ttf;base64,${fs.readFileSync('scripts/studio_fonts/'+file+'.ttf').toString('base64')})}`).join('\n');
  for (const [width,height] of [[540,960],[1080,1920],[960,540]]) {
    const page = await browser.newPage({viewport:{width,height}});
    await page.setContent(`<style>${css.replace(/^@font-face.*$/gm,'')}${fontCss} body{margin:0} #caption-dock{display:flex;flex-wrap:wrap;position:absolute;bottom:90px}</style>
      <video id="source-video"></video><footer id="caption-dock"></footer>` +
      ['th-title','th-depth-line','th-background','th-gesture-line','th-layer-background','th-layer-behind-subject','th-layer-front']
        .map(id=>`<div id="${id}"></div>`).join(''));
    for (const name of ['scene_runtime','tracking_runtime','talking_head_composition']) await page.addScriptTag({path:`scripts/${name}.js`});
    const result = await page.evaluate(async () => {
      await Promise.all(['TH Archivo','TH Instrument','TH Barlow'].map(f=>document.fonts.load(`40px "${f}"`)));
      const chunks = [['Satu','arah.'],['Bagaimana','menciptakan','potongan','menarik?']].map((text,i)=>({startFrame:i*40,endFrame:(i+1)*40,
        words:text.map((w,n)=>({id:`${i}-${n}`,word:w,startFrame:i*40+n*6,endFrame:i*40+(n+1)*6,timestampOrigin:'supplied'}))}));
      const scene={startFrame:0,endFrame:80,captionTiming:'supplied',captionChunks:chunks};
      const treatments=['arah','potongan'].map((accent,i)=>({startFrame:i*40,endFrame:(i+1)*40,captionDesign:'display',effectiveMode:'speaker',
        captionAccent:accent,captionLayout:'headline',captionReveal:'word'}));
      const plan={treatments,broll:[],camera:[],cues:[]};
      const timeline={scenes:[scene],fps:60,totalFrames:80,sourceVideo:{width:540,height:960},talkingHead:{shotPlan:plan},
        safeZones:{width:innerWidth,height:innerHeight,left:innerWidth*.1,right:innerWidth*.1,top:40,bottom:90}};
      const frames=[];
      for (const f of [0,6,30,40,58,6]) {
        StudioSceneRuntime.renderCaption(scene,f,false,[],StudioSceneRuntime.captionOptions(scene,f,plan));
        await StudioTalkingHeadComposition.update(timeline,f);
        const d=document.querySelector('#caption-dock');
        frames.push({headline:d.hasAttribute('data-headline'),display:d.hasAttribute('data-display'),slot:d.offsetHeight,base:parseFloat(getComputedStyle(d).fontSize),
          widths:[d.scrollWidth,d.clientWidth],slots:[...d.children].map(w=>[w.offsetLeft,w.offsetTop]),
          ratio:parseFloat(getComputedStyle(d.querySelector('.phrase-accent')).fontSize)/parseFloat(getComputedStyle(d.firstChild).fontSize),
          visible:[...d.children].filter(w=>w.style.visibility!=='hidden').length});
      }
      return frames;
    });
    assert.equal(result[0].display,true);
    assert.equal(result[0].headline,true,JSON.stringify({width,height,result}));
    assert.ok(result[0].ratio>1.48);
    assert.deepEqual(result[0].slots,result[2].slots);
    assert.deepEqual(result[1],result[5]);
    assert.deepEqual(result.slice(0,2).map(v=>v.visible),[1,2]);
    assert.equal(result[3].headline,false);
    assert.ok(result.every(v=>v.widths[0]<=v.widths[1]+1 && v.slot <= v.base*4.5));
    assert.equal(result[1].slot,result[4].slot);
    await page.close();
  }
});
