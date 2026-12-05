/* Source-frame pose interpolation and collision-aware talking-head overlays. */
(function (global) {
  'use strict';
  const mix = (a, b, t) => a + (b - a) * t;
  const overlaps = (a, b, pad = 0) => a.left < b.right + pad && a.right > b.left - pad && a.top < b.bottom + pad && a.bottom > b.top - pad;
  function sampleAt(tracking, time) {
    const frames = tracking?.frames || [];
    if (!frames.length || time < frames[0].time) return { head: null, hands: [] };
    let lo = 0, hi = frames.length;
    while (lo < hi) { const mid = (lo + hi) >>> 1; if (frames[mid].time <= time) lo = mid + 1; else hi = mid; }
    const a = frames[Math.max(0, lo - 1)], b = frames[lo];
    const maxAge = Math.max(.05, Math.min(.2, 2 / (tracking.sourceFps || 30)));
    if (time - a.time > maxAge || (b && b.time - a.time > maxAge)) return { head: null, hands: [] };
    const t = b ? Math.max(0, Math.min(1, (time - a.time) / (b.time - a.time))) : 0;
    const vector = (aa, bb) => aa.map((value, i) => mix(value, bb[i], t));
    const head = a.head ? { ...a.head, box: b?.head ? vector(a.head.box, b.head.box) : a.head.box } : null;
    const hands = (a.hands || []).map(hand => {
      const next = b?.hands.find(h => h.id === hand.id);
      return next ? { ...hand, palm: vector(hand.palm, next.palm), indexTip: vector(hand.indexTip, next.indexTip) } : hand;
    });
    return { head, hands };
  }
  function contentRect(rect, width, height) {
    const scale = Math.min(rect.width / width, rect.height / height);
    const w = width * scale, h = height * scale;
    return { left: rect.left + (rect.width - w) / 2, top: rect.top + (rect.height - h) / 2, width: w, height: h };
  }
  function cameraScaleAt(shot, frame) {
    if (!shot || frame < shot.startFrame || frame >= shot.endFrame) return 1;
    const ramp = Math.max(1, Math.min(18, (shot.endFrame-shot.startFrame)/3));
    const t = Math.min(1, (frame-shot.startFrame)/ramp, (shot.endFrame-1-frame)/ramp);
    return mix(1, shot.scale, t*t*(3-2*t));
  }
  function safeHoldouts(regions, pose) {
    // A tight face detector box excludes hair. Protect the full head and
    // disable a correction if fingers or the head enter its neighborhood.
    if (!pose.head) return [];
    const [x,y,w,h] = pose.head.box;
    const head = {left:x-w*.20, top:y-h*.65, right:x+w*1.20, bottom:y+h*.83};
    const hands = pose.hands.flatMap(h => [h.indexTip, h.palm, h.wrist, ...(h.landmarks || [])]).filter(Boolean);
    return regions.filter(([left,top,width,height]) => {
      const box = {left,top,right:left+width,bottom:top+height};
      return !overlaps(box,head) && !hands.some(([x,y]) => overlaps(box,{left:x,top:y,right:x,bottom:y},.055));
    });
  }
  function applyAlphaHoldouts(data, width, height, regions) {
    for (const [x,y,w,h] of regions) {
      const left = Math.ceil(x*width), right = Math.floor((x+w)*width);
      const top = Math.ceil(y*height), bottom = Math.floor((y+h)*height);
      const feather = Math.max(1, Math.min(8,(right-left)/4,(bottom-top)/4));
      for (let row=top; row<bottom; row++) {
        for (let col=left; col<right; col++) {
          const edge = Math.min(row-top,bottom-1-row,col-left,right-1-col);
          const index = (row*width+col)*4;
          if (edge === 0 || data[index] === 0 || data[index] >= 144) continue;
          let connected = false;
          for (let dy=-4; dy<=4 && !connected; dy++) {
            const iy = row+dy;
            if (iy < 0 || iy >= height) continue;
            for (let dx=-4; dx<=4; dx++) {
              const ix = col+dx;
              if (ix >= 0 && ix < width && data[(iy*width+ix)*4] >= 144) {
                connected = true;
                break;
              }
            }
          }
          if (!connected) data[index] *= 1 - Math.min(1,edge/feather);
        }
      }
    }
  }
  function drawMasked(canvas, video, mask, width, soften = false, holdouts = []) {
    const height = Math.round(width * video.videoHeight / video.videoWidth);
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    const ctx = canvas.getContext('2d', {willReadFrequently:true});
    ctx.drawImage(mask, 0, 0, width, height);
    const alpha = ctx.getImageData(0, 0, width, height);
    applyAlphaHoldouts(alpha.data,width,height,holdouts);
    ctx.drawImage(video, 0, 0, width, height);
    const subject = ctx.getImageData(0, 0, width, height);
    for (let i = 0; i < subject.data.length; i += 4) {
      const t = Math.min(1, Math.max(0, (alpha.data[i] - 55) / 160));
      subject.data[i+3] = soften ? 255 * t * t * (3 - 2 * t) : alpha.data[i];
    }
    ctx.putImageData(subject, 0, 0);
  }
  function update(timeline, frame) {
    const video = document.getElementById('source-video');
    if (!video) return;
    const decision = timeline.talkingHead.editDecisions.find(d => frame >= d.startFrame && frame < d.endFrame);
    if (!decision) throw new Error(`No video edit decision for frame ${frame}`);
    const scene = timeline.scenes.find(s => frame >= s.startFrame && frame < s.endFrame);
    const zone = timeline.safeZones, landscape = zone.width > zone.height;
    const header = document.getElementById('header-stack').getBoundingClientRect();
    const caption = document.getElementById('caption-dock').getBoundingClientRect();
    const top = landscape ? zone.top + 20 : Math.max(header.bottom + 32, 380);
    const left = landscape ? Math.round(zone.width * .46) : zone.left;
    const right = zone.width - zone.right;
    const bottom = landscape ? zone.height - zone.bottom - 20 :
      Math.min(caption.height ? caption.top - 35 : Infinity, zone.height - zone.bottom - 165);
    Object.assign(video.style, { inset: 'auto', left: `${left}px`, top: `${top}px`, width: `${right-left}px`, height: `${Math.max(100, bottom-top)}px`,
      borderRadius: decision.mode === 'TH-EditorialSplit' ? '0' : '24px',
      filter: decision.mode === 'TH-EditorialSplit' ? 'contrast(1.04)' : 'none',
      boxShadow: decision.mode === 'TH-PaperWhip' ? '0 0 0 14px #e5dac2' : decision.mode === 'TH-NotebookPiP' ? '0 0 0 8px #536d88' : 'none' });
    // Transform the footage and the normalized pose through the same rectangle.
    const plan = timeline.talkingHead.shotPlan;
    const automatic = {startFrame:decision.direction?.cameraStartFrame ?? decision.startFrame,
      endFrame:decision.endFrame, scale:decision.cameraPunchSpring?.scale || 1};
    const camera = plan && plan.version !== 2 ?
      plan.camera.find(shot => frame >= shot.startFrame && frame < shot.endFrame) : automatic;
    const cameraScale = cameraScaleAt(camera, frame);
    video.style.transform = `scale(${cameraScale})`;
    video.dataset.mode = decision.mode;
    document.getElementById('talking-head-card').style.display = 'none';
    const elements = ['head-hook','hand-callout-0','hand-callout-1'].map(id => document.getElementById(id));
    elements.forEach(el => { el.style.display = 'none'; });
    const pose = sampleAt(timeline.tracking, frame/timeline.fps);
    const content = contentRect(video.getBoundingClientRect(), timeline.sourceVideo.width || video.videoWidth, timeline.sourceVideo.height || video.videoHeight);
    const point = p => ({ x: content.left + p[0]*content.width, y: content.top + p[1]*content.height });
    let head = null;
    if (pose.head) {
      const [x,y,w,h] = pose.head.box, p = point([x,y]);
      head = { left:p.x, top:p.y, right:p.x+w*content.width, bottom:p.y+h*content.height };
    }
    const blocked = [header, caption, ...(head ? [head] : [])], boxes = [];
    const safe = { left:zone.left, top:zone.top, right:zone.width-zone.right, bottom:zone.height-zone.bottom };
    function place(el, text, anchor, aboveOnly=false) {
      if (!text) return;
      el.textContent = text;
      Object.assign(el.style, { display:'block', left:'0px', top:'0px' });
      const width = el.offsetWidth, height = el.offsetHeight;
      const candidates = [
        [anchor.x-width/2, anchor.y-height-28], [anchor.x+35, anchor.y-height/2],
        [anchor.x-width-35, anchor.y-height/2], [anchor.x-width/2, anchor.y+35],
      ];
      for (const [x,y] of (aboveOnly ? candidates.slice(0,1) : candidates)) {
        const r = { left:x, top:y, right:x+width, bottom:y+height };
        if (r.left < safe.left || r.right > safe.right || r.top < safe.top || r.bottom > safe.bottom) continue;
        if (blocked.some(b => overlaps(r,b,18))) continue;
        el.style.left = `${x}px`; el.style.top = `${y}px`;
        blocked.push(r); boxes.push({ id:el.id, ...r }); return;
      }
      el.style.display = 'none';
    }
    const cutaway = plan?.broll.some(shot => shot.enabled !== false && (shot.layout ?? 'cutaway') === 'cutaway' &&
      frame >= shot.startFrame && frame < shot.endFrame);
    const hook = decision.aboveHeadHook?.primarySansText;
    if (head && !cutaway && decision.direction?.treatment !== 'flow') place(elements[0], [decision.aboveHeadHook?.primarySansText, decision.aboveHeadHook?.italicAccentText].filter(Boolean).join(' '),
      { x:(head.left+head.right)/2, y:head.top - (head.bottom-head.top)*.2 }, true);
    const anchors = [];
    for (const [i, hand] of (cutaway ? [] : pose.hands.slice(0,2)).entries()) {
      const gesture = hand.stableGesture;
      if (!['POINT_UP','POINT_SIDE','OPEN_PALM'].includes(gesture)) continue;
      const anchor = point(gesture.startsWith('POINT') ? hand.indexTip : hand.palm);
      anchors.push({ id:hand.id, gesture, ...anchor });
      const objects = scene.visualPlan?.objects || [];
      const text = decision.direction ? hook : (objects[i]?.label || objects[0]?.label || scene.uiCardText || scene.hookText);
      if (text) place(elements[i+1], String(text).slice(0,65), anchor);
    }
    const foreground = compositeForeground(timeline, video, content, safe, head, scene, frame);
    const placedHook = boxes.some(box => box.id === 'head-hook');
    if (foreground) elements[0].style.display = 'none';
    document.getElementById('header-stack').style.visibility =
      foreground || placedHook || !scene.hookText ? 'hidden' : '';
    global.__trackingDiagnostics = { backend:timeline.tracking?.backend || 'none', headBounds:head, anchors, boxes, content, cameraScale, foreground };
  }
  function compositeForeground(timeline, video, content, safe, head, scene, frame) {
    const mask = document.getElementById('foreground-mask');
    if (!mask) return null;
    const title = document.getElementById('foreground-title');
    const rule = document.getElementById('foreground-rule');
    const cutout = document.getElementById('foreground-cutout');
    const header = document.getElementById('header-stack');
    for (const layer of [title, rule, cutout]) layer.style.display = 'none';
    header.style.visibility = '';
    const plan = timeline.talkingHead?.shotPlan;
    if (plan?.version === 2 || !plan?.title || !head || mask.readyState < 2 ||
        plan.broll.some(shot => frame >= shot.startFrame && frame < shot.endFrame)) return null;
    const width = Math.round(content.width), height = Math.round(content.height);
    const top = Math.max(safe.top, head.top - 60);
    const left = Math.max(safe.left, content.left);
    const right = Math.min(safe.right, content.left + width);
    const captionTop = document.getElementById('caption-dock').getBoundingClientRect().top;
    if (right <= left || top + 48 >= Math.min(safe.bottom, captionTop)) return null;
    title.textContent = scene.hookText;
    Object.assign(title.style, {display:'block', top:`${top}px`, left:`${left}px`, width:`${right-left}px`,
      fontSize:'36px', lineHeight:'1.2'});
    const titleBottom = title.getBoundingClientRect().bottom;
    if (titleBottom + 8 >= Math.min(safe.bottom, captionTop)) {
      title.style.display = 'none';
      return null;
    }
    Object.assign(rule.style, {display:'block', top:`${titleBottom + 5}px`, left:`${left}px`, width:`${right-left}px`});
    drawMasked(cutout, video, mask, width);
    Object.assign(cutout.style, {display:'block', left:`${content.left}px`, top:`${content.top}px`});
    header.style.visibility = 'hidden';
    return {titleVisible:true};
  }
  const api = { cameraScaleAt, sampleAt, contentRect, overlaps, update, drawMasked, safeHoldouts, applyAlphaHoldouts };
  global.StudioTrackingRuntime = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
