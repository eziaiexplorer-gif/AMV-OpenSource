'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const Rig = require('../scripts/authored_art_rig');
const { launchBrowser, serveScene } = require('../scripts/render_runtime');

const repository = path.join(__dirname, '..');
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

function geometry() {
  return {
    version: 1, head: [0, -60],
    arms: [
      { pivot: [-14, -46], lengths: [24, 32], anchor: [10, 2], bend: 1 },
      { pivot: [19, -44], lengths: [27, 22], anchor: [7, 1], bend: -1 },
    ],
    legs: [
      { pivot: [-8, 0], lengths: [36, 32], anchor: [2, 4], bend: 1 },
      { pivot: [8, -1], lengths: [33, 35], anchor: [1, 4], bend: 1 },
    ],
  };
}

function pose() {
  return {
    root: [100, 120],
    hands: [{ at: [75, 99], angle: .6 }, { at: [141, 81], angle: -.7 }],
    feet: [{ at: [85, 184] }, { at: [129, 183] }],
  };
}

test('custom spec requires local pivots, physical lengths and explicit limb targets', () => {
  const spec = geometry(), state = pose();
  assert.throws(() => Rig.create({ ...spec, hair: 'knot' }), /geometry/);
  assert.throws(() => Rig.create({ ...spec, version: 2 }), /version/);
  assert.throws(() => Rig.create({ ...spec, head: [Infinity, 4] }), /head pivot/);
  const invalid = geometry();
  invalid.arms[1].lengths[0] = -3;
  assert.throws(() => Rig.create(invalid), /lengths/);
  assert.throws(() => Rig.create(geometry()).solve({ ...state, scale: 0 }), /scale/);
  assert.throws(() => Rig.create(geometry()).solve({ ...state, feet: [null, state.feet[0]] }), /targets/);
  assert.throws(() => Rig.create(geometry()).solve({ ...state, hands: [
    { at: [10, 20], bend: 0 }, state.hands[1],
  ] }), /target/);
  const rig = Rig.create(spec);
  const before = rig.solve(state);
  spec.head[0] += 80;
  spec.arms[0].lengths[0] *= 10;
  assert.deepEqual(rig.solve(state), before, 'validated dimensions are captured independently of caller changes');
});

test('custom pivots inherit the body and points outside reach keep both authored lengths', () => {
  const state = { ...pose(), scale: 1.6, lean: .3, tilt: -.21 };
  state.hands[1].at = [310, 44];
  const rig = Rig.create(geometry());
  const solved = rig.solve(state);
  const hand = solved.arms[1];
  assert.ok(Math.abs(distance(hand.origin, hand.joint) / state.scale - 27) < 1e-9);
  assert.ok(Math.abs(distance(hand.joint, hand.end) / state.scale - 22) < 1e-9);
  assert.ok(hand.gap > 30);
  assert.ok(Math.abs(distance(hand.anchor, hand.desired) - hand.gap) < 1e-9);
  assert.ok(Math.abs(distance(solved.head.origin, state.root) / state.scale - 60) < 1e-9);
  assert.equal(solved.head.angle, state.lean + state.tilt);
  const altered = geometry();
  altered.arms[1].anchor = [15, 6];
  altered.head = [7, -60];
  const changed = Rig.create(altered).solve(pose());
  const original = rig.solve(pose());
  assert.notDeepEqual(changed.head.origin, original.head.origin);
  assert.notDeepEqual(changed.arms[1].tip, original.arms[1].tip);
  assert.ok(distance(changed.arms[1].anchor, original.arms[1].anchor) < 1e-9);
});

test('world support and palm targets stay locked across a keyed torso move and reseek', () => {
  const rig = Rig.create(geometry());
  const root = Rig.track([[0, [98, 123]], [20, [104, 126]], [48, [112, 126]]]);
  const fixed = pose();
  fixed.hands[1].at = [153, 89];
  const samples = new Map();
  for (let frame = 0; frame <= 48; frame++) {
    const state = { ...fixed, root: root(frame), lean: frame / 480 };
    const solved = rig.solve(state);
    samples.set(frame, solved);
    for (const [i, leg] of solved.legs.entries()) {
      assert.ok(distance(leg.anchor, state.feet[i].at) < 1e-9);
    }
    assert.ok(distance(solved.arms[1].anchor, state.hands[1].at) < 1e-9);
  }
  const state = { ...fixed, root: root(17), lean: 17 / 480 };
  assert.deepEqual(rig.solve(state), samples.get(17));
});

