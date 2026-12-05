const { spawnSync } = require('child_process');
const { isDeepStrictEqual } = require('node:util');
const { validateOverrides, inspectDesign } = require('./design_gate');
const bt709Tags = 'setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709';

function probe(filename) {
  const result = spawnSync('ffprobe', ['-v', 'error', '-show_streams', '-show_format', '-of', 'json', filename], { encoding: 'utf8' });
  if (result.error || result.status !== 0) throw new Error(`ffprobe failed for ${filename}: ${result.error?.message || result.stderr}`);
  const data = JSON.parse(result.stdout);
  if (!(Number(data.format?.duration) > 0)) throw new Error(`Media has no positive duration: ${filename}`);
  return data;
}

function validateTimeline(timeline) {
  if (!Number.isInteger(timeline.fps) || timeline.fps < 1 || timeline.fps > 120) throw new Error('Invalid timeline fps');
  if (!Number.isInteger(timeline.totalFrames) || timeline.totalFrames < 1) throw new Error('Invalid timeline totalFrames');
  if (!Array.isArray(timeline.scenes) || !timeline.scenes.length) throw new Error('Timeline has no scenes');
  if (Math.abs(timeline.durationSeconds - timeline.totalFrames / timeline.fps) > 1e-5) throw new Error('Timeline duration does not match frame count');
  let cursor = 0;
  for (const scene of timeline.scenes) {
    if (scene.startFrame !== cursor || !Number.isInteger(scene.endFrame) || scene.endFrame <= cursor) throw new Error('Timeline scenes are not positive and contiguous');
    let previous = scene.startFrame;
    for (const word of scene.wordTokens || []) {
      if (!Number.isInteger(word.startFrame) || !Number.isInteger(word.endFrame) || word.startFrame < previous || word.endFrame <= word.startFrame || word.endFrame > scene.endFrame) throw new Error('Caption word outside its scene or unordered');
      previous = word.startFrame;
    }
    if (JSON.stringify((scene.captionChunks || []).flatMap(c => c.words)) !== JSON.stringify(scene.wordTokens || [])) throw new Error('Stale caption chunks');
    for (const chunk of scene.captionChunks || []) {
      if (!chunk.words?.length || chunk.startFrame !== chunk.words[0].startFrame || chunk.endFrame !== chunk.words.at(-1).endFrame) throw new Error('Stale caption chunk boundaries');
    }
    cursor = scene.endFrame;
  }
  if (cursor !== timeline.totalFrames) throw new Error('Timeline totalFrames does not match scenes');
  if (Object.hasOwn(timeline, 'authoredMotion') || timeline.compositionMode === 'authored') {
    const work = timeline.authoredMotion;
    if (timeline.compositionMode !== 'authored' || timeline.stylePreset !== 'AUTHORED' ||
        !work || work.version !== 1 || work.source !== 'artwork/artwork.js' ||
        !['narration','sfx'].includes(timeline.audioMode) || work.captions !== (timeline.audioMode === 'narration') ||
        timeline.scenePlan || timeline.sourceVideo) throw new Error('Invalid authored motion contract');
    for (const scene of timeline.scenes) {
      if (!work.captions && scene.wordTokens?.length) throw new Error('Authored captions require supplied narration');
      if (work.captions && (scene.captionTiming !== 'supplied' || !scene.wordTokens?.length)) {
        throw new Error('Authored captions require supplied narration words');
      }
    }
  }
  const zone = timeline.safeZones || {};
  if (![zone.width, zone.height].every(n => Number.isInteger(n) && n >= 2 && n % 2 === 0)) throw new Error('Invalid or odd stage dimensions');
  const [left,right,top,bottom] = ['left','right','top','bottom'].map(k => zone[k] ?? 0);
  if (![left,right,top,bottom].every(n => Number.isFinite(n) && n >= 0) ||
      left + right >= zone.width || top + bottom >= zone.height) throw new Error('Invalid stage safe area');
  validateOverrides(timeline.design?.overrides ?? [], timeline.totalFrames);
}

