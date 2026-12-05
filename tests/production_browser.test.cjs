const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');
const { serveScene, launchBrowser } = require('../scripts/render_runtime');
const { probe, sampleFrames, validateExport } = require('../scripts/render_checks');
const repository = path.resolve(__dirname, '..');

function command(executable, args, options = {}) {
  return spawnSync(executable, args, { cwd: repository, encoding: 'utf8', timeout: 180000, maxBuffer: 16 * 1024 * 1024, ...options });
}

async function fixture(t, kind = 'narration', ratio = '16:9') {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-production-'));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  const build = command('python', ['tests/make_production_fixture.py', root, '--kind', kind, '--ratio', ratio]);
  assert.ifError(build.error);
  assert.equal(build.status, 0, build.stderr);
  const result = JSON.parse(build.stdout);
  return { root, html: result.htmlScenePath, project: path.dirname(result.htmlScenePath), result };
}

async function scene(t, html) {
  const server = await serveScene(html);
  const browser = await launchBrowser(require('playwright'));
  t.after(async () => { await browser.close(); await server.close(); });
  const timeline = JSON.parse(await fs.readFile(path.join(path.dirname(html), 'src/timeline.json'), 'utf8'));
  const page = await browser.newPage({ viewport: { width: timeline.safeZones.width, height: timeline.safeZones.height } });
  await page.addInitScript(() => { window.__HEADLESS_RENDER = true; });
  await page.goto(server.url);
  return { page, timeline };
}

for (const ratio of ['9:16', '16:9']) {
  test(`actual script metrics and deterministic frames in ${ratio}`, { timeout: 180000 }, async t => {
    const f = await fixture(t, 'narration', ratio);
    const { page, timeline } = await scene(t, f.html);
    await page.evaluate(() => window.seekToFrame(25));
    const values = await page.locator('[data-metric-target]').allTextContents();
    assert.deepEqual(values, ['90%', '30%']);
    const before = crypto.createHash('sha256').update(await page.screenshot()).digest('hex');
    await page.evaluate(() => window.seekToFrame(55));
    await page.evaluate(() => window.seekToFrame(25));
    const after = crypto.createHash('sha256').update(await page.screenshot()).digest('hex');
    assert.equal(before, after, 'Seeking the same frame twice must be deterministic');
    const hiddenWithoutData = await page.evaluate(() => {
      StudioSceneRuntime.updateMetrics(window.__TIMELINE.scenes[0], { detectedMetrics: [] }, 25);
      return getComputedStyle(document.getElementById('style-widget')).display;
    });
    assert.equal(hiddenWithoutData, 'none', 'A script without metrics must not display invented values');
    const qa = command(process.execPath, ['scripts/verify_and_render.js', '--html', f.html, '--check-only']);
    assert.equal(qa.status, 0, qa.stderr);
    const report = JSON.parse(qa.stdout);
    assert.equal(report.sampledScenes, 2);
    assert.equal(report.issues.length, 0);
    assert.equal(sampleFrames(timeline).length, 8);
    assert.ok(timeline.scenes.every(scene => sampleFrames(timeline).includes(scene.startFrame)));
  });
}

test('hidden content fails visual QA and missing audio never becomes placeholder success', { timeout: 180000 }, async t => {
  const f = await fixture(t);
  const original = await fs.readFile(f.html, 'utf8');
  await fs.writeFile(f.html, original.replace('</head>', '<style>body > * {visibility:hidden !important}</style></head>'));
  const hidden = command(process.execPath, ['scripts/verify_and_render.js', '--html', f.html, '--check-only']);
  assert.equal(hidden.status, 1);
  assert.match(hidden.stderr, /Visual QA failed/);
  await fs.writeFile(f.html, original);
  await fs.unlink(f.result.masterAudioPath);
  const missing = command(process.execPath, ['scripts/verify_and_render.js', '--html', f.html, '--out', path.join(f.root, 'should-not-exist.mp4')]);
  assert.equal(missing.status, 1);
  assert.match(missing.stderr, /Required media is missing/);
  await assert.rejects(fs.access(f.result.masterAudioPath));
  await assert.rejects(fs.access(path.join(f.root, 'should-not-exist.mp4')));
});

test('stale HTML timeline is rejected after timing edits', { timeout: 180000 }, async t => {
  const f = await fixture(t);
  const file = path.join(f.project, 'src/timeline.json');
  const timeline = JSON.parse(await fs.readFile(file));
  timeline.warnings.push('changed after HTML generation');
  await fs.writeFile(file, JSON.stringify(timeline));
  const result = command(process.execPath, ['scripts/verify_and_render.js', '--html', f.html, '--check-only']);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /stale timeline/);
});

