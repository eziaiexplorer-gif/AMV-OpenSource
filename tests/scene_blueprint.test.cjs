const assert = require('node:assert/strict');
const test = require('node:test');
const { validateBlueprint } = require('../scripts/render_checks');

function fixture() {
  const plan = {version: 1, scenes: [{round: 2, style: 'BENTO-07'}]};
  const palette = {bgPrimary: '#111111', bgSecondary: '#222222', textPrimary: '#FFFFFF',
    accentHero: '#123456', accentContender: '#112233', accentWarning: '#FFFF00'};
  const scenes = [
    {round: 1, startFrame: 0, endFrame: 144, renderStyle: 'DOC-06', layoutMode: 'chrono-relief-documentary',
      renderTreatment: 'documentary-map', palette, visualPlan: {style: 'DOC-06'}},
    {round: 2, startFrame: 144, endFrame: 300, renderStyle: 'BENTO-07', layoutMode: 'tilted-bento-grid',
      renderTreatment: 'bar-chart', palette, visualPlan: {style: 'BENTO-07'},
      detectedMetrics: [{value: 24, baseValue: 24, unit: 'unit'}, {value: 42, baseValue: 42, unit: 'unit'}]},
  ];
  const timeline = {stylePreset: 'DOC-06', scenePlan: plan, scenes: scenes.map(({round, startFrame, endFrame, visualPlan}) =>
    ({round, startFrame, endFrame, visualPlan}))};
  return {timeline, blueprint: {archetype: {id: 'DOC-06'}, scenes}};
}

test('scene blueprint accepts canonical generated data regardless of JSON key order', () => {
  const {timeline, blueprint} = fixture();
  const reordered = {scenes: blueprint.scenes, archetype: blueprint.archetype};
  assert.doesNotThrow(() => validateBlueprint(timeline, blueprint, reordered));
});

test('scene blueprint rejects stale, incomplete or incorrectly timed plans', () => {
  const {timeline, blueprint} = fixture();
  const stale = structuredClone(blueprint);
  stale.scenes[1].renderTreatment = 'feature-grid';
  assert.throws(() => validateBlueprint(timeline, blueprint, stale), /stale visual blueprint/i);
  assert.throws(() => validateBlueprint(timeline, blueprint, null), /visual blueprint/i);
  const withUnknownField = structuredClone(timeline);
  withUnknownField.scenePlan.scenes[0].focus = 'unsupported';
  assert.throws(() => validateBlueprint(withUnknownField, blueprint, blueprint), /invalid.*scene plan/i);
  const offByOne = structuredClone(blueprint);
  offByOne.scenes[1].startFrame++;
  assert.throws(() => validateBlueprint(timeline, offByOne, offByOne), /round 2.*timing/i);
  const wrongStyle = structuredClone(blueprint);
  wrongStyle.scenes[1].renderStyle = 'DOC-06';
  assert.throws(() => validateBlueprint(timeline, wrongStyle, wrongStyle), /round 2.*style/i);
});

test('hand-authored HTML without a blueprint retains the legacy path', () => {
  assert.doesNotThrow(() => validateBlueprint({scenes: []}, null, null));
  assert.doesNotThrow(() => validateBlueprint({scenes: []}, null, {}));
});

test('directed blueprint rejects a beat placed at the wrong caption word', () => {
  const {timeline, blueprint} = fixture();
  timeline.scenePlan = {version: 2, scenes: [
    {round: 1, style: 'DOC-06', intent: 'route', beats: ['farm','harbor'], title: 'Coffee route'},
    {round: 2, style: 'BENTO-07', intent: 'compare', beats: ['Before','After']},
  ]};
  timeline.scenes[0].wordTokens = [
    {word: 'farm', startFrame: 3}, {word: 'and', startFrame: 10}, {word: 'harbor.', startFrame: 12},
  ];
  const [route, chart] = blueprint.scenes;
  timeline.scenes[0].hookText = 'Coffee route';
  timeline.scenes[0].uiCardText = '';
  route.renderTreatment = 'spoken-route';
  route.renderDesign = {intent: 'route', beats: [{label: 'farm', frame: 3}, {label: 'harbor', frame: 12}]};
  chart.renderTreatment = 'feature-grid';
  assert.doesNotThrow(() => validateBlueprint(timeline, blueprint, blueprint));
  timeline.scenes[0].hookText = 'Wrong title';
  assert.throws(() => validateBlueprint(timeline, blueprint, blueprint), /stale title.*round 1/);
  timeline.scenes[0].hookText = 'Coffee route';
  route.renderDesign.beats[0].frame = 10;
  assert.throws(() => validateBlueprint(timeline, blueprint, blueprint), /invalid spoken beats.*round 1/);
});