function spokenBeatsMatch(beats, entry, words, metrics) {
  if (!Array.isArray(beats) || beats.length !== entry.beats.length) return false;
  const labelKey = word => word.toLowerCase().replace(/^[^\p{L}\p{N}_]+|[^\p{L}\p{N}_]+$/gu, '');
  const metricKey = word => word.toLowerCase().replace(/^[([{"]+|[.,;:!?)\]}"]+$/g, '');
  const sentenceEnd = word => /[.?!]["\])]*$/.test(word);
  let cursor = 0;
  function find(phrase, key) {
    const terms = phrase.split(/\s+/).map(key);
    const position = words.findIndex((_, i) => i >= cursor &&
      terms.every((term, j) => words[i+j] && term === key(words[i+j].word)));
    if (position >= 0) cursor = position + terms.length;
    return position;
  }
  const timedValue = entry.intent === 'focus' || entry.intent === 'compare';
  return beats.every((beat, i) => {
    if (beat?.label !== entry.beats[i] || (i > 0 && beat.frame <= beats[i-1].frame)) return false;
    let start = find(beat.label, labelKey);
    if (start < 0) return false;
    if (timedValue) {
      const raw = metrics?.[i]?.raw;
      if (typeof raw !== 'string' || !raw.trim()) return false;
      const afterLabel = cursor - 1;
      start = find(raw, metricKey);
      if (start < 0 || words.slice(afterLabel, start).some(token => sentenceEnd(token.word))) return false;
    }
    return beat.frame === words[start].startFrame;
  });
}

function validateBlueprint(timeline, embedded, sidecar) {
  const hasScenePlan = Object.hasOwn(timeline, 'scenePlan');
  if (!embedded && !hasScenePlan) return;
  if (!embedded || !sidecar || !isDeepStrictEqual(embedded, sidecar)) {
    throw new Error('HTML contains a stale visual blueprint; rebuild the project from its original inputs and scene plan');
  }
  if (!hasScenePlan) return;

  const styles = {'DOC-06': 'chrono-relief-documentary', 'BENTO-07': 'tilted-bento-grid'};
  const plan = timeline.scenePlan;
  if (![1, 2].includes(plan?.version) || Object.keys(plan).length !== 2 || !Array.isArray(plan.scenes)
      || !Object.hasOwn(styles, timeline.stylePreset)) {
    throw new Error('Invalid scene plan in timeline; rebuild from a DOC-06/BENTO-07 scene plan');
  }
  const roundIds = new Set(timeline.scenes.map(scene => scene.round));
  const directed = plan.version === 2;
  const intents = {'DOC-06': {route: 'spoken-route', sequence: 'spoken-sequence'}, 'BENTO-07': {focus: 'spoken-metric', compare: 'bar-chart'}};
  const counts = {route:[2,3], sequence:[2,3], focus:[1,1], compare:[2,4]};
  const overrides = new Map();
  for (const entry of plan.scenes) {
    const required = directed ? ['round', 'style', 'intent', 'beats'] : ['round', 'style'];
    if (!entry || !required.every(key => Object.hasOwn(entry, key))
        || Object.keys(entry).some(key => !required.includes(key) && (!directed || key !== 'title'))
        || !Number.isInteger(entry.round) || !roundIds.has(entry.round)
        || overrides.has(entry.round) || !Object.hasOwn(styles, entry.style)) {
      throw new Error('Invalid or duplicate scene plan round in timeline; rebuild the project');
    }
    if (directed) {
      if (Object.hasOwn(entry, 'title') && (typeof entry.title !== 'string' || entry.title !== entry.title.trim()
          || !/^[^\x00-\x1f\x7f]{1,45}$/u.test(entry.title))) throw new Error('Invalid scene title');
      const [min, max] = Object.hasOwn(counts, entry.intent) ? counts[entry.intent] : [1, 0];
      if (!Object.hasOwn(intents[entry.style], entry.intent) || !Array.isArray(entry.beats)
          || entry.beats.length < min || entry.beats.length > max
          || entry.beats.some(label => typeof label !== 'string' || label.trim() !== label ||
              !/^[\p{L}\p{N}_][\p{L}\p{N}_ -]{0,31}$/u.test(label))) {
        throw new Error('Invalid scene intent or beats; rebuild the project');
      }
    }
    overrides.set(entry.round, entry);
  }
  if (directed && overrides.size !== roundIds.size) throw new Error('Scene plan needs a treatment per round');
  const rounds = sidecar.scenes;
  if (sidecar.archetype?.id !== timeline.stylePreset || !Array.isArray(rounds) || rounds.length !== timeline.scenes.length) {
    throw new Error('Visual blueprint does not match the project style or number of rounds; rebuild the project');
  }
  for (const [index, scene] of timeline.scenes.entries()) {
    const planned = rounds[index];
    if (!planned || planned.round !== scene.round || planned.startFrame !== scene.startFrame || planned.endFrame !== scene.endFrame) {
      throw new Error('Visual blueprint round ' + scene.round + ' timing does not match timeline; rebuild the project');
    }
    const entry = overrides.get(scene.round);
    const style = entry?.style ?? timeline.stylePreset;
    if (planned.renderStyle !== style || planned.visualPlan?.style !== style || planned.layoutMode !== styles[style]
        || !isDeepStrictEqual(planned.visualPlan, scene.visualPlan)) {
      throw new Error('Visual blueprint round ' + scene.round + ' style or visual plan does not match timeline; rebuild the project');
    }
    const metrics = planned.detectedMetrics;
    const validChart = Array.isArray(metrics) && metrics.length >= 2 && metrics.length <= 4 &&
      typeof metrics[0]?.unit === 'string' && Boolean(metrics[0].unit) &&
      metrics.every(metric => Number.isFinite(metric?.value) && Number.isFinite(metric.baseValue) && metric.unit === metrics[0].unit);
    let treatment = style === 'DOC-06' ? 'documentary-map' : (validChart ? 'bar-chart' : 'feature-grid');
    if (directed) {
      if (entry.title && (scene.hookText !== entry.title || scene.uiCardText !== "")) {
        throw new Error("Visual blueprint has a stale title for round " + scene.round);
      }
      const design = planned.renderDesign;
      treatment = design ? intents[style][entry.intent] : 'feature-grid';
      if (design) {
        const beats = design.beats;
        if (design.intent !== entry.intent || !spokenBeatsMatch(beats, entry, scene.wordTokens || [], metrics) ||
            (entry.intent === 'compare' && (!validChart || beats.length !== metrics.length)) ||
            (entry.intent === 'focus' && (metrics?.length !== 1 || !metrics[0].unit))) {
          throw new Error('Visual blueprint has invalid spoken beats for round ' + scene.round);
        }
      }
    }
    const paletteKeys = ['bgPrimary', 'bgSecondary', 'textPrimary', 'accentHero', 'accentContender', 'accentWarning'];
    if (planned.renderTreatment !== treatment || !paletteKeys.every(key => /^#[\da-f]{6}$/i.test(planned.palette?.[key] ?? ''))) {
      throw new Error('Visual blueprint round ' + scene.round + ' has an invalid treatment or palette; rebuild the project');
    }
  }
}

function sampleFrames(timeline, endFrame = timeline.totalFrames, startFrame = 0) {
  const frames = [];
  for (const scene of timeline.scenes) {
    const start = Math.max(scene.startFrame, startFrame);
    const end = Math.min(scene.endFrame, endFrame);
    if (start >= end) continue;
    const entrance = Math.min(start + 15, end - 1);
    const density = chunk => chunk.words.reduce((sum,word) => sum + word.word.length, 0);
    const dense = (scene.captionChunks ?? []).filter(c => c.startFrame < end && c.endFrame > start)
      .reduce((best,chunk) => !best || density(chunk) > density(best) ? chunk : best, null);
    const denseFrame = dense ? Math.min(end-1, Math.max(start, dense.endFrame-1)) : start;
    const detail = denseFrame > entrance && denseFrame < end-1 ? denseFrame : Math.floor((start+end)/2);
    frames.push(start, entrance, detail, end-1);
  }
  for (const shot of timeline.talkingHead?.shotPlan?.broll || []) {
    const start = Math.max(shot.startFrame, startFrame);
    const end = Math.min(shot.endFrame, endFrame);
    if (start < end) frames.push(start, end - 1);
  }
  const plan = timeline.talkingHead?.shotPlan;
  if (plan?.version === 2) {
    for (const beat of [...plan.treatments, ...plan.cues]) {
      const start = Math.max(beat.startFrame, startFrame), end = Math.min(beat.endFrame, endFrame);
      if (start < end) frames.push(Math.floor((start + end) / 2));
    }
    for (const gesture of plan.gestureBindings ?? []) if (gesture.enabled) {
      for (const frame of [gesture.triggerFrame, gesture.apexFrame, gesture.releaseFrame]) {
        if (Number.isInteger(frame) && frame >= startFrame && frame < endFrame) frames.push(frame);
      }
    }
  }
  return [...new Set(frames)];
}

async function inspectFrame(page, frame, fps) {
  const { designProbe, overrides, ...result } = await page.evaluate(async ({ frame, fps }) => {
    await window.seekToFrame(frame, fps);
    const issues = [];
    for (const face of window.__studioTypography?.faces || []) {
      if (!face.loaded) issues.push(`Font failed to load: ${face.family} weight ${face.weight}`);
    }
    const visible = el => {
      if (!el) return false;
      for (let node = el; node; node = node.parentElement) {
        const style = getComputedStyle(node);
        if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) < 0.01) return false;
      }
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    };
    const timeline = window.__TIMELINE;
    const scene = timeline?.scenes.find(s => frame >= s.startFrame && frame < s.endFrame);
    const header = document.querySelector('#main-headline');
    const authored = timeline?.authoredMotion;
    const three = authored?.three ? window.__authoredThreeDiagnostics : undefined;
    const tracking = window.__trackingDiagnostics;
    const plan = timeline?.talkingHead?.shotPlan;
    const pictureIndex = plan?.broll.findIndex(s => s.enabled !== false && frame >= s.startFrame && frame < s.endFrame) ?? -1;
    const mayHideTitle = Boolean(tracking?.composition || pictureIndex >= 0 || plan && tracking?.foreground?.titleVisible);
    const decision = timeline?.talkingHead?.editDecisions.find(d => frame >= d.startFrame && frame < d.endFrame);
    const captionOnly = ['captions','explicit'].includes(decision?.direction?.treatment) && scene?.hookText === '';
    const trackedTitle = visible(document.querySelector('#head-hook')) && document.querySelector('#head-hook').textContent === scene?.hookText;
    if (header && !mayHideTitle && !captionOnly && !trackedTitle && (!header.textContent.trim() || (!visible(header) && (!scene || frame > scene.startFrame)))) issues.push('Headline is hidden or empty');
    if (scene && !authored && header?.textContent !== scene.hookText) issues.push('Displayed headline does not match the scene');
    if (scene && !authored && document.getElementById('sub-headline')?.textContent !== scene.uiCardText) issues.push('Displayed subtitle does not match the scene');
    const dock = document.querySelector('#caption-dock');
    const captionForFrame = window.StudioSceneRuntime?.captionForFrame;
    if (authored) {
      const surface = document.getElementById('authored-motion');
      const hasArtwork = [...(surface?.querySelectorAll('[data-motion-object]') || [])].some(el => {
        if (!visible(el)) return false;
        const bounds = el.getBoundingClientRect();
        return bounds.bottom > 0 && bounds.top < innerHeight && bounds.right > 0 && bounds.left < innerWidth;
      });
      if (!visible(surface) || !hasArtwork) issues.push('Missing visible authored artwork');
      if (!dock || typeof captionForFrame !== 'function') issues.push('Missing authored caption runtime');
      if (authored.three && (three?.backend !== 'three-webgl2' || !(three.triangles > 0))) {
        issues.push('Authored Three.js drew no WebGL2 mesh');
      }
    }
    const reveal = window.StudioSceneRuntime?.captionOptions?.(scene,frame,plan,fps)?.reveal;
    const captionExpected = captionForFrame ? captionForFrame(scene, frame, plan?.captionPhrases, reveal, fps) : scene?.wordTokens?.length;
    if (captionExpected && (!visible(dock) || !dock.textContent.trim())) issues.push('Captions are hidden or empty');
    if (captionForFrame && !captionExpected && visible(dock) && dock.textContent.trim()) issues.push('Caption appears outside its timed phrase');
    if ((timeline?.scenePlan || authored || plan?.version === 2 || reveal === 'word') && captionExpected?.words && dock) {
      const words = [...dock.querySelectorAll('.cap-word')];
      const stripFormula = window.__BLUEPRINT?.archetype?.id === 'D5';
      const phraseEstimate = scene.captionTiming === "asr" && captionExpected.words.some(w => w.timestampOrigin === "estimated");
      const mismatched = words.length !== captionExpected.words.length || words.some((el, i) => {
        const word = captionExpected.words[i];
        const expectedText = stripFormula ? word.word.replaceAll('`', '') : word.word;
        const active = reveal !== 'word' && !phraseEstimate && scene.captionHighlight !== false && word.timestampOrigin !== 'estimated' &&
          word.startFrame <= frame && frame < word.endFrame;
        const hiddenEarly = getComputedStyle(el).visibility === 'hidden';
        return el.textContent !== expectedText || el.classList.contains('active') !== active ||
          (reveal === 'word' && hiddenEarly !== (frame < word.startFrame));
      });
      if (mismatched) issues.push('Caption words or active word do not match the timed phrase');
    }
    if (document.body.dataset.thMode === 'speaker' && captionExpected && dock) {
      const measure = document.createElement('canvas').getContext('2d');
      for (const word of dock.querySelectorAll('.cap-word')) {
        if (!word.classList.contains('phrase-accent')) continue;
        const style = getComputedStyle(word);
        measure.font = [style.fontStyle,style.fontWeight,style.fontSize,style.fontFamily].join(' ');
        const ink = measure.measureText(word.textContent);
        if (ink.actualBoundingBoxLeft > parseFloat(style.paddingLeft)+1 ||
            ink.actualBoundingBoxRight-ink.width > parseFloat(style.paddingRight)+1) {
          issues.push('Italic caption ink exceeds its gradient paint area');
        }
      }
      const size = parseFloat(getComputedStyle(dock).fontSize);
      if (dock.offsetHeight > size*4.5) issues.push('Speaker phrase exceeds two readable lines; split this cue');
    }
    const textElements = [...document.querySelectorAll('h1,h2,h3,.header-subtitle,.telemetry-card,.bento-cell,#caption-dock,#talking-head-card,#head-hook,#foreground-title,.hand-callout,[data-motion-label],[data-amv-internal]')].filter(visible);
    const rect = value => ({left:value.left,top:value.top,right:value.right,bottom:value.bottom});
    const id = (el,index) => el.dataset.designId || el.id || `text-${index+1}`;
    const inkRects = el => {
      const range = document.createRange(); range.selectNodeContents(el);
      return [...range.getClientRects()].filter(r => r.width > 0 && r.height > 0).map(rect);
    };
    const containedBy = (inner, outer) => inner.left >= outer.left-2 && inner.top >= outer.top-2 &&
      inner.right <= outer.right+2 && inner.bottom <= outer.bottom+2;
    const linear = s => s <= .04045 ? s/12.92 : ((s+.055)/1.055)**2.4;
    const luminance = color => {
      const c = color.match(/^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/);
      return c ? [.2126,.7152,.0722].reduce((sum,weight,i) => sum+weight*linear(Number(c[i+1])/255),0) : null;
    };
    const labels = textElements.map((el,index) => {
      const bounds = el.getBoundingClientRect(), style = getComputedStyle(el);
      const role = el === dock ? 'caption' : el.matches('h1,#th-title,#foreground-title') ? 'headline' :
        el.dataset.designRole || 'body';
      const required = el.dataset.designFont;
      const clip = el.closest('[data-design-clip]');
      const clippedInk = clip && inkRects(el).some(r => !containedBy(r,clip.getBoundingClientRect()));
      const background = el.closest('[data-design-flat]');
      const fg = luminance(style.color);
      const bg = background ? luminance(getComputedStyle(background).backgroundColor) : null;
      return { id:id(el,index), rect:rect(bounds), text:el.textContent, role,
        size:el instanceof SVGTextElement ? Math.min(parseFloat(style.fontSize),bounds.height) : parseFloat(style.fontSize),
        container:el.matches('.telemetry-card,.bento-cell'),
        clipped: Boolean(clippedInk || el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2),
        missingFont:required && (![...document.fonts].some(face => face.family.replace(/^['"]|['"]$/g,'') === required && face.status==='loaded') ||
          style.fontFamily.split(',')[0].replace(/^['"]|['"]$/g,'').trim()!==required) ? required : null,
        internal:el.hasAttribute('data-amv-internal'),
        ...(fg !== null && bg !== null && getComputedStyle(background).backgroundImage === 'none' ?
          {contrast:Math.round((Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05)*100)/100} : {}) };
    });
    const pairs = [];
    const blocks = [...document.querySelectorAll('.safe-header-stack,#style-widget,.caption-dock,#talking-head-card,#head-hook,.hand-callout')].filter(visible);
    for (let i = 0; i < blocks.length; i++) for (let j = i + 1; j < blocks.length; j++) {
      const a = blocks[i], b = blocks[j];
      pairs.push([{id:id(a,i),rect:rect(a.getBoundingClientRect())},{id:id(b,j),rect:rect(b.getBoundingClientRect())}]);
    }
    const authoredLabels = textElements.filter(el => el.hasAttribute('data-motion-label'));
    for (const [index,a] of authoredLabels.entries()) for (const b of authoredLabels.slice(index+1)) {
      if (!a.contains(b) && !b.contains(a)) pairs.push([labels[textElements.indexOf(a)],labels[textElements.indexOf(b)]]);
    }
    const canvasLabels = authored ? window.__amvTypeBounds ?? [] : [];
    if (authored && visible(dock) && textElements.includes(dock)) {
      for (const label of [...authoredLabels.map(el => labels[textElements.indexOf(el)]),...canvasLabels]) {
        pairs.push([label,labels[textElements.indexOf(dock)],'Authored label overlaps the caption']);
      }
    }
    for (const [index,a] of canvasLabels.entries()) for (const b of canvasLabels.slice(index+1)) pairs.push([a,b]);
    labels.push(...canvasLabels);
    const video = document.getElementById('source-video');
    const foregroundDrawn = tracking?.foreground?.drawn;
    const cutaway = pictureIndex >= 0 && plan.broll[pictureIndex].project;
    const covered = cutaway && plan.broll[pictureIndex].layout === 'cutaway' && !window.StudioSceneRuntime.cutawayInset(plan.broll[pictureIndex],frame);
    if (!covered && timeline?.sourceVideo && ((!visible(video) && !foregroundDrawn) || video.readyState < 2 || video.error || !video.videoWidth)) issues.push('Source video frame is missing or undecodable');
    if (!covered && video && Math.abs(video.currentTime - Math.min(frame / fps, video.duration - 0.001)) > 1 / fps) issues.push('Source video is out of sync');
    if (pictureIndex >= 0) {
      const picture = document.getElementById('broll-' + pictureIndex);
      const shot = plan.broll[pictureIndex];
      const time = (shot.offsetFrame + frame - shot.startFrame) / fps;
      if (cutaway) {
        const state = window.__authoredCutaway;
        const expected = Math.floor((shot.offsetFrame + frame-shot.startFrame)*cutaway.fps/fps);
        if (!visible(picture) || !visible(picture.querySelector('iframe')) || state?.file !== cutaway.file || state.frame !== expected) {
          issues.push('Authored cutaway is missing or out of sync');
        }
      } else if (!visible(picture) || picture.error || picture.readyState < 2 || Math.abs(picture.currentTime - time) > 1 / fps) {
        issues.push('B-roll is missing or out of sync');
      }
    }
    const v2NeedsMask = plan?.version === 2 && window.StudioSceneRuntime.maskNeeded(plan, frame);
    if (v2NeedsMask && (!foregroundDrawn || !visible(document.getElementById('foreground-cutout')))) issues.push('Required foreground is not composited');
    if (v2NeedsMask || plan?.version !== 2 && timeline?.sourceVideo?.foregroundMask) {
      const mask = document.getElementById('foreground-mask');
      if (!mask || mask.error || mask.readyState < 2 || !mask.videoWidth) issues.push('Foreground mask is missing or undecodable');
      else if (timeline.sourceVideo.foregroundMaskInfo?.sourceStartFrame !== undefined
          ? !window.StudioSceneRuntime.maskInSync(mask.currentTime, video.currentTime, timeline.sourceVideo.foregroundMaskInfo, 1/fps)
          : Math.abs(mask.currentTime - video.currentTime) > 1 / fps) issues.push('Foreground mask is out of sync');
    }
    if (scene && !authored && !timeline.sourceVideo) {
      const visual = window.__visualDiagnostics;
      const planned = window.__BLUEPRINT?.scenes.find(s => s.round === scene.round);
      const treatment = timeline.scenePlan ? planned?.renderTreatment : undefined;
      const style = timeline.scenePlan ? planned?.renderStyle : window.__BLUEPRINT?.archetype.id;
      if (!visible(document.getElementById(visual?.surface || 'offline-canvas')) || !visual || visual.renderer !== style || visual.primitives < 1) issues.push('Style illustration is missing');
      if (treatment && visual?.treatment !== treatment) issues.push('Scene treatment does not match the blueprint');
      issues.push(...(visual?.violations || []));
      for (const label of visual?.labels || []) {
        const r = visual.region;
        if (label.left < r.x-2 || label.right > r.x+r.w+2 || label.top < r.y-2 || label.bottom > r.y+r.h+2) issues.push(`Illustration label clipped: ${label.text}`);
        if (label.fontSize < 16) issues.push(`Illustration label too small: ${label.text}`);
      }
      const expected = planned?.detectedMetrics || [];
      if (treatment === 'bar-chart' || treatment === 'spoken-metric') {
        if (visual?.metrics?.length !== expected.length || expected.some((metric, index) => {
          const shown = visual.metrics[index];
          const wanted = metric.prefix + Number(metric.value).toLocaleString(metric.locale ?? 'id-ID', { minimumFractionDigits: metric.decimals, maximumFractionDigits: metric.decimals }) + metric.suffix;
          return shown?.text !== wanted || shown.target !== metric.value;
        })) issues.push('Chart measurements do not match the script');
      }
      const revealEnd = scene.startFrame + Math.min(8, Math.floor((scene.endFrame - scene.startFrame) * .1)) + Math.max(1, Math.min(40, Math.floor((scene.endFrame - scene.startFrame) * .35)));
      if (!treatment && frame >= revealEnd) {
        for (const [index, metric] of expected.slice(0, 2).entries()) {
          const el = document.getElementById(`val-${index ? 'b' : 'a'}`);
          const wanted = metric.prefix + Number(metric.value).toLocaleString(metric.locale ?? 'id-ID', { minimumFractionDigits: metric.decimals, maximumFractionDigits: metric.decimals }) + metric.suffix;
          if (!visible(el) || el.textContent !== wanted) issues.push(`Metric does not match script: ${metric.raw}`);
        }
      }
    }
    if (timeline?.sourceVideo && tracking?.headBounds) {
      for (const box of tracking.boxes) {
        const head = tracking.headExclusion ?? tracking.headBounds;
        if (Math.min(box.right,head.right) > Math.max(box.left,head.left) && Math.min(box.bottom,head.bottom) > Math.max(box.top,head.top)) issues.push(`Tracking overlay covers face: ${box.id}`);
      }
    }
    if (!authored && !textElements.length && !visible(video) && !visible(document.getElementById('foreground-cutout')) &&
        pictureIndex < 0 && !window.__visualDiagnostics?.primitives) issues.push('Scene contains no visible content');
    const captionInk = dock ? [...dock.querySelectorAll('.cap-word')].filter(visible).flatMap(inkRects) : [];
    const insert = plan?.cues?.some(cue => cue.insertLayout === 'stage' && tracking?.composition?.activeCues?.includes(cue.id));
    const fullCutaway = pictureIndex >= 0 && plan.broll[pictureIndex].layout === 'cutaway';
    const designProbe = {width:innerWidth,height:innerHeight,safe:timeline?.safeZones ?? {},labels,pairs,captionInk,
      face: !insert && !fullCutaway && !tracking?.composition?.wholeCut ? tracking?.headBounds : null,
      allowedHandles:timeline?.allowedHandles ?? [],authorizedCopy:scene?.narration ?? ''};
    return { frame, issues, videoTime: video?.currentTime ?? null, visual:window.__visualDiagnostics || null,
             designProbe, overrides:timeline?.design?.overrides ?? [],
             ...(cutaway ? {authoredCutaway:window.__authoredCutaway} : {}),
             ...(authored?.three && { three: three || null }),
             tracking:tracking || null,
             metrics: [...document.querySelectorAll('[data-metric-target]')].filter(visible).map(el => ({ target: el.dataset.metricTarget, text: el.textContent })) };
  }, { frame, fps });
  const designQuality = inspectDesign(designProbe, frame, overrides);
  result.issues.push(...designQuality.hardFails);
  return {...result,designQuality};
}

function validateExport(metadata, { width, height, fps, totalFrames }) {
  const video = metadata.streams?.find(s => s.codec_type === 'video');
  const audio = metadata.streams?.find(s => s.codec_type === 'audio');
  if (!video || !audio) throw new Error('Export must contain video and audio streams');
  if (video.width !== width || video.height !== height) throw new Error('Export resolution does not match timeline');
  const [numerator, denominator] = (video.avg_frame_rate || '0/1').split('/').map(Number);
  if (!denominator || Math.abs(numerator / denominator - fps) > 0.001) throw new Error('Export fps does not match timeline');
  if (Number(video.nb_frames) !== totalFrames) throw new Error('Export frame count does not match requested frames');
  const expected = totalFrames / fps;
  for (const duration of [Number(metadata.format?.duration), Number(video.duration), Number(audio.duration)]) {
    if (!Number.isFinite(duration) || Math.abs(duration - expected) > Math.max(0.08, 2 / fps)) throw new Error('Export duration does not match timeline');
  }
}

function validateExportEncoding(metadata) {
  const picture = metadata.streams.find(stream => stream.codec_type === 'video');
  const audio = metadata.streams.find(stream => stream.codec_type === 'audio');
  if (picture?.codec_name !== 'h264' || picture.pix_fmt !== 'yuv420p' || picture.sample_aspect_ratio !== '1:1' ||
      picture.color_range !== 'tv' || !['color_space', 'color_transfer', 'color_primaries'].every(key => picture[key] === 'bt709') ||
      audio?.codec_name !== 'aac' || Number(audio.sample_rate) !== 48000) {
    throw new Error('Export must use H.264 with square pixels and limited-range BT.709, plus 48 kHz AAC audio');
  }
}

module.exports = { probe, validateTimeline, validateBlueprint, sampleFrames, inspectFrame, validateExport, validateExportEncoding, bt709Tags };
