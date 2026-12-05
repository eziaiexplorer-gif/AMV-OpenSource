(function () {
  'use strict';
  const timeline = JSON.parse(document.getElementById('timeline-data').textContent);
  const faceSpecs = JSON.parse(document.getElementById('fonts-data').textContent);
  const stage = document.getElementById('stage');
  const root = document.getElementById('authored-motion');
  const { width, height } = timeline.safeZones;
  const artwork = window.StudioArtwork;
  const embedded = new URLSearchParams(location.search).has('amv-cutaway');
  const tracks = timeline.authoredMotion.tracks;
  const exposureBuffers = new WeakMap();
  const ease = {
    linear: t => t,
    smooth: t => t*t*(3-2*t),
    smoother: t => t*t*t*(t*(6*t-15)+10),
    in: t => t*t,
    out: t => t*(2-t),
  };
  if (typeof artwork?.paint !== 'function') throw new Error('Artwork must provide StudioArtwork.paint(context).');

  window.__TIMELINE = timeline;
  const ready = Promise.all(faceSpecs.map(async face => {
    const loaded = await document.fonts.load(face.weight + ' 36px "' + face.family + '"');
    return { ...face, loaded: loaded.some(font => font.status === 'loaded') };
  })).then(async faces => {
    window.__studioTypography = { profile: timeline.fontProfile, faces };
    await artwork.mount?.({ root, width, height, timeline });
  });

  function cubic(t, [x1, y1, x2, y2]) {
    if (t === 0 || t === 1) return t;
    const curve = (q, a, b) => q*(3*(1-q)*(a*(1-q)+b*q)+q*q);
    // Invert the time axis before evaluating the value axis.
    let low = 0, high = 1;
    for (let i = 0; i < 24; i++) {
      const mid = (low+high)/2;
      if (curve(mid,x1,x2) < t) low = mid;
      else high = mid;
    }
    return curve((low+high)/2,y1,y2);
  }

  function sampleTrack(name, frame) {
    if (!Object.hasOwn(tracks, name)) throw new Error('Unknown authored motion track: ' + name);
    const keys = tracks[name];
    const upper = keys.findIndex(key => key.frame > frame);
    if (upper === 0) return keys[0].value.slice();
    if (upper < 0) return keys.at(-1).value.slice();
    const [left, right] = [keys[upper-1], keys[upper]];
    const t = (frame-left.frame)/(right.frame-left.frame);
    const amount = Array.isArray(right.ease) ? cubic(t,right.ease) : ease[right.ease || 'smooth'](t);
    return left.value.map((value, i) => value + (right.value[i]-value)*amount);
  }

  function motionSample(frame) {
    return { frame, at: name => sampleTrack(name, frame) };
  }

  function expose(context, draw, frame, scene, {angle = 180, samples = 6} = {}) {
    if (!Number.isFinite(angle) || angle < 0 || angle > 360 || !Number.isInteger(samples) || samples < 1 || samples > 16) {
      throw new Error('Authored exposure needs a shutter angle from 0 to 360 and 1–16 samples.');
    }
    const { width, height } = context.canvas;
    context.save();
    try {
      context.resetTransform();
      context.clearRect(0, 0, width, height);
      context.globalAlpha = 1;
      context.globalCompositeOperation = 'source-over';
      if (!angle || samples === 1) {
        draw(context, motionSample(frame));
        return;
      }
      let sample = exposureBuffers.get(context);
      if (!sample || sample.canvas.width !== width || sample.canvas.height !== height) {
        sample = new OffscreenCanvas(width, height).getContext('2d');
        exposureBuffers.set(context, sample);
      }
      context.globalAlpha = 1 / samples;
      context.globalCompositeOperation = 'lighter';
      for (let i = 0; i < samples; i++) {
        const time = frame + ((i + .5) / samples - .5) * angle / 360;
        const bounded = Math.max(scene.startFrame, Math.min(scene.endFrame - 1, time));
        sample.clearRect(0, 0, width, height);
        sample.save();
        try { draw(sample, motionSample(bounded)); }
        finally { sample.restore(); }
        context.drawImage(sample.canvas, 0, 0);
      }
    } finally {
      context.restore();
    }
  }

  async function paint(frame) {
    await ready;
    const scene = timeline.scenes.find(s => s.startFrame <= frame && frame < s.endFrame);
    const fps = timeline.fps;
    const world = timeline.authoredMotion.world;
    const shot = world?.shots[scene.round - 1];
    if (shot) {
      const duration = Math.max(1, scene.endFrame - scene.startFrame - 1);
      const t = (frame - scene.startFrame) / duration;
      const eased = t * t * (3 - 2 * t);
      const zoom = shot.camera[0] + (shot.camera[1] - shot.camera[0]) * eased;
      root.style.transformOrigin = (100 * shot.focus[0]) + '% ' + (100 * shot.focus[1]) + '%';
      root.style.transform = 'scale(' + zoom + ')';
    }
    const motion = tracks ? { ...motionSample(frame),
      expose: (context, draw, options) => expose(context, draw, frame, scene, options) } : undefined;
    window.__amvTypeBounds = [];
    const visual = await artwork.paint({ root, width, height, timeline, scene, frame, fps, world, shot, motion,
                                         sceneFrame: frame - scene.startFrame, seconds: frame / fps });
    if (timeline.authoredMotion.three) window.__authoredThreeDiagnostics = visual;
    StudioSceneRuntime.renderCaption(timeline.authoredMotion.captions && !embedded ? scene : null, frame);
  }

  let preview = !window.__HEADLESS_RENDER && !embedded;
  window.seekToFrame = async (frame, fps = timeline.fps) => {
    preview = false;
    if (!Number.isInteger(frame) || frame < 0 || frame >= timeline.totalFrames || fps !== timeline.fps) {
      throw new Error('Frame or frame rate is outside the authored timeline.');
    }
    await paint(frame);
  };

  if (preview) {
    const fit = () => { stage.style.transform = 'scale(' + Math.min(innerWidth / width, innerHeight / height) + ')'; };
    fit();
    addEventListener('resize', fit);
    const start = performance.now();
    async function tick(now) {
      if (!preview) return;
      const frame = Math.floor((now-start) * timeline.fps / 1000) % timeline.totalFrames;
      await paint(frame);
      if (preview) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }
})();
