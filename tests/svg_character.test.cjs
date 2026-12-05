const test = require('node:test');
const assert = require('node:assert/strict');
const THREE = require('three');

test('icon modelling keeps the negative spaces as independently editable volume', async () => {
  const { createIconGeometry } = await import('../scripts/authored_svg_volume.mjs');
  const model = {
    outline: [[-1,-1],[1,-1],[1,1],[-1,1]],
    inlays: [[[-.3,-.2],[.3,-.2],[.3,.2],[-.3,.2]]],
    gradient: { from: [0,1], to: [0,-1], stops: [[0,'#b1a7ff'],[.5,'#7a9dff'],[1,'#3941ff']] },
  };
  const icon = createIconGeometry(THREE, model, { width: 2, depth: .55, bevel: .08 });
  assert.equal(icon.inlays.length, 1);
  assert.ok(icon.faceZ > .25);
  assert.ok(icon.body.attributes.normal.count > 0);
  assert.equal(icon.body.attributes.position.count, icon.body.attributes.color.count);
  assert.notEqual(icon.body, icon.inlays[0].geometry);
  assert.throws(() => createIconGeometry(THREE, {...model, outline: []}, {width:2,depth:.55,bevel:.08}), /contour/i);
});

test('spatial rig reaches a target and holds world-space feet between steps', async () => {
  const { solveSpatialChain, samplePlantedFoot } = await import('../scripts/authored_pose_layers.mjs');
  const v = (...p) => new THREE.Vector3(...p);
  const target = v(.3,.6,.15);
  const { joint, tip } = solveSpatialChain(v(0,0,0), target, [.5,.45], v(0,0,1));
  assert.ok(tip.distanceTo(target) < 1e-8);
  assert.ok(Math.abs(joint.length() - .5) < 1e-8);
  assert.ok(Math.abs(joint.distanceTo(tip) - .45) < 1e-8);
  const step = {start: 8, land: 20, x: 1, z: .2, lift: .19};
  assert.deepEqual(samplePlantedFoot([0,.2], [step], 24), {x:1,z:.2,lift:0,pitch:0,planted:true});
  assert.ok(samplePlantedFoot([0,.2], [step], 14).lift > .18);
});
