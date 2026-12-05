const assert = require('node:assert/strict');
const test = require('node:test');
const rig = require('../scripts/authored_character_rig.js');

const identity = {
  version: 1, style: 'cutout', build: 'lithe', hair: 'knot', outfit: 'satchel',
  palette: { skin: '#bc8059', shade: '#744937', hair: '#272927', cloth: '#e9794e',
    trim: '#ffe490', leg: '#324153', ink: '#22242e' },
};
const actor = rig.create(identity);
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

test('authored rig rejects unsupported fields, versions, palette and pose data', () => {
  assert.throws(() => rig.create({ ...identity, style: 'missing' }), /style/);
  assert.throws(() => rig.create({ ...identity, version: 2 }), /version/);
  assert.throws(() => rig.create({ ...identity, mystery: true }), /fields/);
  assert.throws(() => rig.create({ ...identity, palette: { ...identity.palette, skin: 'red' } }), /palette.skin/);
  const pose = rig.stand(actor, 100, 210);
  assert.throws(() => rig.solve(actor, { ...pose, z: 1 }), /pose fields/);
  assert.throws(() => rig.solve(actor, { ...pose, gaze: [Infinity, 200] }), /gaze/);
  assert.throws(() => rig.solve(actor, { ...pose, hands: [null, { at: [10, 3], angle: 0 }] }), /hand/);
  assert.throws(() => rig.track([[3, 0], [3, 5]]), /time/);
  assert.throws(() => rig.track([[1, [0, 1]], [3, [1]]]), /value/);
});

test('walk, brake and backward seek preserve the support sole and segment length', () => {
  for (const [from, to] of [[85, 222], [222, 85], [150, 153]]) {
    const scene = { from, to, ground: 310, scale: 1.42 };
    const sample = f => {
      const walk = rig.walk(actor, scene, f / 240);
      return { ...walk, bones: rig.solve(actor, walk.pose) };
    };
    const poses = Array.from({ length: 241 }, (_, f) => sample(f));
    for (let f = 0; f < poses.length; f++) {
      const frame = poses[f];
      for (const [i, leg] of frame.bones.legs.entries()) {
        assert.ok(Math.abs(distance(leg.origin, leg.joint) / scene.scale - 30) < 1e-8);
        assert.ok(Math.abs(distance(leg.joint, leg.end) / scene.scale - 29) < 1e-8);
        if (!frame.planted[i]) continue;
        assert.ok(Math.abs(leg.sole[1] - scene.ground) <= .2, 'support leg can reach ground at ' + f);
        if (f > 0 && poses[f - 1].planted[i]) {
          assert.ok(distance(leg.sole, poses[f - 1].bones.legs[i].sole) <= .2, 'support sole held at ' + f);
        }
      }
    }
    assert.deepEqual(poses[0].bones.legs.map(leg => leg.sole), rig.stand(actor, from, 310, 1.42).feet);
    assert.deepEqual(poses[240].bones.legs.map(leg => leg.sole), rig.stand(actor, to, 310, 1.42).feet);
    assert.deepEqual(sample(73), poses[73]);
  }
});

test('reach, hold and release solve around the palm and keep a measurable unreachable gap', () => {
  const pose = rig.stand(actor, 120, 340);
  const point = [151, 244];
  const reach = rig.track([[0, [127, 280]], [22, point], [38, point], [64, [129, 268]]]);
  for (let f = 0; f <= 64; f++) {
    const arm = rig.solve(actor, { ...pose, hands: [null, { at: reach(f), angle: -.7, gesture: 'pinch' }] }).arms[1];
    assert.ok(Math.abs(distance(arm.origin, arm.joint) - 23) < 1e-8);
    assert.ok(Math.abs(distance(arm.joint, arm.end) - 22) < 1e-8);
    if (f >= 22 && f <= 38) assert.ok(distance(arm.palm, point) <= .2);
  }
  const arm = rig.solve(actor, { ...pose, hands: [null, { at: [200, 244], angle: -.7, gesture: 'palm' }] }).arms[1];
  assert.ok(arm.gap > 10);
  assert.ok(distance(arm.joint, arm.end) <= 22 + 1e-8);
});

test('retiming samples the same keyed pose at quarter and endpoint without accumulating state', () => {
  const tilt = rig.track([[0, .16], [60, -.13, 'linear'], [119, 0, 'out']]);
  assert.equal(rig.sceneTime(230, { startFrame: 840, endFrame: 1260 }, 420), 230);
  assert.equal(rig.sceneTime(239, { startFrame: 270, endFrame: 510 }, 120), 119);
  assert.equal(tilt(rig.sceneTime(67, { startFrame: 270, endFrame: 539 }, 120)), tilt(119 / 4));
  assert.deepEqual(rig.expression('neutral', 'surprised', 0), rig.expression('neutral'));
  assert.deepEqual(rig.expression('neutral', 'surprised', 1), rig.expression('surprised'));
  assert.equal(rig.blink(120, 120), 1);
  assert.equal(rig.blink(100, 120), 0);
});

test('running alternates fixed world contacts and flight; seat descent keeps planted soles', () => {
  for (const build of ['lithe','broad','round']) for (const direction of [-1,1]) {
    const rigged = rig.create({...identity,build});
    const scene = {x:160,ground:320,scale:1.3,direction};
    let previous, airborne = 0;
    for (let frame=-60;frame<=120;frame++) {
      const sample = rig.run(rigged,scene,frame/60);
      const {legs} = rig.solve(rigged,sample.pose);
      if (sample.planted.every(x=>!x)) {
        airborne++;
        if (legs.every(l=>l.sole[1]<319.99)) assert.ok(legs.every(l=>l.gap<.001));
      }
      sample.planted.forEach((fixed,i)=>{
        if (fixed) {
          assert.ok(distance(legs[i].sole,sample.pose.feet[i])<.001);
          if (previous?.planted[i]) assert.ok(distance(legs[i].sole,previous.pose.feet[i])<.001);
        }
      });
      previous=sample;
    }
    assert.ok(airborne>30);
    const seat=[scene.x-direction*19,scene.ground-34];
    for (const t of [0,.33,.7,1,.7,.33,0]) {
      const {pose,seated}=rig.sit(rigged,{...scene,seat},t);
      assert.equal(seated,t===1);
      if (seated) assert.deepEqual(pose.root,seat);
      rig.solve(rigged,pose).legs.forEach((leg,i)=>assert.ok(distance(leg.sole,pose.feet[i])<.05));
    }
  }
});
