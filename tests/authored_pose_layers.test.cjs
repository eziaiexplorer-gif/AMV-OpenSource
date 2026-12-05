'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
global.StudioArtRig=require('../scripts/authored_art_rig.js');
const motion=import('../scripts/authored_pose_layers.mjs');
const close=(a,b)=>assert.ok(Math.hypot(a[0]-b[0],a[1]-b[1])<.0001);

function figure(scale){
  const chain=(x,y)=>[[x,y],[x+4,y+18],[x+1,y+39],[x+4,y+45]].map(p=>p.map(v=>v*scale));
  return {root:[0,0],neck:[0,-40*scale],arms:[chain(-17,-28),chain(17,-28)],legs:[chain(-9,0),chain(9,0)]};
}
test('two independently sized actors recover authored elbows, soles and wrist layers',async()=>{
  const {createActor,mapPoint}=await motion;
  for(const size of [1,2.4]){
    const data=figure(size),{bind}=createActor(data);
    for(const [j,l] of bind.arms.entries()){
      close(l.joint,data.arms[j][1]);close(l.anchor,data.arms[j][3]);
      const moved={origin:[4,8],scale:2,angle:Math.PI/2};
      close(mapPoint([l.end[0]+5,l.end[1]],l.tip,moved),[4,18]);
    }
    close(bind.legs[1].anchor,data.legs[1][3]);
  }
});
test('an authored contact detaches at the same world point and survives a reverse seek',async()=>{
  const {propAnchor,compileTracks}=await motion;
  const tracks=compileTracks({hand:[[0,[0,0]],[1,[14,5]],[2,[0,0]]]});
  const sample=t=>propAnchor(t<=1,tracks.hand(t),[14,5],0);
  const middle=sample(.5);
  assert.deepEqual(sample(1).at,sample(1.1).at);
  assert.deepEqual(sample(2),{held:false,at:[14,5],angle:0});
  assert.deepEqual(sample(.5),middle);
  assert.deepEqual(sample(30/60),sample(60/120));
  assert.throws(()=>propAnchor(true,[NaN,0],[0,0],0),/Invalid prop/);
});
test('bind data validation and unreachable contact retain the existing IK contract',async()=>{
  const {createActor,anglesTarget}=await motion;
  const bad=figure(1);bad.arms[0][1]=[Infinity,3];assert.throws(()=>createActor(bad));
  const data=figure(1),actor=createActor(data),foot=data.legs.map(l=>({at:l[3]}));
  const target=anglesTarget(actor.spec.arms[0],data.root,0,1.2,-.7,.4);
  const result=actor.rig.solve({root:data.root,hands:[target,{at:[500,-500]}],feet:foot});
  close(result.arms[0].anchor,target.at);
  assert.ok(result.arms[1].gap>500);
  close(result.legs[0].anchor,foot[0].at);
});
test('the textured strip stays opaque through a bent joint and returns to its bind raster',async t=>{
  const {launchBrowser,serveScene}=require('../scripts/render_runtime');
  const path=require('node:path');
  const server=await serveScene(path.join(__dirname,'../scripts/authored_scene.html'));
  let browser;
  t.after(async()=>{
    try { await browser?.close(); }
    finally { await server.close(); }
  });
  browser=await launchBrowser(require('playwright'));
  const page=await browser.newPage();
  await page.goto(new URL('authored_pose_layers.mjs',server.url).href);
  const result=await page.evaluate(async()=>{
    const {fabricSurface}=await import('./authored_pose_layers.mjs');
    const atlas=document.createElement('canvas');atlas.width=24;atlas.height=80;
    const a=atlas.getContext('2d');a.fillStyle='#bf5841';a.fillRect(0,0,24,80);
    a.fillStyle='#295b53';a.fillRect(12,0,12,80);
    const fabric=fabricSurface(atlas,120,125),check=document.createElement('canvas');check.width=120;check.height=125;
    const c=check.getContext('2d',{willReadFrequently:true}),part={rect:[0,0,24,80],origin:[38,15]};
    const bind={upper:{origin:[50,15],angle:0,scale:1},lower:{origin:[50,55],angle:0,scale:1}};
    const bent={upper:bind.upper,lower:{origin:[50,55],angle:-.37,scale:1}};
    function draw(pose){
      fabric.clear();fabric.leg(part,bind,pose,55);c.clearRect(0,0,120,125);c.drawImage(fabric.canvas,0,0);
      const pixels=c.getImageData(0,0,120,125).data;
      let holes=0;
      for(let y=36;y<75;y++)if(pixels[(y*120+50)*4+3]<240)holes++;
      return {holes,url:check.toDataURL()};
    }
    const first=draw(bind), bend=draw(bent), again=draw(bind);
    return {holes:bend.holes,changed:first.url!==bend.url,restored:first.url===again.url};
  });
  assert.deepEqual(result,{holes:0,changed:true,restored:true});
});

test('authored leap holds each support, clears the chord and compresses outside flight',async()=>{
  const {sampleLeap}=await motion;
  const shot={from:[200,340],to:[460,300],height:84,prepare:12,takeoff:38,landing:94,settled:126};
  close(sampleLeap(shot,5).contact,shot.from);
  close(sampleLeap(shot,94).contact,shot.to);
  assert.ok(sampleLeap(shot,25).load>.9);
  assert.ok(sampleLeap(shot,109).load>.9);
  const apex=sampleLeap(shot,66);
  close(apex.contact,[330,236]);
  assert.equal(apex.planted,false);
  assert.equal(apex.load,0);
  assert.deepEqual(sampleLeap(shot,66),apex);
  close(sampleLeap({...shot,from:shot.to,to:shot.from},66).contact,apex.contact);
  assert.throws(()=>sampleLeap({...shot,landing:37},42),/leap/);
});
