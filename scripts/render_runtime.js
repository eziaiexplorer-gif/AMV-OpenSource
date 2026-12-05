const fs = require('fs');
const path = require('path');
const http = require('http');

function requireNewOutput(file) {
  if (fs.lstatSync(file, { throwIfNoEntry: false })) {
    throw new Error(`Output already exists: ${file}. Choose a new path.`);
  }
}

function publishRender(files) {
  const linked = [];
  try {
    for (const [staged, destination] of files) {
      // The staged file is on the destination filesystem. Linking never replaces a file.
      try {
        fs.linkSync(staged, destination);
      } catch (error) {
        if (error.code === 'EEXIST') requireNewOutput(destination);
        throw error;
      }
      linked.push(destination);
    }
  } catch (error) {
    for (const file of linked.reverse()) fs.unlinkSync(file);
    throw error;
  }
}

function isExecutable(filename) {
  try {
    fs.accessSync(filename, fs.constants.X_OK);
    return fs.statSync(filename).isFile();
  } catch {
    return false;
  }
}

function findExecutable(name) {
  if (path.isAbsolute(name) || name.includes('/') || name.includes('\\')) {
    return isExecutable(name) ? path.resolve(name) : undefined;
  }
  return (process.env.PATH || '').split(path.delimiter)
    .map(directory => path.join(directory, name)).find(isExecutable);
}

function browserExecutable(chromium, explicitPath) {
  const configured = explicitPath || process.env.AMV_BROWSER_EXECUTABLE;
  if (configured) {
    const filename = findExecutable(configured);
    if (!filename) throw new Error(`Browser executable is missing or not executable: ${configured}`);
    return filename;
  }
  const managed = chromium.executablePath();
  if (isExecutable(managed)) return managed;
  for (const name of ['chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable']) {
    const filename = findExecutable(name);
    if (filename) return filename;
  }
  // Let Playwright handle other supported installations, e.g. headless-shell only.
  return undefined;
}

async function launchBrowser(playwright, explicitPath) {
  return playwright.chromium.launch({
    executablePath: browserExecutable(playwright.chromium, explicitPath),
    headless: true,
    args: ['--use-gl=angle', '--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'],
  });
}

async function createFrameCapture(page, clip) {
  const cdp = await page.context().newCDPSession(page);
  return async () => {
    const { data } = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, ...(clip && {clip}) });
    return Buffer.from(data, 'base64');
  };
}

function isWithin(root, filename) {
  const relative = path.relative(root, filename);
  return relative !== '..' && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative);
}

async function serveScene(htmlFile, { port = 0, files, redirects } = {}) {
  const root = await fs.promises.realpath(path.dirname(htmlFile));
  const types = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8', '.md': 'text/plain; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
    '.svg': 'image/svg+xml', '.wav': 'audio/wav', '.mp3': 'audio/mpeg',
    '.mp4': 'video/mp4', '.webm': 'video/webm', '.m4a': 'audio/mp4',
    '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json',
    '.woff': 'font/woff', '.woff2': 'font/woff2',
  };
  const server = http.createServer(async (request, response) => {
    if (files && ![`127.0.0.1:${server.address().port}`, `localhost:${server.address().port}`].includes(request.headers.host)) {
      response.writeHead(403).end();
      return;
    }
    if (!['GET', 'HEAD'].includes(request.method)) {
      response.writeHead(405).end();
      return;
    }
    try {
      const pathname = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
      if (redirects?.has(pathname)) {
        response.writeHead(302, { Location: redirects.get(pathname), 'Cache-Control': 'no-store' }).end();
        return;
      }
      const filename = path.resolve(root, '.' + pathname);
      if (!isWithin(root, filename)) {
        response.writeHead(403).end();
        return;
      }
      const realFile = await fs.promises.realpath(filename);
      if (!isWithin(root, realFile)) {
        response.writeHead(403).end();
        return;
      }
      const relative = path.relative(root, realFile).split(path.sep).join('/');
      if (files && (filename !== realFile || !files.has(relative))) {
        response.writeHead(404).end();
        return;
      }
      const stat = await fs.promises.stat(realFile);
      if (!stat.isFile()) {
        response.writeHead(404).end();
        return;
      }
      const headers = {
        'Content-Type': types[path.extname(realFile).toLowerCase()] || 'application/octet-stream',
        'Content-Length': stat.size,
        'Cache-Control': 'no-store',
        'Accept-Ranges': 'bytes',
      };
      let start = 0, end = stat.size - 1, status = 200;
      if (request.headers.range) {
        const match = /^bytes=(\d*)-(\d*)$/.exec(request.headers.range);
        if (!match || (!match[1] && !match[2])) {
          response.writeHead(416, { 'Content-Range': `bytes */${stat.size}` }).end();
          return;
        }
        start = match[1] ? Number(match[1]) : Math.max(0, stat.size - Number(match[2]));
        end = match[1] && match[2] ? Math.min(Number(match[2]), end) : end;
        if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start > end || start >= stat.size) {
          response.writeHead(416, { 'Content-Range': `bytes */${stat.size}` }).end();
          return;
        }
        status = 206;
        headers['Content-Range'] = `bytes ${start}-${end}/${stat.size}`;
        headers['Content-Length'] = end - start + 1;
      }
      response.writeHead(status, headers);
      if (request.method === 'HEAD' || stat.size === 0) response.end();
      else fs.createReadStream(realFile, { start, end }).on('error', () => response.destroy()).pipe(response);
    } catch (error) {
      response.writeHead(error instanceof URIError ? 400 : 404).end();
    }
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', resolve);
  });
  return {
    url: `http://127.0.0.1:${server.address().port}/${encodeURIComponent(path.basename(htmlFile))}`,
    close: () => new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve())),
  };
}

module.exports = { browserExecutable, createFrameCapture, launchBrowser, serveScene, requireNewOutput, publishRender };

if (require.main === module) {
  (async () => {
    const browser = await launchBrowser(require('playwright'));
    try {
      const result = { status: 'BROWSER_READY', version: browser.version() };
      if (process.argv.includes('--webgl')) {
        const page = await browser.newPage();
        result.webgl2 = await page.evaluate(() => {
          const canvas = document.createElement('canvas');
          const gl = canvas.getContext('webgl2');
          if (!gl) return false;
          gl.clearColor(.25, .5, .75, 1);
          gl.clear(gl.COLOR_BUFFER_BIT);
          const rgb = new Uint8Array(4);
          gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgb);
          return rgb[0] === 64 && rgb[1] === 128 && rgb[2] === 191 && rgb[3] === 255;
        });
        if (!result.webgl2) throw new Error('WebGL2 draw check failed. Check Chromium and its software rendering support.');
      }
      console.log(JSON.stringify(result));
    } finally {
      await browser.close();
    }
  })().catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
