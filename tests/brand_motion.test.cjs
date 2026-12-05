'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');
const {validateBrief, format, createScene, readLockupAsset} = require('../scripts/brand_motion');
const {launchBrowser} = require('../scripts/render_runtime');
const relay = require('../examples/showcase/brand/relay.json');
const prism = require('../examples/showcase/brand/relay-prism.json');

test('both authored briefs share the same contract; timing and paths are validated',()=>{
  for(const b of [relay,prism]) assert.doesNotThrow(()=>validateBrief(b));
  assert.deepEqual(format(relay,{width:'960',fps:'30',frame:'25'}),{width:960,height:540,totalFrames:360,fps:30,frame:25});
  assert.throws(()=>format(relay,{frame:720}),/outside timeline/);
  const bad=structuredClone(prism); bad.parts[0].from='M 0 0 L 1 1 Z';
  assert.throws(()=>validateBrief(bad),/topology/);
  const late=structuredClone(relay); late.score.notes[0][0]=24;
  assert.throws(()=>validateBrief(late),/score event/);
});

test('late-arriving parts reach identical final paths and a nonsequential seek is exact',async()=>{
  const brief=structuredClone(relay);
  brief.scenes=[{at:0,kind:'lockup',chapter:'Test'}];
  brief.parts=Array.from({length:20},(_,i)=>{
    const x=i*10;
    return {path:`M ${x} 0 L ${x+8} 0 L ${x+8} 75 L ${x} 75 Z`,
      from:`M ${x} 0 L ${x+1} 0 L ${x+1} 4 L ${x} 4 Z`,travel:[55,36,12]};
  });
  const f=format(brief,{width:320,fps:30}), browser=await launchBrowser(require('playwright'));
  try {
    const scene=await createScene(browser,brief,f);
    const end=await scene(120,true);
    assert.notDeepEqual(await scene(3,true),end);
    assert.deepEqual(await scene(120,true),end);
    for(const part of brief.parts) {delete part.from;part.travel=[0,0,0];}
    const staticScene=await createScene(browser,brief,f);
    assert.deepEqual(end,await staticScene(120,true));
  } finally {await browser.close();}
});

function prismBrief() {
  return {
    ...structuredClone(relay),
    motion:{depth:27,type:'contrast'},
    parts:[{path:'M -100 -60 L 100 -60 L 55 60 L -40 60 Z',travel:[100,60,22]}],
    scenes:[
      {at:0,kind:'prism',stage:'ink',side:'right',chapter:'Material',lines:['Light','takes form'],caption:'Physical light',from:[.63,-.21,1],to:[0,0,0]},
      {at:2,kind:'register',stage:'paper',side:'left',chapter:'Registration',lines:['Edges','meet'],caption:'Cut from light'},
      {at:4,kind:'lockup',stage:'ink',chapter:'Lockup'},
    ],
  };
}

test('prism briefs require a bounded camera and extrudable source contours',()=>{
  const brief=prismBrief();
  assert.doesNotThrow(()=>validateBrief(brief));
  brief.scenes[0].from=[.1,2,0];
  assert.throws(()=>validateBrief(brief),/camera/);
  brief.scenes[0].from=[.1,0,0];
  brief.parts[0].path='M 0 0 L 100 50 L 200 100 Z';
  assert.throws(()=>validateBrief(brief),/polygon/);
});

test('the projected geometry responds to the authored camera and resolves to the same sharp mark',async()=>{
  const brief=prismBrief();
  const f=format(brief,{width:320,fps:30}), browser=await launchBrowser(require('playwright'));
  try {
    const scene=await createScene(browser,brief,f);
    const end=await scene(165,true);
    const opening=await scene(15,true);
    assert.notDeepEqual(await scene(75,true),opening);
    assert.deepEqual(await scene(15,true),opening);
    assert.deepEqual(await scene(180,true),end);
    brief.scenes[0].from=[-.93,.19,.3];
    const alternate=await createScene(browser,brief,f);
    assert.notDeepEqual(await alternate(15,true),opening);
    assert.deepEqual(await alternate(180,true),end);
  } finally {await browser.close();}
});

test('a supplied lockup is pinned, inert, and static starting at its first frame',async()=>{
  const brief=prismBrief(), work=fs.mkdtempSync(path.join(os.tmpdir(),'brand-motion-test-'));
  const filename=path.join(work,'mark.svg');
  const svg='<svg viewBox="0 0 80 40" xmlns="http://www.w3.org/2000/svg"><path d="M0 0H80V40H0Z"/></svg>';
  const digest=data=>createHash('sha256').update(data).digest('hex');
  const f=format(brief,{width:320,fps:30});
  let browser;
  try {
    brief.motion.lockupAsset=digest(svg);
    fs.writeFileSync(filename,svg+' ');
    assert.throws(()=>readLockupAsset(brief,filename),/digest/);
    const active=svg.replace('</svg>','<script>throw 1</script></svg>');
    brief.motion.lockupAsset=digest(active);
    fs.writeFileSync(filename,active);
    assert.throws(()=>readLockupAsset(brief,filename),/path-only/);
    brief.motion.lockupAsset=digest(svg);
    fs.writeFileSync(filename,svg);
    const asset=readLockupAsset(brief,filename);
    browser=await launchBrowser(require('playwright'));
    const scene=await createScene(browser,brief,f,asset);
    const first=await scene(120,true);
    assert.notDeepEqual(await scene(119,true),first);
    assert.deepEqual(await scene(239,true),first);
    const raw=spawnSync('ffmpeg',['-v','error','-i','pipe:0','-f','rawvideo','-pix_fmt','gray','-threads','1','pipe:1'],{input:first});
    assert.equal(raw.status,0,raw.stderr.toString());
    assert.equal(raw.stdout[90*320+160],0);
    assert.equal(raw.stdout[70*320+160],255);
  } finally {
    if(browser) await browser.close();
    fs.rmSync(work,{recursive:true,force:true});
  }
});
