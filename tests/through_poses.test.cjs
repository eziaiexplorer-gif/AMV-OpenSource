const {test} = require('node:test');
const assert = require('node:assert/strict');

test('through poses retain velocity, hold both axes at contact and seek without history', async () => {
  const {throughPoses} = await import('../scripts/authored_pose_layers.mjs');
  const sample = throughPoses([[0,[0,9]],[1,[10,7]],[3,[20,5]],[4,[20,5]],[6,[15,9]]]);
  const before = sample(.999), after = sample(1.001);
  assert.ok(after[0]-before[0]>.01);
  assert.ok(Math.abs((after[0]-10)-(10-before[0]))<.0001);
  assert.deepEqual(sample(3.7),[20,5]);
  assert.deepEqual(sample(1),[10,7]);
  assert.deepEqual(sample(-3),[0,9]);
  assert.throws(()=>sample(NaN));
  assert.throws(()=>throughPoses([[1,0],[1,2]]));
  assert.throws(()=>throughPoses([[1,[1,3]],[2,[2]]]));
});
