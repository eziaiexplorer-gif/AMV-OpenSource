const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { browserExecutable, serveScene, publishRender } = require('../scripts/render_runtime');

async function fixture(t) {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-runtime-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));
  const root = path.join(directory, 'project');
  await fs.mkdir(root);
  const html = path.join(root, 'scene with spaces.html');
  await fs.writeFile(html, '<html><script src="runtime.js"></script></html>');
  await fs.writeFile(path.join(root, 'runtime.js'), 'window.seekToFrame = () => ({});');
  const server = await serveScene(html);
  t.after(() => server.close());
  return { directory, root, html, server };
}

test('serves scenes and their relative scripts with the correct content type', async t => {
  const { server } = await fixture(t);
  const response = await fetch(server.url);
  assert.equal(response.status, 200);
  assert.match(response.headers.get('content-type'), /^text\/html/);
  assert.match(await response.text(), /runtime\.js/);
  const script = await fetch(new URL('runtime.js?v=1', server.url));
  assert.equal(script.status, 200);
  assert.match(script.headers.get('content-type'), /^text\/javascript/);
  assert.match(await script.text(), /seekToFrame/);
  const head = await fetch(server.url, { method: 'HEAD' });
  assert.equal(head.status, 200);
  assert.equal(await head.text(), '');
});

test('refuses traversal and symlinks outside the generated project', async t => {
  const { directory, root, server } = await fixture(t);
  await fs.writeFile(path.join(directory, 'outside.txt'), 'outside');
  await fs.symlink(path.join(directory, 'outside.txt'), path.join(root, 'linked.txt'));
  const origin = new URL(server.url).origin;
  for (const pathname of ['/%2e%2e%2foutside.txt', '/linked.txt']) {
    const response = await fetch(origin + pathname);
    assert.equal(response.status, 403);
    assert.equal(await response.text(), '');
  }
});

test('handles missing files, malformed paths, and unsupported methods without crashing', async t => {
  const { server } = await fixture(t);
  const origin = new URL(server.url).origin;
  assert.equal((await fetch(origin + '/missing.js')).status, 404);
  assert.equal((await fetch(origin + '/%ZZ')).status, 400);
  assert.equal((await fetch(server.url, { method: 'POST' })).status, 405);
  assert.equal((await fetch(server.url)).status, 200);
});

test('explicit browser selection takes precedence and invalid paths fail clearly', () => {
  const chromium = { executablePath: () => '/missing-managed-chromium' };
  assert.equal(browserExecutable(chromium, process.execPath), process.execPath);
  assert.throws(() => browserExecutable(chromium, '/missing-selected-browser'), /missing or not executable/);
});

test('serves byte ranges and rejects invalid media ranges', async t => {
  const { root, server } = await fixture(t);
  await fs.writeFile(path.join(root, 'video.mp4'), Buffer.from('0123456789'));
  const url = new URL('video.mp4', server.url);
  const range = await fetch(url, { headers: { Range: 'bytes=2-5' } });
  assert.equal(range.status, 206);
  assert.equal(range.headers.get('content-type'), 'video/mp4');
  assert.equal(range.headers.get('content-range'), 'bytes 2-5/10');
  assert.equal(await range.text(), '2345');
  const tail = await fetch(url, { headers: { Range: 'bytes=-3' } });
  assert.equal(await tail.text(), '789');
  assert.equal((await fetch(url, { headers: { Range: 'bytes=20-' } })).status, 416);
});

test('a scene with broken scripts fails QA instead of reporting empty success', async t => {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-broken-scene-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));
  const html = path.join(directory, 'index.html');
  await fs.writeFile(html, '<html><body>No animation runtime</body></html>');
  const result = spawnSync(process.execPath, [
    path.resolve(__dirname, '../scripts/verify_and_render.js'), '--html', html, '--check-only',
  ], { encoding: 'utf8', timeout: 20000 });
  assert.ifError(result.error);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Scene did not initialize window\.seekToFrame/);
});

test('the native brand renderer preserves a previous still', async t => {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-brand-preserve-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));
  const output = path.join(directory, 'keyframe.png');
  await fs.writeFile(output, 'previous still');
  const result = spawnSync(process.execPath, [
    path.resolve(__dirname, '../scripts/brand_motion.js'),
    '--brief', path.resolve(__dirname, '../examples/showcase/brand/relay.json'),
    '--out', output, '--frame', '60', '--width', '320',
  ], { encoding: 'utf8', timeout: 20000 });
  assert.ifError(result.error);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Output already exists/);
  assert.equal(await fs.readFile(output, 'utf8'), 'previous still');
});

test('the scene exporter refuses to replace a previous master', async t => {
  const { directory, html } = await fixture(t);
  const final = path.join(directory, 'final.mp4');
  await fs.writeFile(final, 'previous scene master');
  const result = spawnSync(process.execPath, [
    path.resolve(__dirname, '../scripts/verify_and_render.js'),
    '--html', html, '--out', final, '--render',
  ], { encoding: 'utf8', timeout: 20000 });
  assert.ifError(result.error);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Output already exists/);
  assert.equal(await fs.readFile(final, 'utf8'), 'previous scene master');
});

test('an export collision at publication rolls back only files created by this attempt', async t => {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'amv-render-publish-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));
  const [first, second, destination, occupied] = ['first', 'second', 'first.mp4', 'second.mp4']
    .map(file => path.join(directory, file));
  await fs.writeFile(first, 'fresh master');
  await fs.writeFile(second, 'fresh comparison');
  await fs.writeFile(occupied, 'previous comparison');
  const deliveries = [[first, destination], [second, occupied]];
  assert.throws(() => publishRender(deliveries), /Output already exists/);
  await assert.rejects(fs.access(destination), { code: 'ENOENT' });
  assert.equal(await fs.readFile(occupied, 'utf8'), 'previous comparison');
  await fs.unlink(occupied);
  publishRender(deliveries);
  assert.equal(await fs.readFile(destination, 'utf8'), 'fresh master');
  assert.equal(await fs.readFile(occupied, 'utf8'), 'fresh comparison');
});