test('authored CLI stages local art, keeps retimed raster and renders independent art and geometry mutations', { timeout: 90000 }, async t => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'amv-art-rig-'));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const art = path.join(tmp, 'artwork');
  const assets = path.join(art, 'assets');
  fs.mkdirSync(assets, { recursive: true });
  fs.writeFileSync(path.join(tmp, 'script.txt'), 'RONDE 1: Two feet stay planted.');
  fs.writeFileSync(path.join(art, 'sound-plan.json'), '{"version":1,"mode":"silent","bedDb":null,"events":[]}');
  const painter = original => `export const color = '${original ? '#c82c39' : '#1159aa'}';`;
  const artFile = path.join(assets, 'paint.js');
  fs.writeFileSync(artFile, painter(true));
  fs.writeFileSync(path.join(art, 'artwork.js'), `
    const R = window.StudioArtRig;
    const slide = R.track([[0, 92], [59, 112]]);
    let rig, color;
    window.StudioArtwork = {
      async mount({timeline}) {
        ({ color } = await import('./assets/paint.js'));
        rig = R.create(timeline.authoredMotion.world.characters.actor.rig);
      },
      paint({root, sceneFrame, scene}) {
        const pose = ${JSON.stringify(pose())};
        pose.root[0] = slide(R.sceneTime(sceneFrame, scene, 60));
        const b = rig.solve(pose);
        root.innerHTML = '<svg width="100%" height="100%" viewBox="0 0 360 640" data-motion-object="fixture">' +
          '<rect width="360" height="640" fill="#e2d7bd"/><g transform="translate(30 140) scale(2)">' +
          '<path d="M' + b.legs[0].origin.join(' ') + 'L' + b.legs[0].joint.join(' ') + 'L' + b.legs[0].end.join(' ') +
          '" fill="none" stroke="#332a2e" stroke-width="5"/>' +
          '<g transform="' + R.svgTransform(b.head) + '"><path fill="' + color +
          '" d="M-21,-16 Q1,-25 27,-14 L21,21 -15,16Z"/></g></g></svg>';
      },
    };
  `);
  const worldFile = path.join(art, 'world.json');
  const world = {
    version: 1, characters: { actor: { rig: geometry() } }, locations: { floor: {} },
    shots: [{ location: 'floor', actors: ['actor'], camera: [1, 1], focus: [.5, .5] }],
  };
  fs.writeFileSync(worldFile, JSON.stringify(world));

  function build(name, seconds) {
    const output = path.join(tmp, name);
    const result = spawnSync(process.env.AMV_TEST_PYTHON || 'python', ['scripts/author_motion.py',
      '--script-file', path.join(tmp, 'script.txt'), '--artwork', art, '--out-dir', output,
      '--round-seconds', String(seconds)], { cwd: repository, encoding: 'utf8' });
    assert.equal(result.status, 0, result.stderr || result.error?.message);
    assert.deepEqual(fs.readFileSync(path.join(output, 'artwork/assets/paint.js')), fs.readFileSync(artFile));
    assert.deepEqual(fs.readFileSync(path.join(output, 'artwork/world.json')), fs.readFileSync(worldFile));
    return path.join(output, 'index.html');
  }

  const normal = build('normal', 1);
  const retimed = build('retimed', 119 / 60);
  fs.writeFileSync(artFile, painter(false));
  const recolored = build('recolored', 1);
  fs.writeFileSync(artFile, painter(true));
  world.characters.actor.rig.head[0] += 18;
  fs.writeFileSync(worldFile, JSON.stringify(world));
  const reshaped = build('reshaped', 1);

  const browser = await launchBrowser(require('playwright'));
  t.after(() => browser.close());

  async function capture(html, frames) {
    const scene = await serveScene(html);
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: .4 });
    const origin = new URL(scene.url).origin;
    const errors = [];
    try {
      await page.route('**/*', route => {
        if (new URL(route.request().url()).origin === origin) return route.continue();
        errors.push('external resource: ' + route.request().url());
        return route.abort();
      });
      page.on('pageerror', error => errors.push(error.message));
      await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
      await page.goto(scene.url);
      assert.equal(await page.locator('#caption-dock').evaluate(el => el.parentElement.id), 'stage');
      const images = [];
      for (const frame of frames) {
        await page.evaluate(f => window.seekToFrame(f), frame);
        images.push(await page.screenshot());
      }
      assert.deepEqual(errors, []);
      return images;
    } finally {
      await page.close();
      await scene.close();
    }
  }

  const [first, later, again] = await capture(normal, [15, 50, 15]);
  assert.notDeepEqual(first, later);
  assert.deepEqual(first, again);
  assert.deepEqual(first, (await capture(retimed, [30]))[0]);
  assert.notDeepEqual(first, (await capture(recolored, [15]))[0], 'staged art color affects the raster');
  assert.notDeepEqual(first, (await capture(reshaped, [15]))[0], 'geometry affects the raster independently of art');
});
