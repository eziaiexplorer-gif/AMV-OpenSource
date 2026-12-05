/* The production renderer and sound director use the same directional placement. */
const fs = require('node:fs');
require('./tracking_runtime');
const { placeGesture } = require('./talking_head_composition');

const { timeline, plan } = JSON.parse(fs.readFileSync(0, 'utf8'));
const stage = timeline.safeZones;
const available = stage.width - stage.left - stage.right;
const results = {};

for (const binding of plan.gestureBindings) {
  if (!binding.requireDirection || !binding.enabled) continue;
  const cue = plan.cues.find(item => item.id === binding.cueId);
  const asset = plan.assets[cue.assetId];
  if (!cue.handWidth || asset.template !== 'drawing') {
    results[cue.id] = false;
    continue;
  }
  const width = available*cue.handWidth;
  const height = width*asset.viewBox[1]/asset.viewBox[0];
  const path = placeGesture(timeline, plan, binding, width, height);
  results[cue.id] = Boolean(path?.size);
}
process.stdout.write(JSON.stringify(results));