for (const ratio of ['16:9', '9:16']) {
test(`talking-head export includes footage, captions, original audio, and validated 60fps in ${ratio}`, { timeout: 180000 }, async t => {
  const f = await fixture(t, 'video', ratio);
  const { page, timeline } = await scene(t, f.html);
  await page.evaluate(() => window.seekToFrame(15));
  assert.equal(await page.locator('#source-video').count(), 1);
  assert.ok(await page.locator('#caption-dock').textContent());
  await page.evaluate(() => window.seekToFrame(60));
  const time = await page.locator('#source-video').evaluate(video => video.currentTime);
  assert.ok(Math.abs(time - 1) < .017);
  const output = path.join(f.root, 'final.mp4');
  const result = command(process.execPath, ['scripts/verify_and_render.js', '--html', f.html, '--render', '--out', output]);
  assert.ifError(result.error);
  assert.equal(result.status, 0, result.stderr);
  const metadata = probe(output);
  validateExport(metadata, { width: timeline.safeZones.width, height: timeline.safeZones.height, fps: 60, totalFrames: timeline.totalFrames });
  for (const [time, channel] of [[.2, 0], [1, 2]]) {
    const pixels = spawnSync('ffmpeg', ['-v', 'error', '-ss', String(time), '-i', output, '-frames:v', '1',
      '-vf', `crop=2:2:${Math.floor(timeline.safeZones.width/2)}:${Math.floor(timeline.safeZones.height/2)},format=rgb24`, '-f', 'rawvideo', '-'], { timeout: 30000 });
    assert.equal(pixels.status, 0, pixels.stderr?.toString());
    assert.ok(pixels.stdout[channel] > 180, 'Expected source-video colors must survive final compositing');
  }
  const mix = JSON.parse(await fs.readFile(path.join(f.project, 'assets/audio/mix_manifest.json')));
  assert.equal(mix.audioMode, 'original');
  assert.equal(mix.narrationTracks.length, 1);
  assert.equal(JSON.parse(result.stdout).status, 'RENDER_COMPLETE');
});
}

test('narrated vertical production renders every scene to a complete MP4', { timeout: 180000 }, async t => {
  const f = await fixture(t, 'narration', '9:16');
  const output = path.join(f.root, 'narrated.mp4');
  const result = command(process.execPath, ['scripts/verify_and_render.js', '--html', f.html, '--render', '--out', output]);
  assert.equal(result.status, 0, result.stderr);
  validateExport(probe(output), { width: 1080, height: 1920, fps: 60, totalFrames: 72 });
  const manifest = JSON.parse(await fs.readFile(path.join(f.project, 'assets/audio/mix_manifest.json')));
  assert.equal(manifest.narrationTracks.length, 2);
  assert.equal(manifest.narrationTracks[1].offsetSeconds, .6);
});

test('render refuses to replace an existing master, comparison, or validation report', { timeout: 180000 }, async t => {
  const f = await fixture(t);
  const output = path.join(f.root, 'final.mp4');
  const dry = path.join(f.root, 'comparison.mp4');
  const validation = `${output}.validation.json`;
  for (const existing of [output, dry, validation]) {
    await fs.writeFile(existing, 'previous delivery');
    const args = ['scripts/verify_and_render.js', '--html', f.html, '--out', output, '--frames', '2'];
    if (existing === dry) args.push('--sfx-off-out', dry);
    const run = command(process.execPath, args);
    assert.ifError(run.error);
    assert.equal(run.status, 1);
    assert.match(JSON.parse(run.stderr).error, /Output already exists/);
    assert.equal(await fs.readFile(existing, 'utf8'), 'previous delivery');
    for (const other of [output, dry, validation].filter(file => file !== existing)) {
      await assert.rejects(fs.access(other), { code: 'ENOENT' });
    }
    await fs.unlink(existing);
  }
});

test('export metadata validation rejects wrong fps, truncation, or missing audio', () => {
  const expected = { width: 1080, height: 1920, fps: 60, totalFrames: 60 };
  const good = { format: { duration: '1' }, streams: [
    { codec_type: 'video', width: 1080, height: 1920, avg_frame_rate: '60/1', nb_frames: '60', duration: '1' },
    { codec_type: 'audio', duration: '1' },
  ] };
  validateExport(good, expected);
  for (const change of [copy => { copy.streams.pop(); }, copy => { copy.streams[0].avg_frame_rate = '30/1'; },
                       copy => { copy.streams[0].nb_frames = '30'; }, copy => { copy.streams[1].duration = '.5'; }]) {
    const modified = structuredClone(good);
    change(modified);
    assert.throws(() => validateExport(modified, expected));
  }
});
