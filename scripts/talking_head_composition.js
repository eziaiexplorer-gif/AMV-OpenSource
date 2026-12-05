/* Edited-frame compositing for talking-head shot-plan v2. */
(function (global) {
  'use strict';
  const clamp = (x, min = 0, max = 1) => Math.max(min, Math.min(max, x));
  const mix = (a, b, t) => a + (b - a) * t;
  function ease(t, kind = 'ease') {
    if (kind === 'glide') return t*t*t*(10 + t*(6*t-15));
    if (kind === 'linear') return t;
    if (kind === 'out') return 1 - (1 - t) ** 3;
    return t * t * (3 - 2 * t);
  }
  const contains = (shot, frame) => shot.startFrame <= frame && frame < shot.endFrame;
  function cameraAt(shot, frame) {
    if (!shot?.keyframes) return {scale: global.StudioTrackingRuntime.cameraScaleAt(shot, frame), anchor: [.5, .5]};
    const to = shot.keyframes.findIndex(key => key.frame > frame);
    if (to < 1) return shot.keyframes[to === 0 ? 0 : shot.keyframes.length - 1];
    const a = shot.keyframes[to - 1], b = shot.keyframes[to];
    const t = ease((frame - a.frame) / (b.frame - a.frame), b.easing);
    return {scale: mix(a.scale, b.scale, t), openness: mix(a.openness ?? 0, b.openness ?? 0, t), anchor: a.anchor.map((v, i) => mix(v, b.anchor[i], t))};
  }

  function speakerRect(zone, ratio, camera, frame) {
    const {scale, anchor, openness = 0} = cameraAt(camera, frame);
    const w = mix(Math.max(zone.width, zone.height * ratio), Math.min(zone.width, zone.height * ratio), openness);
    const h = w/ratio;
    return {left:(zone.width-w)/2 - w*(scale-1)*anchor[0], top:(zone.height-h)/2 - h*(scale-1)*anchor[1],
      width:w*scale, height:h*scale};
  }

  function headExclusion(head, content) {
    if (!head) return null;
    const [x,y,w,h] = head.box;
    const crown = Math.min(head.crown?.[1] ?? y, y-.23*h);
    return {left:content.left+(x-.24*w)*content.width-12,
      right:content.left+(x+1.24*w)*content.width+12,
      top:content.top+Math.min(crown-.12*h,y-.38*h)*content.height-12,
      bottom:content.top+(y+1.12*h)*content.height+12};
  }

  const expand = (box, x, y = x) => ({left:box.left-x,top:box.top-y,right:box.right+x,bottom:box.bottom+y});
  function chapterPlacement(safe, heads, viewport, motionAndEffects) {
    if (heads.some(h => !h)) return null;
    const limit = Math.min(safe.bottom,...heads.map(h => h.top));
    const [w,h] = viewport;
    const width = Math.min(safe.right-safe.left,(limit-safe.top-motionAndEffects)*w/h);
    if (width < (safe.right-safe.left)*.53) return null;
    return {left:(safe.left+safe.right-width)/2,top:safe.top,width,height:width*h/w};
  }

  function stageHead(timeline, plan, frame) {
    const camera = plan.camera.find(c => contains(c,frame));
    const ratio = timeline.sourceVideo.width/timeline.sourceVideo.height;
    const pose = global.StudioTrackingRuntime.sampleAt(timeline.tracking,frame/timeline.fps);
    return headExclusion(pose.head,speakerRect(timeline.safeZones,ratio,camera,frame));
  }

  // Compile once per treatment on the edited clock. Reserve space for two lines,
  // including entrance travel, even when the current page has only one word.
  const captionLanes = new WeakMap();
  function elevatedCaptionLane(timeline, plan, shot, height, available) {
    if (!plan.productionStyle || available < 0 || timeline.safeZones.width >= timeline.safeZones.height) return null;
    const zone = timeline.safeZones;
    const overlap = cue => cue.enabled !== false && cue.startFrame < shot.endFrame && shot.startFrame < cue.endFrame;
    if (plan.broll.some(overlap)) return null;
    const occupied = [];
    for (const cue of plan.cues.filter(overlap)) {
      const binding = plan.gestureBindings?.find(b => b.enabled && b.requireDirection && b.cueId === cue.id);
      const asset = plan.assets[cue.assetId];
      if (!binding || !cue.handWidth || asset.template !== 'drawing') return null;
      const width = (zone.width-zone.left-zone.right)*cue.handWidth;
      const h = width*asset.viewBox[1]/asset.viewBox[0];
      const rows = placeGesture(timeline, plan, binding, width, h);
      for (const [f,[,y]] of rows) if (contains(shot,f)) occupied.push({top:y-16,bottom:y+h+16});
    }
    if (timeline.tracking?.backend !== 'mediapipe') return null;
    const ratio = timeline.sourceVideo.width/timeline.sourceVideo.height;
    let lanes = [.32,.26,.20,.14,.08,0].map(t => zone.top + t*available);
    let lowerBlocked = false;
    for (let f = shot.startFrame; lanes.length && f < shot.endFrame; f++) {
      const pose = global.StudioTrackingRuntime.sampleAt(timeline.tracking,f/timeline.fps);
      if (!pose.head) return null;
      const camera = plan.camera.find(c => contains(c,f));
      const content = speakerRect(zone,ratio,camera,f);
      const head = headExclusion(pose.head,content);
      lowerBlocked ||= head.bottom > zone.height-zone.bottom-height*.84;
      const handY = pose.hands.flatMap(h => [h.indexTip,h.palm,h.wrist].filter(Boolean))
        .filter(p => content.left+p[0]*content.width >= 0 && content.left+p[0]*content.width <= zone.width)
        .map(p => content.top+p[1]*content.height-24);
      const limit = Math.min(head.top-18,...handY.filter(y => y >= zone.top));
      lanes = lanes.filter(y => y+height <= limit);
    }
    return lowerBlocked ? lanes.find(y => occupied.every(box => y+height <= box.top || y >= box.bottom)) ?? null : null;
  }

  function captionLane(timeline, plan, shot, height) {
    if (captionLanes.has(shot)) return captionLanes.get(shot);
    const zone = timeline.safeZones;
    const tracking = timeline.tracking;
    const available = zone.height - zone.bottom - zone.top - height;
    let lanes = available >= 0 ? [.57, 1, 0].map(f => zone.top + f * available) : [];
    if (tracking?.backend !== 'mediapipe' || [...plan.cues,...plan.broll].some(c =>
      c.enabled && c.startFrame < shot.endFrame && shot.startFrame < c.endFrame)) lanes = [];
    const ratio = timeline.sourceVideo.width / timeline.sourceVideo.height;
    for (let f = shot.startFrame; lanes.length && f < shot.endFrame; f++) {
      const pose = global.StudioTrackingRuntime.sampleAt(tracking, f / timeline.fps);
      if (!pose.head) { lanes = []; break; }
      const camera = plan.camera.find(c => contains(c,f));
      const content = speakerRect(zone,ratio,camera,f);
      const obstacles = [headExclusion(pose.head,content)];
      for (const hand of pose.hands) {
        const points = [hand.palm,hand.indexTip,hand.wrist].filter(Boolean);
        if (!points.length) continue;
        const ys = points.map(p => content.top + p[1]*content.height);
        const margin = .055 * content.height;
        obstacles.push({top:Math.min(...ys)-margin, bottom:Math.max(...ys)+margin});
      }
      lanes = lanes.filter(y => obstacles.every(box => y+height <= box.top || y >= box.bottom));
    }
    const top = lanes[0] ?? elevatedCaptionLane(timeline,plan,shot,height,available);
    captionLanes.set(shot,top);
    return top;
  }

  function effectInsets(element) {
    const css = getComputedStyle(element);
    const insets = [0,0,0,0];
    const add = (v, multiplier) => {
      const [x=0,y=0,blur=0,spread=0] = [...v.matchAll(/(-?[\d.]+)px/g)].map(m => Number(m[1]));
      const halo = Math.max(0,multiplier*blur+spread);
      [halo-x,halo-y,halo+x,halo+y].forEach((n,i) => { insets[i] += Math.max(0,n); });
    };
    const clean = s => s.replace(/rgba?\([^)]*\)/g,'');
    for (const shadow of clean(css.boxShadow).split(',')) {
      if (!shadow.includes('inset')) add(shadow,1.5);
    }
    for (const filter of clean(css.filter).matchAll(/(drop-shadow|blur)\(([^)]*)\)/g)) {
      if (filter[1] === 'drop-shadow') add(filter[2],3);
      else add('0px 0px '+filter[2],3);
    }
    return insets;
  }

  function paintedBounds(element) {
    const r = element.getBoundingClientRect();
    const [l,t,bx,by] = effectInsets(element);
    return {left:r.left-l,top:r.top-t,right:r.right+bx,bottom:r.bottom+by};
  }

  function connectorBounds(x, y, targetX, targetY) {
    return expand({left:Math.min(x,targetX),top:Math.min(y,targetY),
      right:Math.max(x,targetX),bottom:Math.max(y,targetY)},4);
  }

  function gestureCenter(hands, event) {
    const anchors = [];
    for (const id of event.hands) {
      const matches = hands.filter(hand => hand.id === id);
      if (matches.length !== 1 || !matches[0][event.anchor]) return null;
      anchors.push(matches[0][event.anchor]);
    }
    return [0,1].map(axis => anchors.reduce((sum, pt) => sum + pt[axis], 0) / anchors.length);
  }

  const placements = new WeakMap();
  function rayHits(box, x, y, dx, dy) {
    let near = 0, far = Infinity;
    for (const [position, step, low, high] of [[x,dx,box.left,box.right],[y,dy,box.top,box.bottom]]) {
      if (Math.abs(step) < 1e-6) {
        if (position < low || position > high) return false;
        continue;
      }
      const a = (low-position)/step, b = (high-position)/step;
      near = Math.max(near,Math.min(a,b));
      far = Math.min(far,Math.max(a,b));
    }
    return far >= near;
  }

  function placeGesture(timeline, plan, binding, width, height, effects = 0) {
    // Choose one trajectory for the entire observation. A later obstruction
    // cannot send a label to the other side on the next frame or reverse seek.
    if (placements.has(binding)) return placements.get(binding);
    const zone = timeline.safeZones;
    const ratio = timeline.sourceVideo.width/timeline.sourceVideo.height;
    const proposed = binding.offset;
    const travel = binding.requireDirection ? [1,.76,1.24].map(scale => proposed.map(v => v*scale)) :
      [proposed, [-proposed[0],proposed[1]], [0, -Math.max(.10,Math.abs(proposed[1]))]];
    for (const [dx,dy] of travel) {
      const path = new Map();
      for (let f=binding.triggerFrame; f<binding.endFrame; f++) {
        const camera = plan.camera.find(c => contains(c,f));
        const r = speakerRect(zone, ratio, camera, f);
        const pose = global.StudioTrackingRuntime.sampleAt(timeline.tracking,f/timeline.fps);
        const point = binding.target === 'pin' ? binding.pinnedAnchor : gestureCenter(pose.hands, binding.event);
        if (!point) break;
        const x = r.left + point[0]*r.width, y = r.top + point[1]*r.height;
        if (x < 0 || x > zone.width || y < 0 || y > zone.height) break;
        const left = clamp(x + dx*r.width-width/2,zone.left,zone.width-zone.right-width);
        const top = clamp(y + dy*r.height-height/2,zone.top,zone.height-zone.bottom-height);
        const box = expand({left,top,right:left+width,bottom:top+height},effects);
        if (binding.requireDirection && box.bottom > zone.height-zone.bottom-zone.height*.15) break;
        if (binding.requireDirection && !rayHits({left,top,right:left+width,bottom:top+height}, x,y,dx*r.width,dy*r.height)) break;
        const overlaps = other => global.StudioTrackingRuntime.overlaps(box,other,12);
        const head = headExclusion(pose.head,r);
        if (head ? overlaps(head) : timeline.tracking?.backend === 'mediapipe') break;
        const onHand = pose.hands.some(h => [h.indexTip,h.palm].some(pt => {
          if (!pt) return false;
          const px=r.left+pt[0]*r.width, py=r.top+pt[1]*r.height;
          return overlaps({left:px-7,top:py-7,right:px+7,bottom:py+7});
        }));
        if (onHand) break;
        const observed = gestureCenter(pose.hands,binding.event);
        const ax = observed && r.left+observed[0]*r.width, ay = observed && r.top+observed[1]*r.height;
        if (!observed || head && global.StudioTrackingRuntime.overlaps(connectorBounds(ax,ay,
          clamp(ax,left,left+width),clamp(ay,top,top+height)),head)) path.withoutConnector = true;
        path.set(f, [left,top]);
      }
      if (path.size === binding.endFrame-binding.triggerFrame) {
        placements.set(binding,path);
        return path;
      }
    }
    const empty = new Map();
    placements.set(binding,empty);
    return empty;
  }

  function frameComposition(plan, frame) {
    const shot = plan.treatments.find(item => contains(item, frame));
    const camera = plan.camera.find(item => contains(item, frame));
    const broll = plan.broll.find(item => item.enabled && contains(item, frame));
    const cues = plan.cues.filter(item => item.enabled && contains(item, frame));
    return {shot, camera, broll, cues};
  }

  const byId = id => document.getElementById(id);
  const pixel = n => n + 'px';
  const clip = (el, rect) => Object.assign(el.style, {
    inset: 'auto', left: pixel(rect.left), top: pixel(rect.top), width: pixel(rect.width), height: pixel(rect.height),
  });
  function element(tag, className = '', value = '') {
    const el = document.createElement(tag);
    el.className = className;
    el.textContent = value;
    return el;
  }
  function label(value) {
    const el = element('span', 'th-step', value);
    el.dataset.motionLabel = '';
    return el;
  }

  function reset() {
    if (!document.body.dataset.thMode) return;
    byId('th-gesture-line').setAttribute('hidden','');
    byId('caption-dock').style.fontSize = '';
    byId('caption-dock').removeAttribute('data-editorial');
    byId('caption-dock').removeAttribute('data-display');
    byId('caption-dock').removeAttribute('data-tracked');
    delete document.body.dataset.thMode;
    delete document.body.dataset.thText;
    delete document.body.dataset.thCaption;
    delete document.body.dataset.thProduction;
    for (const id of ['th-background', 'th-title', 'th-depth-line', 'th-gesture-line',
      'th-layer-background', 'th-layer-behind-subject', 'th-layer-front']) byId(id).hidden = true;
    byId('source-video').removeAttribute('style');
    byId('foreground-cutout')?.removeAttribute('style');
    for (const media of document.querySelectorAll('.broll')) media.removeAttribute('style');
    byId('header-stack').style.visibility = '';
  }

  const contents = new WeakMap();
  const chapters = new WeakMap();
  async function showCue(host, asset, cue, horizontal) {
    let live = contents.get(host);
    if (live?.cue === cue.id && live.horizontal === horizontal) return live;
    host.replaceChildren();
    live = {cue: cue.id, horizontal};
    if (asset.template === 'drawing') {
      const ns = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('viewBox', '0 0 ' + asset.viewBox.join(' '));
      const moving = [];
      for (const layer of asset.layers) {
        const g = document.createElementNS(ns, 'g');
        for (const shape of layer.shapes) {
          const el = document.createElementNS(ns, shape.tag);
          for (const [key, value] of Object.entries(shape.attrs)) el.setAttribute(key, value);
          el.textContent = shape.text || '';
          g.append(el);
        }
        svg.append(g);
        if (layer.motion) moving.push([g, layer.motion]);
      }
      host.append(svg);
      live.paint = progress => {
        for (const [group, m] of moving) {
          const t = ease(clamp((progress - m.start) / (m.end - m.start)));
          group.setAttribute('transform', 'translate(' + t * m.dx + ' ' + t * m.dy + ')');
          if (m.fade) group.setAttribute('opacity', t);
        }
      };
    } else if (asset.template === 'edit-layers') {
      const view = element('div', 'th-layer-view');
      const steps = element('div', 'th-layer-labels');
      steps.append(...asset.steps.map(label));
      host.append(view, steps);
      const { mountEditLayers } = await import('./talking_head_layers.mjs');
      live.draw = mountEditLayers(view, asset.steps.length);
    } else {
      const card = element('div', horizontal ? 'th-process th-horizontal' : 'th-process');
      for (const [index, step] of asset.steps.entries()) {
        if (horizontal && index) card.append(element('span', 'th-connector', '→'));
        card.append(label(step));
      }
      host.append(card);
    }
    contents.set(host, live);
    return live;
  }

  function fitDisplayCaption(dock, baseSize) {
    // All words, including future kinetic onsets, already occupy their final slots.
    // Keep the dock's physical size constant while scaling the glyphs inside it.
    const fits = () => dock.offsetHeight <= baseSize * 4.36 + 1 && dock.scrollWidth <= dock.clientWidth + 1;
    if (dock.hasAttribute('data-headline')) {
      if (dock.querySelector('.phrase-accent')) {
        if (fits()) return;
        dock.style.setProperty('--display-scale', '.91');
        if (fits()) return;
      }
      dock.removeAttribute('data-headline');
      dock.style.setProperty('--display-scale', '1');
    }
    for (const scale of [.91, .83, .75]) {
      if (fits()) return;
      dock.style.setProperty('--display-scale', String(scale));
    }
    if (!fits()) dock.setAttribute('data-display-plain', '');
  }

  const metrics = new Map();
  let measure;
  function paintCaption(dock, shot, chunk, frame, fps, baseSize) {
    const display = shot?.captionDesign === 'display';
    const editorial = display || shot?.captionDesign === 'editorial';
    if (display) {
      dock.removeAttribute('data-display-plain');
      dock.style.setProperty('--display-scale', '1');
    }
    const compare = text => (editorial ? text.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu,'') : text).toLowerCase();
    dock.style.fontSize = pixel(baseSize);
    dock.style.setProperty('--speaker-gradient-a', shot?.captionMotion?.gradient?.[0] || '#fcffdb');
    dock.style.setProperty('--speaker-gradient-b', shot?.captionMotion?.gradient?.[1] || '#c9fa79');
    dock.style.setProperty('--caption-travel', (shot?.captionMotion?.lift || 0) + 'em');
    const words = [...dock.children];
    if (!words.length) return;
    const accent = chunk?.accent ?? shot?.captionAccent;
    let selected = false;
    for (const word of words) {
      const match = Boolean(accent && compare(word.textContent) === compare(accent) && (!display || !selected));
      word.classList.toggle('phrase-accent', match);
      if (match) selected = true;
      if (!word.classList.contains('phrase-accent')) continue;
      const style = getComputedStyle(word);
      const font = [style.fontStyle, style.fontWeight, style.fontSize, style.fontFamily].join(' ');
      const key = font + '|' + word.textContent;
      if (!metrics.has(key)) {
        measure ||= document.createElement('canvas').getContext('2d');
        measure.font = font;
        const m = measure.measureText(word.textContent);
        const size = parseFloat(style.fontSize);
        if (metrics.size > 512) metrics.clear();
        metrics.set(key, [Math.max(size*.24, m.actualBoundingBoxLeft+3),
          Math.max(size*.30, m.actualBoundingBoxRight-m.width+3)]);
      }
      const [left,right] = metrics.get(key);
      word.style.setProperty('--ink-left',pixel(left));
      word.style.setProperty('--ink-right',pixel(right));
    }
    if (display) {
      fitDisplayCaption(dock, baseSize);
    } else {
      // Existing caption treatments preserve their original sizes and two-line fallback.
      if (dock.hasAttribute('data-headline') && dock.offsetHeight > baseSize*4.5) dock.removeAttribute('data-headline');
      for (let size = baseSize; size > baseSize*.72 && dock.offsetHeight > size*4.1; size -= 2) {
        dock.style.fontSize = pixel(size-2);
      }
    }
    const motion = shot?.captionMotion || (display && {enterMs:160, exitMs:105, staggerMs:18, lift:.115});
    dock.toggleAttribute('data-underline', motion?.accent === 'underline');
    if (dock.hasAttribute('data-kinetic')) {
      const lit = words.find(word => word.classList.contains('phrase-accent') && word.style.visibility !== 'hidden');
      dock.style.setProperty('--ink-reveal',lit?.style.opacity || '0');
      return;
    }
    if (!chunk || !motion) return;
    const start = display ? Math.max(chunk.startFrame,shot.startFrame) : chunk.startFrame;
    const end = display ? Math.min(chunk.endFrame,shot.endFrame) : chunk.endFrame;
    const length = Math.max(1,end-start);
    const enter = Math.min(length*.34, fps*motion.enterMs/1000);
    const exit = Math.min(length*.24, fps*motion.exitMs/1000);
    const curve = editorial ? 'glide' : 'out';
    const rise = ease(clamp((frame-start)/enter),curve);
    const rest = ease(clamp((end-frame)/exit));
    dock.style.setProperty('--ink-reveal',String(rise*rest));
    const spread = Math.min(enter * .5, fps * (motion.staggerMs || 0) / 1000 * (words.length-1));
    for (const [i,word] of words.entries()) {
      const delay = spread * i / Math.max(1,words.length-1);
      const wordRise = ease(clamp((frame-start-delay)/(enter-spread)), curve);
      word.style.opacity = String(editorial ? .48+.52*wordRise*rest : .66+.34*wordRise*rest);
      word.style.transform = 'translateY(' + ((1-wordRise)*motion.lift-(1-rest)*motion.lift*.45) +
        'em) scale(' + (.97 + .03*wordRise) + ')';
    }
  }

  async function update(timeline, frame) {
    const plan = timeline.talkingHead.shotPlan;
    const {shot, camera, broll, cues} = frameComposition(plan, frame);
    if (!shot && !camera && !broll && !cues.length) {
      reset();
      return false;
    }
    const mode = shot?.effectiveMode || 'clean';
    const body = document.body;
    const production = plan.productionStyle;
    const fullPortrait = mode === 'speaker' || Boolean(production && mode === 'smart-roto-hook');
    const speakerCaption = mode === 'speaker' || Boolean(production && shot);
    body.dataset.thMode = mode;
    body.dataset.thText = shot?.textStyle || 'lime';
    body.dataset.thCaption = speakerCaption ? 'speaker' : 'panel';
    if (production) body.dataset.thProduction = production;
    else delete body.dataset.thProduction;
    const video = byId('source-video'), mask = byId('foreground-mask'), cutout = byId('foreground-cutout');
    for (const id of ['header-stack', 'head-hook', 'hand-callout-0', 'hand-callout-1',
      'foreground-title', 'foreground-rule', 'talking-head-card']) {
      const el = byId(id);
      if (!el) continue;
      if (id === 'header-stack') el.style.visibility = 'hidden';
      else el.style.display = 'none';
    }
    const zone = timeline.safeZones;
    const p = zone.height > zone.width;
    const safe = {left: zone.left, top: zone.top, right: zone.width - zone.right, bottom: zone.height - zone.bottom};
    const safeWidth = safe.right - safe.left;
    const css = body.style;
    css.setProperty('--th-safe-left', pixel(zone.left));
    css.setProperty('--th-safe-right', pixel(zone.right));
    css.setProperty('--th-caption-size', pixel(p ? 48 : 35));
    css.setProperty('--th-title-size', pixel(p ? mode === 'smart-roto-hook' ? 155 : 115 : 86));
    css.setProperty('--th-step-size', pixel(p ? 32 : 25));
    byId('th-background').hidden = false;
    const fps = timeline.fps, elapsed = (frame - (shot?.startFrame ?? 0)) / fps;
    const remaining = ((shot?.endFrame ?? timeline.totalFrames) - frame) / fps;
    const transition = shot?.transition || 'settle';
    const enter = ease(clamp(elapsed / .38), 'out');
    const depthHero = Boolean(production && mode === 'smart-roto-hook');
    if (production === 'TH-02') {
      const progress = frame / Math.max(1, timeline.totalFrames - 1);
      css.setProperty('--th-stage-shift', Math.round(24 * ease(progress)) + '%');
      css.setProperty('--th-stage-hue', String(Math.round(mix(334, 263, ease(progress)))));
    }
    // Give the speaker its full portrait at both ends of a notebook beat.
    const notebook = mode === 'notebook-pip' ? ease(clamp(Math.min((elapsed - .38) / .5, (remaining - .15) / .6))) : 0;
    const dock = byId('caption-dock');
    const upperCaption = speakerCaption && shot?.captionBand === 'upper';
    const scene = timeline.scenes.find(s => contains(s,frame));
    const captionMode = global.StudioSceneRuntime.captionOptions(scene,frame,plan,fps);
    dock.toggleAttribute('data-kinetic',captionMode.reveal === 'word');
    dock.toggleAttribute('data-upper', upperCaption);
    dock.toggleAttribute('data-headline', speakerCaption && shot?.captionLayout === 'headline');
    dock.toggleAttribute('data-editorial', speakerCaption && shot?.captionDesign === 'editorial');
    const display = speakerCaption && shot?.captionDesign === 'display';
    dock.toggleAttribute('data-display', display);
    const stageScale = display ? (p ? zone.width : zone.height) / 1080 : 1;
    const baseSize = Math.max(16,(p ? 48 : 35) * stageScale * (shot?.captionScale || 1));
    dock.style.setProperty('--speaker-safe-top', pixel(safe.top));
    if (speakerCaption) {
      const chunk = global.StudioSceneRuntime.captionForFrame(scene, frame, plan.captionPhrases, captionMode.reveal, fps);
      const numerals = production === 'TH-05' && chunk ? [...dock.children].filter(word =>
        /^\p{N}+(?:[.,]\p{N}+)*%?[.!?]?$/u.test(word.textContent)) : [];
      for (const word of numerals) word.classList.add('th-numeral');
      paintCaption(dock, shot, chunk, frame, fps, baseSize);
      for (const word of numerals) {
        const onset = captionMode.reveal === 'word' ? chunk.words.find(token => token.id === word.dataset.wordId).startFrame : chunk.startFrame;
        const roll = ease(clamp((frame-onset)/(.23*fps)), 'out');
        word.style.transform = `translateY(${(1-roll)*.40}em) scale(${mix(.86,1,roll)})`;
        word.style.clipPath = `inset(0 0 ${(1-roll)*65}% 0)`;
      }
    } else {
      dock.style.fontSize = '';
      dock.removeAttribute('data-underline');
      for (const word of dock.children) word.classList.toggle('phrase-accent', Boolean(shot?.captionAccent &&
        word.textContent.toLowerCase() === shot.captionAccent.toLowerCase()));
    }
    const reserve = Math.ceil(baseSize * 5.2);
    const lane = fullPortrait && shot?.captionBand === 'tracked' ? captionLane(timeline,plan,shot,reserve) : null;
    dock.toggleAttribute('data-tracked',lane !== null && dock.offsetHeight <= reserve);
    if (lane !== null) dock.style.setProperty('--speaker-lane',pixel(lane));
    const caption = dock.getBoundingClientRect();
    const floor = caption.height && !upperCaption ? caption.top - 24 : safe.bottom - 8;
    const ratio = timeline.sourceVideo.width / timeline.sourceVideo.height;
    const fullWidth = p ? Math.min(zone.width - 60, safeWidth + 92) : Math.min(zone.width * .53, (floor - 60) * ratio);
    const compact = mode === 'editorial-split' || mode === 'paper-kinetic-whip';
    let w = mix(fullWidth, p ? safeWidth * .50 : fullWidth * .56, notebook);
    if (compact) w *= p ? .83 : .95;
    if (mode === 'smart-roto-hook') w = fullWidth;
    const fullLeft = p ? (zone.width - w) / 2 : safe.right - w;
    let x = mix(fullLeft, safe.right - w - 8, notebook);
    let y = p ? mix(compact ? 298 : 130, Math.min(645, floor - w / ratio - 12), notebook) : (floor - w / ratio) * .43;
    if (mode === 'smart-roto-hook') y = p ? 218 : 58;
    if (mode === 'paper-kinetic-whip' && transition === 'whip') {
      x += (1 - enter) * (p ? 53 : 38);
    }
    // One camera rectangle drives the footage, matte and all normalized anchors.
    const {scale, anchor, openness = 0} = cameraAt(camera, frame);
    const baseHeight = w / ratio;
    const content = fullPortrait ? speakerRect(zone,ratio,camera,frame) :
      {left: x-w*(scale-1)*anchor[0], top:y-baseHeight*(scale-1)*anchor[1],
       width:w*scale,height:baseHeight*scale};
    clip(video, content);
    const radius = mode === 'speaker' || mode === 'smart-roto-hook' ? '0px' : p ? '32px' : '22px';
    Object.assign(video.style, {transform: 'none', borderRadius: radius,
      boxShadow: mode === 'speaker' || mode === 'smart-roto-hook' ? 'none' : '0 18px 48px #07080b44',
      filter: 'none', opacity: '1', visibility: 'visible'});
    video.dataset.mode = mode;

    const pose = global.StudioTrackingRuntime.sampleAt(timeline.tracking, frame / fps);
    const point = pair => [content.left + pair[0] * content.width, content.top + pair[1] * content.height];
    let head = null;
    if (pose.head) {
      const [left, top, w, h] = pose.head.box;
      const [hx, hy] = point([left, top]);
      head = {left: hx, top: hy, right: hx + w * content.width, bottom: hy + h * content.height};
    }
    const exclusion = headExclusion(pose.head,content);
    const paper = byId('th-title');
    const depth = byId('th-depth-line');
    const behind = cues.some(c => c.layer !== 'front');
    const needsMask = mode === 'smart-roto-hook' || behind || broll?.layout === 'background';
    const wholeCut = broll?.layout === 'cutaway';
    let foreground = null;
    depth.hidden = true;
    if (cutout) cutout.style.display = 'none';
    if (broll) {
      const media = byId(`broll-${plan.broll.indexOf(broll)}`);
      if (broll.layout === 'pip') {
        const ratio = broll.project ? broll.project.width / broll.project.height : 1 / .57;
        const width = Math.min(safeWidth * (p ? .42 : .24), (floor-safe.top)*.45*ratio);
        const height = width / ratio;
        const corner = broll.pipCorner || 'lower-left';
        const left = corner.endsWith('right') ? safe.right - width - 8 : safe.left + 8;
        const top = corner.startsWith('upper')
          ? Math.max(safe.top + 10, upperCaption && caption.height ? caption.bottom + 18 : 0)
          : Math.max(safe.top, floor - height - 10);
        clip(media, {left, top, width, height});
      } else {
        media.removeAttribute('style');
        if (broll.apertureFrames) {
          const inset = global.StudioSceneRuntime.cutawayInset(broll,frame);
          media.style.clipPath = 'inset(' + inset + '% 0)';
        }
      }
      if (broll.project) {
        const child = media.querySelector('iframe');
        const {width,height} = broll.project;
        const scale = Math.min(media.clientWidth/width, media.clientHeight/height);
        Object.assign(child.style, {left:pixel((media.clientWidth-width*scale)/2),
          top:pixel((media.clientHeight-height*scale)/2), transform:'scale('+scale+')'});
      }
    }
    if (needsMask && !wholeCut) {
      if (!mask || mask.readyState < 2 || !cutout) throw new Error('An active shot requires a decoded foreground matte');
      if (!global.StudioSceneRuntime.maskInSync(mask.currentTime, video.currentTime, timeline.sourceVideo.foregroundMaskInfo, .5 / fps)) throw new Error('Foreground matte seek differs from the speaker');
      const guided = ['guided-frame-local','guided-flow','modnet-frame-local','modnet-stable'].includes(timeline.sourceVideo.foregroundMaskInfo?.refinement);
      const tracking = global.StudioTrackingRuntime;
      const holdouts = tracking.safeHoldouts(cues.flatMap(cue => cue.depthHoldouts || []), pose);
      tracking.drawMasked(cutout, video, mask, guided ? video.videoWidth : Math.min(video.videoWidth, 560), !guided, holdouts);
      clip(cutout, content);
      Object.assign(cutout.style, {display: 'block', borderRadius: radius});
      // Clip the keyed layer on its own clock, leaving the underlying artwork in motion.
      const exitFrames = broll?.subjectExitFrames;
      if (exitFrames) {
        const progress = clamp(1 - (broll.endFrame - 1 - frame) / exitFrames);
        const closed = 100 * progress * progress * (3 - 2 * progress);
        cutout.style.clipPath = 'inset(' + closed*broll.subjectExitY + '% 0 ' + closed*(1-broll.subjectExitY) + '% 0)';
      } else {
        cutout.style.clipPath = '';
      }
      // The plate under behind-subject artwork retains the original studio.
      // For background replacement it stays decoded but invisible.
      video.style.visibility = shot?.depthPlate === 'retain' && broll?.layout !== 'background' ? 'visible' : 'hidden';
      if (depthHero && production === 'TH-04' && shot?.depthPlate === 'retain') {
        video.style.filter = 'brightness(.58) saturate(.76) sepia(.20)';
      }
      foreground = {drawn: true, backend: timeline.sourceVideo.foregroundMaskInfo?.backend || 'mediapipe', titleVisible: false, holdouts: holdouts.length};
    }

    paper.hidden = !shot?.title || wholeCut;
    if (!paper.hidden) {
      const focus = shot.accent && (!shot.emphasis || (shot.emphasis.enabled && contains(shot.emphasis, frame)));
      const split = focus ? shot.title.indexOf(shot.accent) : -1;
      paper.replaceChildren(...(split < 0 ? [shot.title] : [shot.title.slice(0, split),
        element('span', 'th-accent', shot.accent), shot.title.slice(split + shot.accent.length)]));
      if (shot.gradient) {
        paper.style.setProperty('--th-a', shot.gradient[0]);
        paper.style.setProperty('--th-b', shot.gradient[1]);
      } else {
        paper.style.removeProperty('--th-a');
        paper.style.removeProperty('--th-b');
      }
      const maxWidth = depthHero ? safeWidth - 36 : p ? safeWidth - 40 : Math.min(safeWidth * .48, 740);
      const tx = Math.min(safe.right - maxWidth,
        safe.left + (p ? 20 : 8) + (transition === 'whip' ? (1 - enter) * 28 : 0));
      const ty = safe.top + (mode === 'smart-roto-hook' ? (p ? 196 : 72) : p ? 14 : 48) + (transition === 'settle' ? (1 - enter) * 15 : 0);
      Object.assign(paper.style, {left: pixel(tx), top: pixel(ty), width: pixel(maxWidth),
        zIndex: foreground && mode === 'smart-roto-hook' ? '4' : '9', opacity: '1', transform: '', fontSize: ''});
      if (foreground && mode === 'smart-roto-hook') {
        let lineTop = ty;
        if (depthHero) {
          const size = Math.min(p ? 174 : 135, maxWidth*1.37/Math.max(5, [...shot.title].length));
          const fade = ease(clamp(remaining/.24));
          paper.style.fontSize = pixel(size);
          const crown = head ? point(pose.head.crown || [pose.head.box[0], pose.head.box[1]])[1] : safe.top + zone.height*.19;
          lineTop = clamp(crown - paper.offsetHeight*.28, safe.top+24, safe.top+zone.height*.29);
          if (shot.depthTitlePosition === 'above-head') {
            const titleBottom = Math.min(crown, exclusion?.top ?? crown) - 24;
            lineTop = Math.max(safe.top + 12, Math.min(safe.top + zone.height*.105, titleBottom - paper.offsetHeight));
            paper.hidden = lineTop + paper.offsetHeight > titleBottom;
          }
          Object.assign(paper.style, {top:pixel(lineTop), opacity:String((.58+.42*enter)*fade),
            transform:`scale(${mix(.92,1,enter)})`});
        }
        depth.hidden = false;
        const depthTop = shot.depthTitlePosition === 'above-head' && head ? head.top + 16 : lineTop + paper.offsetHeight + 14;
        Object.assign(depth.style, {left: pixel(safe.left), top: pixel(depthTop),
          width: pixel(safeWidth * mix(.45, 1, enter))});
        foreground.titleVisible = !paper.hidden;
      }
    }

    const boxes = [], anchors = [], activeCues = [];
    const gestureLine = byId('th-gesture-line');
    gestureLine.setAttribute('hidden','');
    const blocked = [exclusion, !paper.hidden && !foreground ? paintedBounds(paper) : null,
      caption.height ? caption : null, broll?.layout === 'pip' ? byId(`broll-${plan.broll.indexOf(broll)}`).getBoundingClientRect() : null].filter(Boolean);
    const fits = rect => rect.left >= safe.left && rect.right <= safe.right && rect.top >= safe.top && rect.bottom <= floor;
    const collision = rect => blocked.some(other => global.StudioTrackingRuntime.overlaps(rect, other, 15));
    let three = null;
    for (const layer of ['background', 'behind-subject', 'front']) {
      const host = byId('th-layer-' + layer);
      host.hidden = true;
      const cue = cues.find(item => item.layer === layer);
      if (!cue || (wholeCut && layer !== 'front')) continue;
      host.style.transform = '';
      host.classList.toggle('th-insert', cue.placement === 'insert');
      host.classList.toggle('th-chapter', cue.insertLayout === 'chapter');
      host.classList.toggle('th-insert-stage', cue.insertLayout === 'stage');
      const horizontal = cue.placement !== 'hand' && cue.placement !== 'side';
      const asset = plan.assets[cue.assetId];
      let gesture = null, choreography = null;
      if (cue.placement === 'hand') {
        const binding = plan.gestureBindings.find(item => item.cueId === cue.id && item.enabled);
        const event = binding?.event;
        const time = frame / fps;
        choreography = binding?.action === 'motion' ? binding : null;
        if (choreography) {
          if (frame < choreography.triggerFrame || frame >= choreography.endFrame) continue;
        } else if (!event || time + 1e-6 < event.onset || time >= event.end) continue;

        if (choreography?.target === 'pin') {
          const [gx,gy] = point(choreography.pinnedAnchor);
          gesture = {x:gx,y:gy,id:event.id,type:event.type};
        } else {
          const center = gestureCenter(pose.hands, event);
          if (!center) continue;
          const [gx, gy] = point(center);
          gesture = {x: gx, y: gy, id: event.id, type: event.type};
        }
        if (choreography && (gesture.x<0 || gesture.x>zone.width || gesture.y<0 || gesture.y>zone.height)) continue;
      }
      const live = await showCue(host, asset, cue, horizontal);
      const start = choreography?.triggerFrame ?? cue.startFrame;
      const stop = choreography?.endFrame ?? cue.endFrame;
      const progress = choreography?.travel?.[frame-start] ?? clamp((frame - start) / Math.max(1, stop - start - 1));
      live.paint?.(progress);
      if (cue.placement === 'insert') {
        const chapter = cue.insertLayout === 'chapter';
        if (cue.insertLayout === 'stage') host.querySelector('svg')?.setAttribute('preserveAspectRatio', 'xMidYMid slice');
        const blend = ease(clamp(Math.min(frame-start+1, stop-frame)/(.23*fps)), 'glide');
        if (chapter) {
          if (!chapters.has(cue)) {
            const heads = [];
            for (let f=start; f<stop; f++) {
              heads.push(stageHead(timeline,plan,f));
            }
            const upper = plan.treatments.some(t => t.captionBand === 'upper' && t.startFrame<stop && start<t.endFrame);
            const stage = {...safe, top:safe.top+(upper ? Math.ceil(zone.height*.14) : 0)};
            chapters.set(cue,chapterPlacement(stage,heads,asset.viewBox,effectInsets(host)[3]+28));
          }
          const area = chapters.get(cue);
          if (!area) continue;
          clip(host,area);
        } else clip(host, {left: 0, top: 0, width: zone.width, height: zone.height});
        host.hidden = false;
        host.style.opacity = String(ease(clamp(Math.min(frame - cue.startFrame + 1, cue.endFrame - frame) / (.16 * fps))));
        if (chapter) {
          host.style.opacity = String(blend);
          host.style.transform = 'translateY(' + (1-blend)*12 + 'px)';
          const visible = paintedBounds(host);
          if (collision(visible)) {
            host.hidden = true;
            continue;
          }
          boxes.push({id:cue.id,...visible});
        } else if (cue.transition === 'rise') {
          const blend = ease(clamp(Math.min(frame-start+1, stop-frame)/(.28*fps)), 'glide');
          host.style.opacity = String(blend);
          host.style.transform = 'translateY(' + (1-blend)*zone.height*.12 + 'px)';
        }
        activeCues.push(cue.id);
        continue;
      }
      host.style.height = 'auto';
      let width = cue.placement === 'hand' ? Math.min(safeWidth * .34, 280) :
        horizontal ? Math.min(safeWidth * .91, p ? 780 : 680) : (p ? 340 : 350);
      if (gesture && asset.template === 'drawing') width = Math.min(width,
        safeWidth * (['compare','transfer'].includes(cue.visualIntent?.relation) ? .30 : .14));
      if (gesture && cue.handWidth) width = safeWidth * cue.handWidth;
      if (asset.template === 'edit-layers') width = Math.min(safeWidth * .83, p ? 660 : 480);
      host.hidden = false;
      host.style.width = pixel(width);
      const height = host.offsetHeight;

      const movement = cue.motion === 'hold' ? 1 : ease(clamp((frame - cue.startFrame) / (.35 * fps)), 'out');
      const reveal = gesture && plan.gestureBindings.some(b => b.cueId === cue.id && b.action === 'reveal');
      host.style.opacity = reveal ? String(ease(clamp(Math.min(frame - cue.startFrame + 1, cue.endFrame - frame) / (.12 * fps)))) : String(mix(.48, 1, movement));
      if (choreography) {
        const attack = ease(clamp((frame-start)/(.10*fps)), 'out');
        const release = ease(clamp((stop-frame)/(.09*fps)));
        host.style.opacity = String((.55+.45*attack)*release);
      }
      const bottom = floor - height - 8;
      const child = host.querySelector('.th-process') || host;
      const path = choreography && placeGesture(timeline, plan, choreography, width,height,Math.max(...effectInsets(child)));
      const position = path && path.get(frame);
      const candidates = choreography ? (position ? [position] : []) : gesture ? [
        [gesture.x - width / 2, gesture.y - height - 33], [gesture.x - width - 45, gesture.y - height / 2],
        [gesture.x + 45, gesture.y - height / 2], [gesture.x - width / 2, gesture.y + 42],
      ] : [[horizontal ? (safe.left + safe.right - width) / 2 : safe.left,
        cue.placement === 'center' ? mix(safe.top, Math.max(safe.top, floor-height), cue.verticalBias ?? .5) : bottom]];
      let placed = false;
      for (const [left, top] of candidates) {
        const px = clamp(left + (cue.motion === 'whip' ? (1 - movement) * 48 : 0), safe.left, safe.right - width);
        const py = (choreography ? top : clamp(top, safe.top, bottom)) - (!choreography && cue.motion === 'build' ? (1 - movement) * 18 : 0);
        const rect = {left: px, top: py, right: px + width, bottom: py + height};
        if (!fits(rect)) continue;
        host.style.left = pixel(px);
        host.style.top = pixel(py);
        if (layer === 'front') {
          const bounds = paintedBounds(child);
          if (collision(bounds)) continue;
          blocked.push(bounds);
          boxes.push({id: cue.id, ...bounds});
        }
        if (live.draw) three = live.draw(mix(.06, 1, progress));
        if (gesture) {
          anchors.push(gesture);
          const line = gestureLine.querySelector('line');
          const dotPoint = choreography ? gestureCenter(pose.hands,choreography.event) : null;
          const [gx,gy] = dotPoint ? point(dotPoint) : [gesture.x,gesture.y];
          const tx = clamp(gx, px, px + width), ty = clamp(gy, py, py + height);
          const dx = tx-gx, dy = ty-gy, distance = Math.hypot(dx,dy);
          const bounds = connectorBounds(gx,gy,tx,ty);
          const lineSafe = !exclusion || !global.StudioTrackingRuntime.overlaps(bounds,exclusion);
          const contact = cue.handConnector === 'contact' && Boolean(dotPoint) && distance > 24 &&
            lineSafe && !path?.withoutConnector;
          const inset = contact ? 18/distance : 0;
          gestureLine.toggleAttribute('hidden', choreography ? !contact : !lineSafe);
          gestureLine.toggleAttribute('data-contact', contact);
          gestureLine.style.opacity = contact ? host.style.opacity : '';
          line.setAttribute('x1', String(gx+dx*inset));
          line.setAttribute('y1', String(gy+dy*inset));
          line.setAttribute('x2', String(tx));
          line.setAttribute('y2', String(ty));
          const dot = gestureLine.querySelector('circle');
          dot.setAttribute('cx', String(gx));
          dot.setAttribute('cy', String(gy));
          if (!gestureLine.hasAttribute('hidden')) boxes.push({id:cue.id+'-connector',...bounds});
        }
        activeCues.push(cue.id);
        placed = true;
        break;
      }
      if (!placed) host.hidden = true;
    }
    global.__trackingDiagnostics = {backend: timeline.tracking?.backend || 'none', headBounds: head, headExclusion: exclusion, anchors, boxes,
      content, cameraScale: scale, foreground, composition: {id: shot?.id, mode, wholeCut, broll: broll?.layout ?? null, activeCues, three}};
    return true;
  }

  const api = {update, reset, cameraAt, frameComposition, placeGesture, speakerRect, headExclusion, chapterPlacement, captionLane};
  global.StudioTalkingHeadComposition = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window === 'undefined' ? globalThis : window);
