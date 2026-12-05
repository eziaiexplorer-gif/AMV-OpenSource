/* Frame-based metric binding and video compositing for generated scenes. */
(function (global) {
  'use strict';

  function updateMetrics(scene, blueprintScene, frame) {
    const widget = document.getElementById('style-widget');
    const metrics = (blueprintScene.detectedMetrics || []).filter(m => Number.isFinite(m.value));
    widget.style.display = metrics.length ? '' : 'none';
    const selected = metrics.slice(0, 2);
    const compatible = selected.length === 2 && selected[0].unit === selected[1].unit;
    const max = selected[0]?.unit === '%' ? 100 : Math.max(1, ...selected.map(m => Math.abs(m.baseValue)));
    for (const [index, suffix] of ['a', 'b'].entries()) {
      const value = document.getElementById(`val-${suffix}`);
      if (!value) continue;
      const card = value.closest('.telemetry-card, .bento-cell');
      const metric = selected[index];
      if (card) card.style.display = metric ? '' : 'none';
      if (!metric) continue;
      const label = document.getElementById(`label-${suffix}`);
      if (label) label.textContent = metric.label;
      value.dataset.metricTarget = String(metric.value);
      value.dataset.metricSource = metric.raw;
      const delay = Math.min(8, Math.floor((scene.endFrame - scene.startFrame) * 0.1));
      const duration = Math.max(1, Math.min(40, Math.floor((scene.endFrame - scene.startFrame) * 0.35)));
      value.textContent = global.SmoothPhysicsEngine.formatRollingMetric(
        frame, scene.startFrame + delay, duration, metric.value,
        { prefix: metric.prefix, suffix: metric.suffix, decimals: metric.decimals, locale: metric.locale }
      );
      const bar = document.getElementById(`bar-${suffix}`);
      if (bar) {
        const track = bar.parentElement;
        track.style.display = compatible || selected.length === 1 ? '' : 'none';
        const progress = Math.max(0, Math.min(1, (frame - scene.startFrame - delay) / duration));
        bar.style.transform = `scaleX(${Math.max(0, Math.min(1, metric.baseValue / max)) * progress})`;
      }
    }
    const status = document.getElementById('bento-status');
    if (status) status.parentElement.style.display = 'none';
  }

  async function prepareVideoFrame(video, frame, fps, label, maskFps) {
    if (!video || video.error) throw new Error(`${label} cannot be decoded`);
    if (video.readyState < 2) {
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => done(new Error(`Timed out loading ${label}`)), 15000);
        const done = error => {
          clearTimeout(timer);
          video.removeEventListener('loadeddata', loaded);
          video.removeEventListener('error', failed);
          error ? reject(error) : resolve();
        };
        const loaded = () => done();
        const failed = () => done(new Error(`${label} failed to load`));
        video.addEventListener('loadeddata', loaded, { once: true });
        video.addEventListener('error', failed, { once: true });
      });
    }
    const time = Math.max(0, Math.min(frame / fps, video.duration - 0.001));
    if (Math.abs(video.currentTime - time) > 0.0001) {
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => done(new Error(`Timed out seeking ${label}`)), 10000);
        const target = maskFps ? Math.floor(time * maskFps + 1e-6) : null;
        // seeked updates currentTime before Chromium necessarily presents the
        // requested WebM frame. Do not read alpha pixels until both agree.
        const watchMask = target !== null && video.requestVideoFrameCallback &&
          target !== Math.floor(video.currentTime * maskFps + 1e-6);
        let callback, seekComplete = false, presented = !watchMask;
        const done = error => {
          clearTimeout(timer);
          if (callback !== undefined) video.cancelVideoFrameCallback(callback);
          video.removeEventListener('seeked', seeked);
          video.removeEventListener('error', failed);
          error ? reject(error) : resolve();
        };
        const finish = () => { if (seekComplete && presented) done(); };
        const seeked = () => { seekComplete = true; finish(); };
        const failed = () => done(new Error(`${label} seek failed`));
        const checkFrame = (_, metadata) => {
          presented = Math.round(metadata.mediaTime * maskFps) === target;
          if (presented) finish();
          else callback = video.requestVideoFrameCallback(checkFrame);
        };
        if (watchMask) callback = video.requestVideoFrameCallback(checkFrame);
        video.addEventListener('seeked', seeked, { once: true });
        video.addEventListener('error', failed, { once: true });
        video.currentTime = time;
      });
    }
    if (video.readyState < 2) throw new Error(`${label} frame is not ready`);
  }

  let cutaway;

  function releaseCutaway() {
    cutaway?.element.remove();
    cutaway = null;
    global.__authoredCutaway = null;
  }

  async function withDeadline(work, label) {
    let id;
    const timeout = new Promise((_, reject) => {
      id = setTimeout(() => reject(new Error('Timed out ' + label)),10000);
    });
    try { return await Promise.race([work,timeout]); }
    finally { clearTimeout(id); }
  }

  async function prepareAuthoredCutaway(host, shot, frame, timeline) {
    const project = shot.project;
    const parentFps = timeline.fps;
    const local = Math.floor((shot.offsetFrame + frame-shot.startFrame)*project.fps/parentFps);
    if (!cutaway || cutaway.project !== project.file) {
      releaseCutaway();
      const element = document.createElement('iframe');
      element.setAttribute('sandbox','allow-scripts allow-same-origin');
      element.title = 'Authored motion cutaway';
      const {width,height} = timeline.safeZones;
      const scale = Math.min(width/project.width,height/project.height);
      Object.assign(element.style,{position:'absolute',border:'0',transformOrigin:'top left',
        left:(width-project.width*scale)/2+'px',top:(height-project.height*scale)/2+'px',
        width:project.width+'px',height:project.height+'px',transform:'scale('+scale+')'});
      const loaded = new Promise(resolve => element.addEventListener('load',resolve,{once:true}));
      element.src = project.file + '?amv-cutaway=1';
      host.replaceChildren(element);
      cutaway = {element, project:project.file};
      await withDeadline(loaded,'loading the authored cutaway');
      const actual = element.contentWindow.__TIMELINE;
      if (actual?.compositionMode !== 'authored' || actual.fps !== project.fps || actual.totalFrames !== project.totalFrames ||
          actual.safeZones?.width !== project.width || actual.safeZones?.height !== project.height ||
          Boolean(actual.authoredMotion?.three) !== project.three || typeof element.contentWindow.seekToFrame !== 'function') {
        throw new Error('Authored cutaway project does not match its staged frame contract.');
      }
    } else if (cutaway.element.parentNode !== host) {
      // Moving an iframe reloads its browsing context. Keep exactly one live child.
      releaseCutaway();
      return prepareAuthoredCutaway(host,shot,frame,timeline);
    }
    const child = cutaway.element.contentWindow;
    await withDeadline(child.seekToFrame(local,project.fps),'painting authored cutaway frame '+local);
    const artRoot = child.document.getElementById('authored-motion');
    const rendered = [...(artRoot?.querySelectorAll('[data-motion-object]') || [])].some(node => {
      const rect = node.getBoundingClientRect();
      const style = child.getComputedStyle(node);
      return rect.right > 0 && rect.bottom > 0 && rect.left < project.width && rect.top < project.height &&
        rect.width > 0 && rect.height > 0 && style.visibility === 'visible' && style.display !== 'none' &&
        Number(style.opacity) > 0;
    });
    const three = child.__authoredThreeDiagnostics;
    if (!rendered || (project.three && (three?.backend !== 'three-webgl2' || !(three.triangles > 0)))) {
      throw new Error('Authored cutaway drew no valid artwork at child frame '+local);
    }
    global.__authoredCutaway = {frame:local,file:project.file,backend:three?.backend || 'authored',triangles:three?.triangles ?? 0};
  }

  function cutawayInset(shot, frame) {
    if (!shot.apertureFrames) return 0;
    const edge = Math.min(frame-shot.startFrame, shot.endFrame-1-frame);
    const t = Math.max(0, Math.min(1, edge/shot.apertureFrames));
    return 50 * (1-t*t*(3-2*t));
  }

  // Bounded masks store only inferred plate frames. Seek the center of the
  // local sample to stay clear of WebM's millisecond timestamp quantization.
  function boundedMaskFrame(plateSeconds, info) {
    const local = Math.floor(plateSeconds * info.fps + 1e-6) - info.sourceStartFrame;
    if (local < 0 || local >= info.frames) throw Error('Frame outside measured matte coverage');
    return local;
  }

  function maskInSync(maskTime, plateTime, info, tolerance) {
    if (info?.sourceStartFrame === undefined) return Math.abs(maskTime-plateTime) <= tolerance;
    return Math.floor(maskTime*info.fps+1e-6) === boundedMaskFrame(plateTime,info);
  }

  async function prepareVideo(timeline, frame, fps) {
    if (!timeline.sourceVideo) return;
    const plan = timeline.talkingHead?.shotPlan;
    const cut = plan?.broll.find(s => s.project && s.enabled !== false && s.startFrame <= frame && frame < s.endFrame);
    if (!cut) releaseCutaway();
    // Target inside the sample so a millisecond WebM timebase cannot select its neighbour.
    let plateTime = (plan?.version === 2 ? frame + .25 : frame) / fps;
    const needsMask = timeline.sourceVideo.foregroundMask && (plan?.version !== 2 || maskNeeded(plan, frame));
    const info = timeline.sourceVideo.foregroundMaskInfo;
    const maskFps = info?.fps || timeline.sourceVideo.fps || fps;
    let maskTime = plateTime;
    if (needsMask && info?.sourceStartFrame !== undefined) {
      const localFrame = boundedMaskFrame(plateTime, info);
      const packet = localFrame + info.sourceStartFrame;
      // A fractional-rate PTS can fall on a microsecond rounding boundary in Chromium.
      // Keep the intended packet and seek just inside it on both forward and reverse reads.
      plateTime = Math.max((packet + .01) / maskFps, Math.min(plateTime, (packet + .99) / maskFps));
      maskTime = (localFrame + .5) / maskFps;
    }
    const pending = cut?.layout === 'cutaway' && !cutawayInset(cut,frame) ? [] :
      [prepareVideoFrame(document.getElementById('source-video'), plateTime, 1, 'Source video')];
    if (needsMask) {
      pending.push(prepareVideoFrame(document.getElementById('foreground-mask'), maskTime, 1, 'Foreground mask', maskFps));
    }
    for (const [index, shot] of (plan?.broll || []).entries()) {
      const broll = document.getElementById('broll-' + index);
      const active = shot.enabled !== false && frame >= shot.startFrame && frame < shot.endFrame;
      broll.hidden = !active;
      if (!active) continue;
      if (shot.project) {
        pending.push(prepareAuthoredCutaway(broll,shot,frame,timeline).catch(error => {
          releaseCutaway();
          throw new Error('Authored cutaway ' + (index+1) + ': ' + error.message);
        }));
      } else {
        pending.push(prepareVideoFrame(broll, shot.offsetFrame + frame - shot.startFrame, fps, 'B-roll'));
      }
    }
    await Promise.all(pending);
  }

  function maskNeeded(plan, frame) {
    const {shot, broll, cues} = global.StudioTalkingHeadComposition.frameComposition(plan, frame);
    return broll?.layout !== 'cutaway' && (shot?.effectiveMode === 'smart-roto-hook' ||
      broll?.layout === 'background' || cues.some(cue => cue.layer !== 'front'));
  }

  async function updateTalkingHead(timeline, frame) {
    if (!timeline.sourceVideo) return;
    if (timeline.talkingHead?.shotPlan?.version === 2 && await global.StudioTalkingHeadComposition.update(timeline, frame)) return;
    global.StudioTrackingRuntime.update(timeline, frame);
  }

  function captionOptions(scene, frame, plan, fps = 60) {
    const shot = plan?.treatments?.find(s => s.startFrame <= frame && frame < s.endFrame);
    let reveal = scene?.captionTiming && scene.captionTiming !== 'estimated' ?
      (shot?.captionReveal ?? scene.captionReveal ?? 'phrase') : 'phrase';
    if (reveal === 'auto') {
      const chunk = captionForFrame(scene, frame, null, 'word', fps);
      reveal = chunk?.words.every(word => !/\s/.test(word.word) &&
        (word.timingEvidence === 'cross-model-acoustic-estimate' ||
          (scene.captionTiming === 'supplied' && (word.timestampOrigin ?? 'supplied') === 'supplied'))) ? 'word' : 'phrase';
    }
    return {reveal, entrance: shot?.wordEntrance ?? 'slide'};
  }

  function captionForFrame(scene, frame, captionPhrases, reveal, fps = 60) {
    if (captionPhrases?.length && reveal !== 'word') return captionPhrases.find(item => item.startFrame <= frame && frame < item.endFrame);
    const chunks = scene?.captionChunks || [];
    const index = chunks.findLastIndex(item => frame >= item.startFrame);
    const chunk = chunks[index];
    if (!scene?.captionTiming || scene.captionTiming === 'estimated') return chunk || chunks[0];
    if (!chunk) return undefined;
    const next = chunks[index+1]?.startFrame ?? scene.endFrame ?? chunk.endFrame;
    // Preserve a short visual reading tail, including when a word falls
    // between two sampled 30 fps frames. Its speech onset remains unchanged.
    const end = reveal === 'word' ? Math.max(chunk.endFrame,
      Math.min(next,chunk.endFrame+Math.round(.15*fps))) : chunk.endFrame;
    return frame < end ? chunk : undefined;
  }

  function renderCaption(scene, frame, stripFormula = false, captionPhrases, options = {}) {
    const kinetic = options.reveal === 'word';
    const chunk = captionForFrame(scene, frame, captionPhrases, options.reveal, options.fps);
    const dock = document.getElementById('caption-dock');
    dock.hidden = !chunk;
    dock.style.visibility = chunk ? '' : 'hidden';
    const mismatch = scene?.captionTiming === "asr" && chunk?.words.some(w => w.timestampOrigin === "estimated");
    dock.replaceChildren(...(chunk?.words ?? []).map(word => {
      const el = document.createElement('span');
      const highlight = !kinetic && scene.captionTiming !== "estimated" && !mismatch && scene.captionHighlight !== false && word.timestampOrigin !== 'estimated';
      el.className = 'cap-word' + (highlight && frame >= word.startFrame && frame < word.endFrame ? ' active' : '');
      el.dataset.wordId = word.id;
      el.textContent = stripFormula ? word.word.replaceAll('`', '') : word.word;
      if (kinetic) {
        const started = frame >= word.startFrame;
        const duration = Math.max(1, Math.min(6, word.endFrame-word.startFrame));
        const eased = 1 - (1 - Math.min(1, Math.max(0,(frame-word.startFrame)/duration))) ** 3;
        el.style.visibility = started ? '' : 'hidden';
        el.style.opacity = String(.18 + .82*eased);
        if (options.entrance === 'slide') el.style.transform = `translateY(${(1-eased)*.13}em)`;
        if (options.entrance === 'pop') el.style.transform = `scale(${.91+.09*eased})`;
        el.dataset.timing = word.timingEvidence ?? word.timestampOrigin ?? 'supplied';
      }
      return el;
    }));
  }

  global.StudioSceneRuntime = { updateMetrics, prepareVideo, updateTalkingHead, maskNeeded, maskInSync, cutawayInset, captionForFrame, renderCaption, captionOptions };
})(window);
