const test = require('node:test');
const assert = require('node:assert/strict');
const {cameraScaleAt} = require('../scripts/tracking_runtime');
test('planned camera holds outside emphasis and eases back to unity', () => {
  const move = {startFrame:42,endFrame:120,scale:1.04};
  for (const f of [0,41,42,119,120]) assert.equal(cameraScaleAt(move,f),1);
  assert.ok(cameraScaleAt(move,48)>1 && cameraScaleAt(move,48)<1.04);
  assert.equal(cameraScaleAt(move,76),1.04);
  assert.equal(cameraScaleAt(null,76),1);
});
