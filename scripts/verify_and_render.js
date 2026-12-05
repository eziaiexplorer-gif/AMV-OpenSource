#!/usr/bin/env node
/* Verify every scene before encoding; publish output only after ffprobe validation. */
const fs = require('fs');
const path = require('path');
const { spawn, spawnSync } = require('child_process');
const { parseArgs } = require('node:util');
const { createFrameCapture, launchBrowser, serveScene, requireNewOutput, publishRender } = require('./render_runtime');
const { probe, validateTimeline, validateBlueprint, sampleFrames, inspectFrame, validateExport, validateExportEncoding, bt709Tags } = require('./render_checks');
const { summarizeDesign } = require('./design_gate');

const imageHash = buffer => require('node:crypto').createHash('sha256').update(buffer).digest('hex');

async function sameAuthoredRaster(page, first, second, width, height) {
  return page.evaluate(async ({ images, width, height }) => {
    const ctx = new OffscreenCanvas(width, height).getContext('2d', { willReadFrequently: true });
    const pixels = [];
    for (const source of images) {
      const bytes = Uint8Array.from(atob(source), char => char.charCodeAt(0));
      const picture = await createImageBitmap(new Blob([bytes], { type: 'image/png' }));
      ctx.drawImage(picture, 0, 0);
      pixels.push(ctx.getImageData(0, 0, width, height).data);
      picture.close();
    }
    let changed = 0;
    for (let i = 0; i < pixels[0].length; i += 4) {
      const delta = Math.max(...[0, 1, 2].map(channel => Math.abs(pixels[0][i+channel] - pixels[1][i+channel])));
      if (delta > 1) return false;
      if (delta && ++changed > width * height * .001) return false;
    }
    return true;
  }, { images: [first, second].map(buffer => buffer.toString('base64')), width, height });
}

async function main() {
  const { values } = parseArgs({ options: {
    html: { type: 'string' }, timeline: { type: 'string' }, out: { type: 'string' },
    width: { type: 'string' }, height: { type: 'string' }, fps: { type: 'string' },
    'start-frame': { type: 'string' }, frames: { type: 'string' },
    'check-only': { type: 'boolean' }, render: { type: 'boolean' },
    preview: { type: 'boolean' }, 'preview-detail': { type: 'boolean' }, 'pad-preview': { type: 'boolean' },
    'sfx-off-out': { type: 'string' },
    'audio-channels': { type: 'string' },
    'browser-executable': { type: 'string' },
  } });
  const html = path.resolve(values.html ?? 'index.html');
  if (!fs.existsSync(html)) throw new Error(`HTML file not found: ${html}`);
  const root = path.dirname(html);
  const timelinePath = path.resolve(values.timeline ?? path.join(root, 'src/timeline.json'));
  const timeline = fs.existsSync(timelinePath) ? JSON.parse(fs.readFileSync(timelinePath, 'utf8')) : null;
  if (timeline) validateTimeline(timeline);
  const authored = timeline?.authoredMotion;
  const localOnly = authored || timeline?.offline;
  const width = Number(values.width ?? timeline?.safeZones.width ?? 1080);
  const height = Number(values.height ?? timeline?.safeZones.height ?? 1920);
  const fps = Number(values.fps ?? timeline?.fps ?? 60);
  if (timeline && (width !== timeline.safeZones.width || height !== timeline.safeZones.height || fps !== timeline.fps)) {
    throw new Error('Render overrides disagree with timeline; rebuild the project for another format or fps');
  }
  const availableFrames = timeline?.totalFrames ?? 2400;
  const startFrame = Number(values['start-frame'] ?? 0);
  const totalFrames = Number(values.frames ?? (availableFrames - startFrame));
  const endFrame = startFrame + totalFrames;
  if (!Number.isSafeInteger(startFrame) || startFrame < 0 || !Number.isSafeInteger(totalFrames) || totalFrames < 1 || endFrame > availableFrames) {
    throw new Error('Frame range must be within the timeline, with a nonnegative start and a positive frame count');
  }
  if (values['preview-detail'] && !values.preview) throw new Error('--preview-detail requires --preview');
  if (values['pad-preview'] && !values.preview) throw new Error('--pad-preview requires --preview');
  const sizeStep = values.preview && !values['preview-detail'] ? 2 : 1;
  // A padded half-rate preview still samples the last source frame.
  const step = values.preview && fps % 2 === 0 && (totalFrames % 2 === 0 || values['pad-preview']) ? 2 : 1;
  const paddedSourceFrames = totalFrames % step;
  const exportDuration = (totalFrames + paddedSourceFrames) / fps;
  const audioPad = paddedSourceFrames ? ['-af',
    `atrim=duration=${(totalFrames/fps).toFixed(9)},apad=pad_dur=${(paddedSourceFrames/fps).toFixed(9)}`] : [];
  if (values.preview && (!timeline || width % (2 * sizeStep) || height % (2 * sizeStep))) {
    throw new Error('Preview requires a production timeline and even output dimensions');
  }
  const exportWidth = width / sizeStep, exportHeight = height / sizeStep, exportFps = fps / step, exportFrames = Math.ceil(totalFrames / step);
  const output = path.resolve(values.out ?? path.join(root, 'out/final_60fps.mp4'));
  const partial = `${output}.partial-${process.pid}.mp4`;
  const validation = `${output}.validation.json`;
  const stagedValidation = `${validation}.partial-${process.pid}`;
  const dryOutput = values['sfx-off-out'] ? path.resolve(values['sfx-off-out']) : null;
  if (dryOutput && (values['check-only'] || dryOutput === output || path.extname(dryOutput).toLowerCase() !== '.mp4')) {
    throw new Error('--sfx-off-out requires a distinct comparison MP4 destination during render');
  }
  if (!values['check-only']) [output, validation, dryOutput].filter(Boolean).forEach(requireNewOutput);
  const audioChannels = values['audio-channels'];
  if (audioChannels !== undefined && !['1', '2'].includes(audioChannels)) {
    throw new Error('--audio-channels must be 1 or 2');
  }
  const channelArgs = audioChannels ? ['-ac', audioChannels] : [];
  const dryPartial = dryOutput && `${dryOutput}.partial-${process.pid}.mp4`;
  // Extra AAC headroom keeps quiet foley identifiable beneath dialogue in A/B review.
  const aacBitrate = dryOutput ? '320k' : '192k';
  let browser, server, encoder;
  try {
    let playwright;
    try { playwright = require('playwright'); } catch { throw new Error('PLAYWRIGHT_NOT_INSTALLED: run npm ci'); }
    browser = await launchBrowser(playwright, values['browser-executable']);
    server = await serveScene(html);
    const page = await browser.newPage({ viewport: { width, height }, ...(localOnly && { serviceWorkers: 'block' }) });
    await page.addInitScript(scale => {
      window.__HEADLESS_RENDER = true;
      window.__AMV_AUTHORED_PREVIEW_SCALE = scale;
    }, 1 / sizeStep);
    const browserErrors = [];
    page.on('pageerror', error => browserErrors.push(error.message));
    page.on('requestfailed', request => {
      const seekCancellation = request.resourceType() === 'media' && request.failure()?.errorText === 'net::ERR_ABORTED';
      if (!seekCancellation && request.url().startsWith(new URL(server.url).origin)) browserErrors.push(`Asset failed: ${request.url()}`);
    });
    page.on('response', response => {
      if (response.url().startsWith(new URL(server.url).origin) && response.status() >= 400 && !response.url().endsWith('/favicon.ico')) browserErrors.push(`Asset HTTP ${response.status()}: ${response.url()}`);
    });
    if (localOnly) {
      const origin = new URL(server.url).origin;
      await page.context().route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.origin === origin || url.protocol === 'data:') return route.continue();
        browserErrors.push('Offline project requested an external resource: ' + url.origin);
        return route.abort();
      });
      page.on('console', message => {
        if (message.type() === 'error' && /Content Security Policy|THREE\.WebGLProgram: Shader Error/i.test(message.text())) {
          browserErrors.push(message.text());
        }
      });
    }
    await page.goto(server.url, { waitUntil: 'domcontentloaded', timeout: 20000 });
    if (!await page.evaluate(() => typeof window.seekToFrame === 'function')) throw new Error('Scene did not initialize window.seekToFrame. Check its scripts and assets.');
    if (!timeline) throw new Error(`Timeline file not found: ${timelinePath}`);
    const embedded = await page.evaluate(() => window.__TIMELINE || null);
    if ((embedded || authored || Object.hasOwn(timeline, 'scenePlan')) && JSON.stringify(embedded) !== JSON.stringify(timeline)) {
      throw new Error('HTML contains a stale timeline; rebuild HTML after changing audio, captions, or the scene plan');
    }
    const blueprintPath = path.join(root, 'src/visual_blueprint.json');
    const embeddedBlueprint = await page.evaluate(() => window.__BLUEPRINT || null);
    const blueprint = fs.existsSync(blueprintPath) ? JSON.parse(fs.readFileSync(blueprintPath, 'utf8')) : null;
    if (authored && (embeddedBlueprint || blueprint)) throw new Error('Authored motion cannot use a preset blueprint');
    validateBlueprint(timeline, embeddedBlueprint, blueprint);
    await page.evaluate(async () => {
      if (document.fonts) await Promise.race([document.fonts.ready, new Promise(resolve => setTimeout(resolve, 5000))]);
      if (window.__modelsLoadedPromises?.length) await Promise.race([
        Promise.all(window.__modelsLoadedPromises),
        new Promise((resolve, reject) => setTimeout(() => reject(new Error('Timed out loading scene models')), 15000)),
      ]);
    });
    function checkFrame(frame) {
      const inspected = inspectFrame(page, frame, fps);
      if (!authored) return inspected;
      let timer;
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error('Authored seek timed out at frame ' + frame +
          (browserErrors.length ? ': ' + browserErrors.slice(0, 4).join('; ') : ''))), 15000);
      });
      return Promise.race([inspected, timeout]).finally(() => clearTimeout(timer));
    }
    const assetPath = relative => {
      const result = path.resolve(root, relative);
      const rel = path.relative(root, result);
      if (rel === '..' || rel.startsWith(`..${path.sep}`) || path.isAbsolute(rel)) throw new Error('Media asset escapes project directory');
      if (!fs.existsSync(result)) throw new Error(`Required media is missing: ${relative}`);
      if (authored) {
        const real = path.relative(fs.realpathSync(root), fs.realpathSync(result));
        if (real === '..' || real.startsWith('..' + path.sep) || path.isAbsolute(real)) throw new Error('Media asset resolves outside project directory');
      }
      return result;
    };
    if (authored) assetPath(authored.source);
    const master = assetPath(timeline.masterAudioFile || 'assets/audio/master_mix.wav');
    const masterProbe = probe(master);
    if (!masterProbe.streams?.some(s => s.codec_type === 'audio')) throw new Error('Master has no audio stream');
    if (Math.abs(Number(masterProbe.format.duration) - timeline.durationSeconds) > 0.002) throw new Error('Master audio duration does not match timeline');
    let dryMaster;
    if (dryOutput) {
      const audioDir = path.dirname(path.relative(root, master));
      dryMaster = assetPath(path.join(audioDir, 'sfx_off.wav'));
      const dry = probe(dryMaster);
      if (!dry.streams.some(s => s.codec_type === 'audio') ||
          Math.abs(Number(dry.format.duration) - timeline.durationSeconds) > .002) {
        throw new Error('SFX-off stem must use the same timeline duration');
      }
    }
    if (timeline.audioMode === 'narration') {
      for (const scene of timeline.scenes) {
        if (!scene.audioFile) throw new Error('Narration mode is missing a scene audio file');
        const voice = probe(assetPath(scene.audioFile));
        if (!voice.streams.some(s => s.codec_type === 'audio')) throw new Error('Narration source has no audio stream');
      }
    }
    if (timeline.sourceVideo) {
      const source = probe(assetPath(timeline.sourceVideo.file));
      const footage = source.streams.find(s => s.codec_type === 'video');
      if (!footage || !source.streams.some(s => s.codec_type === 'audio')) throw new Error('Source footage must contain video and original audio');
      if (timeline.sourceVideo.foregroundMask) {
        const maskPath = assetPath(timeline.sourceVideo.foregroundMask);
        const media = probe(maskPath);
        const mask = media.streams.find(s => s.codec_type === 'video');
        const packetTimes = file => {
          const packets = spawnSync('ffprobe',['-v','error','-select_streams','v:0','-show_packets',
            '-show_entries','packet=pts_time','-of','csv=p=0',file],{encoding:'utf8',maxBuffer:32*1024*1024});
          if (packets.status !== 0) throw new Error('Cannot read video presentation times');
          return packets.stdout.trim().split(/\s+/).map(Number).sort((a,b)=>a-b);
        };
        const plateTime = packetTimes(assetPath(timeline.sourceVideo.file));
        const maskTime = packetTimes(maskPath);
        const info = timeline.sourceVideo.foregroundMaskInfo;
        const bounded = info?.sourceStartFrame !== undefined;
        const first = bounded ? info.sourceStartFrame : 0;
        const count = bounded ? info.frames : plateTime.length;
        const offset = bounded ? plateTime[first] : 0;
        const [rateNum,rateDen] = footage.avg_frame_rate.split('/').map(Number);
        const plateRate = rateNum/rateDen;
        const duration = bounded ? count/plateRate : Number(footage.duration);
        if (!mask || plateTime.length !== Number(footage.nb_frames) ||
            !Number.isSafeInteger(first) || !Number.isSafeInteger(count) || first < 0 || count <= 0 ||
            first+count > plateTime.length || maskTime.length !== count ||
            bounded && (!(Math.abs(info.fps-plateRate) < .00001) || timeline.talkingHead?.shotPlan?.version !== 2) ||
            maskTime.some((time,i)=>!(Math.abs(plateTime[first+i]-offset-time) <= .00101)) ||
            Math.abs(Number(media.format.duration) - duration) > 1 / fps) {
          throw new Error('Foreground mask must match the source footage frame count and rate');
        }
      }
    }
    const level = spawnSync('ffmpeg', ['-hide_banner', '-nostdin', '-i', master, '-af', 'volumedetect', '-f', 'null', '-'], { encoding: 'utf8' });
    if (level.error || level.status !== 0) throw new Error('Master audio could not be decoded');
    const maxVolume = /max_volume:\s*(-?inf|[-\d.]+)\s*dB/.exec(level.stderr);
    if (!maxVolume || Number.isNaN(Number(maxVolume[1]))) throw new Error('Cannot measure master audio');
    const isSilent = Number(maxVolume[1]) <= -90;
    const expectedSilent = timeline.soundPlan?.mode === 'silent';
    if (isSilent !== expectedSilent) throw new Error(expectedSilent ? 'Silent sound plan has audible audio' : 'Master audio is silent');
    const qaDir = path.join(root, 'qa_keyframes');
    fs.mkdirSync(qaDir, { recursive: true });
    const frames = [];
    const samples = new Map();
    let firstArtwork, visibleArtworkChange = false;
    const artworkHashes = new Set();
    let authoredQA;

    const scenes = timeline.scenes.filter(s => s.startFrame < endFrame && s.endFrame > startFrame);
    for (const frame of sampleFrames(timeline, endFrame, startFrame)) {
      const metrics = await checkFrame(frame);
      const filename = path.join(qaDir, `frame_${String(frame).padStart(6, '0')}.png`);
      const image = await page.screenshot({ path: filename });
      if (authored) {
        samples.set(frame, image);
        if (authored.captions) {
          await page.evaluate(() => { document.getElementById('caption-dock').style.visibility = 'hidden'; });
        }
        const art = authored.captions ? await page.screenshot({ type: 'png' }) : image;
        artworkHashes.add(imageHash(art));
        if (!firstArtwork) firstArtwork = art;
        if (!visibleArtworkChange && !art.equals(firstArtwork)) {
          visibleArtworkChange = !await sameAuthoredRaster(page, firstArtwork, art, width, height);
        }
      }
      frames.push({ ...metrics, image: filename });
    }
    if (authored) {
      let seek = 'exact';
      for (const [frame, initial] of [...samples].reverse()) {
        const repeat = await checkFrame(frame);
        const replay = await page.screenshot({ type: 'png' });
        if (!initial.equals(replay)) {
          if (!await sameAuthoredRaster(page, initial, replay, width, height)) {
            fs.writeFileSync(path.join(qaDir, 'reseek_' + String(frame).padStart(6, '0') + '.png'), replay);
            seek = 'changed';
            browserErrors.push('Authored frame is not deterministic on re-seek: ' + frame);
          } else if (seek === 'exact') seek = 'raster-tolerance';
        }
        browserErrors.push(...repeat.issues.map(issue => 'Re-seek ' + frame + ': ' + issue));
      }
      if (totalFrames === availableFrames && samples.size > 1 && !visibleArtworkChange) {
        frames[0].designQuality.designWarnings.push({rule:'sampled-artwork-hold',target:'authored-motion'});
      }
      authoredQA = { seek, distinctSamples: artworkHashes.size, visibleArtworkChange, sampledFrames: samples.size };
    }
    const issues = [...browserErrors, ...frames.flatMap(f => f.issues.map(issue => `frame ${f.frame}: ${issue}`))];
    const qa = { status: issues.length ? 'QA_FAILED' : 'QA_PASSED', sampledScenes: scenes.length,
                 width, height, fps, startFrame, endFrame, totalFrames, issues, frames, warnings: timeline.warnings || [],
                 typography: await page.evaluate(() => window.__studioTypography || null),
                 designQuality: { ...summarizeDesign(frames, timeline.design), hardFails: issues, coverage: 'keyframes' },
                 ...(authoredQA && { authoredMotion: authoredQA }) };
    fs.writeFileSync(path.join(qaDir, 'qa_metrics.json'), JSON.stringify(qa, null, 2));
    if (issues.length) throw new Error(`Visual QA failed: ${issues.join('; ')}`);
    if (values['check-only']) {
      console.log(JSON.stringify(qa, null, 2));
      return;
    }
    fs.mkdirSync(path.dirname(output), { recursive: true });
    encoder = spawn('ffmpeg', [
      '-hide_banner', '-nostdin', '-y', '-f', 'image2pipe', '-vcodec', 'png', '-r', String(exportFps), '-i', '-',
      '-ss', (startFrame / fps).toFixed(9), '-i', master,
      '-map', '0:v:0', '-map', '1:a:0', '-frames:v', String(exportFrames), '-t', String(exportDuration), ...audioPad,
      '-vf', `scale=out_color_matrix=bt709:out_range=tv,${bt709Tags}`,
      '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p', '-preset', 'veryfast', '-crf', '18',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
      '-c:a', 'aac', '-ar', '48000', ...channelArgs, '-b:a', aacBitrate, '-movflags', '+faststart', partial,
    ], { stdio: ['pipe', 'ignore', 'pipe'] });
    let encoderLog = '', encoderError;
    encoder.stderr.on('data', bytes => { encoderLog = (encoderLog + bytes.toString()).slice(-32000); });
    encoder.on('error', error => { encoderError = error; });
    encoder.stdin.on('error', error => { encoderError = error; });
    const done = new Promise(resolve => encoder.once('close', code => resolve(code)));
    const sceneTimings = scenes.map(scene => ({
      round: scene.round, endFrame: scene.endFrame, frames: 0, renderMs: 0,
    }));
    const clip = values.preview ? {x: 0, y: 0, width, height, scale: 1 / sizeStep} : undefined;
    const capture = await createFrameCapture(page, clip);
    const designNotes = [...frames];
    let sceneIndex = 0;
    for (let frame = startFrame; frame < endFrame; frame += step) {
      const started = performance.now();
      if (encoderError || encoder.exitCode !== null) throw new Error(`Encoder stopped early: ${encoderError?.message || encoderLog}`);
      const frameMetrics = await checkFrame(frame);
      if (frameMetrics.issues.length) throw new Error(`Frame ${frame} failed QA: ${frameMetrics.issues.join('; ')}`);
      const { designWarnings, appliedOverrides } = frameMetrics.designQuality;
      if (designWarnings.length || appliedOverrides.length) designNotes.push({frame, designQuality:{designWarnings,appliedOverrides}});
      if (browserErrors.length) throw new Error(browserErrors.join('; '));
      const bytes = await capture();
      if (frame === startFrame && (bytes.readUInt32BE(16) !== exportWidth || bytes.readUInt32BE(20) !== exportHeight)) {
        throw new Error('Browser capture size does not match the requested export');
      }
      if (!encoder.stdin.write(bytes)) {
        await new Promise((resolve, reject) => {
          const cleanup = () => {
            encoder.stdin.removeListener('drain', drained);
            encoder.stdin.removeListener('error', failed);
            encoder.removeListener('close', closed);
          };
          const drained = () => { cleanup(); resolve(); };
          const failed = error => { cleanup(); reject(error); };
          const closed = () => failed(new Error(`Encoder closed while writing: ${encoderLog}`));
          encoder.stdin.once('drain', drained);
          encoder.stdin.once('error', failed);
          encoder.once('close', closed);
        });
      }
      while (frame >= sceneTimings[sceneIndex].endFrame) sceneIndex++;
      sceneTimings[sceneIndex].frames++;
      sceneTimings[sceneIndex].renderMs += performance.now() - started;
      const rendered = (frame - startFrame) / step + 1;
      if (rendered % (exportFps * 2) === 0) process.stderr.write(`Rendering ${rendered}/${exportFrames} frames\n`);
    }
    encoder.stdin.end();
    const code = await done;
    if (code !== 0 || encoderError) throw new Error(`FFmpeg encoding failed: ${encoderError?.message || encoderLog}`);
    function checkExport(file) {
      const media = probe(file);
      validateExport(media, {width: exportWidth, height: exportHeight, fps: exportFps, totalFrames: exportFrames});
      validateExportEncoding(media);
      if (audioChannels && !media.streams.some(stream => stream.codec_type === 'audio' && stream.channels === Number(audioChannels))) {
        throw new Error('Export audio does not match --audio-channels');
      }
      const decode = spawnSync('ffmpeg', ['-v', 'error', '-nostdin', '-i', file, '-f', 'null', '-'], { encoding: 'utf8', timeout: 120000 });
      if (decode.error || decode.status !== 0 || decode.stderr.trim()) throw new Error(`Export decode validation failed: ${decode.error?.message || decode.stderr}`);
      return media;
    }
    const metadata = checkExport(partial);
    if (dryOutput) {
      fs.mkdirSync(path.dirname(dryOutput), { recursive: true });
      const remux = spawnSync('ffmpeg', ['-v', 'error', '-nostdin', '-y', '-i', partial,
        '-ss', (startFrame / fps).toFixed(9), '-i', dryMaster, '-map', '0:v:0', '-map', '1:a:0',
        '-t', String(exportDuration), ...audioPad, '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000', ...channelArgs, '-b:a', aacBitrate,
        '-movflags', '+faststart', dryPartial], {encoding: 'utf8', timeout: 120000});
      if (remux.error || remux.status !== 0) throw new Error(`SFX-off remux failed: ${remux.error?.message || remux.stderr}`);
      checkExport(dryPartial);
    }
    metadata.format.filename = output;
    const result = { version: '5.1.0', status: values.preview || totalFrames < timeline.totalFrames ? 'PREVIEW_RENDER_COMPLETE' : 'RENDER_COMPLETE',
                     outputMp4: output, stageResolution: `${exportWidth}x${exportHeight}`, fps: exportFps, startFrame, endFrame,
                     totalFrames: exportFrames, ...(values.preview && {sourceFrames: totalFrames, sourceFps: fps}),
                     durationSeconds: exportDuration, ...(paddedSourceFrames ? {paddedSourceFrames} : {}), audioMode: timeline.audioMode || 'sfx',
                     qaStatus: qa.status, designQuality: { ...summarizeDesign(designNotes, timeline.design), hardFails: [], coverage:'exported frames' },
                     ...(dryOutput && { sfxOffMp4: dryOutput }),
                     ...(authoredQA && { authoredMotion: authoredQA }), sceneRenderTimes: sceneTimings.map(({ round, frames, renderMs }) =>
                       ({ round, frames, renderMs: Math.round(renderMs) })), ffprobe: metadata };
    fs.writeFileSync(stagedValidation, JSON.stringify(result, null, 2), { flag: 'wx' });
    const deliveries = [[stagedValidation, validation]];
    if (dryOutput) deliveries.push([dryPartial, dryOutput]);
    deliveries.push([partial, output]);
    publishRender(deliveries);
    console.log(JSON.stringify(result, null, 2));
  } finally {
    if (encoder && encoder.exitCode === null) encoder.kill('SIGTERM');
    if (browser) await browser.close();
    if (server) await server.close();
    if (fs.existsSync(partial)) fs.unlinkSync(partial);
    if (dryPartial && fs.existsSync(dryPartial)) fs.unlinkSync(dryPartial);
    if (fs.existsSync(stagedValidation)) fs.unlinkSync(stagedValidation);
  }
}

if (require.main === module) main().catch(error => {
  console.error(JSON.stringify({ status: 'ERROR', error: error.message }));
  process.exitCode = 1;
});
module.exports = { main };
