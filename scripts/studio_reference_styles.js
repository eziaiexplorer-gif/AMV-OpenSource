const SVG = 'http://www.w3.org/2000/svg';
const clamp = value => Math.min(1, Math.max(0, value));
const ease = value => 1 - (1 - clamp(value)) ** 4;

function node(parent, tag, attributes = {}) {
  const element = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  parent.append(element);
  return element;
}

function textLines(element, value, width, maximum = 2) {
  const lineHeight = Number(element.getAttribute('font-size')) * 1.15;
  const measure = node(element, 'tspan');
  const lines = [];
  let rest = value.trim();
  while (rest && lines.length < maximum) {
    let low = 1;
    let high = rest.length;
    const suffix = lines.length === maximum - 1 ? '…' : '';
    while (low < high) {
      const length = Math.ceil((low + high) / 2);
      measure.textContent = rest.slice(0, length) + (length < rest.length ? suffix : '');
      if (measure.getComputedTextLength() <= width) low = length;
      else high = length - 1;
    }
    if (low === rest.length) {
      lines.push(rest);
      break;
    }
    if (suffix) {
      lines.push(rest.slice(0, low).trimEnd() + suffix);
      break;
    }
    const space = rest.lastIndexOf(' ', low);
    if (space > 0) low = space;
    lines.push(rest.slice(0, low).trimEnd());
    rest = rest.slice(low).trimStart();
  }
  element.replaceChildren();
  element.dataset.label = lines.join(' ');
  lines.forEach((line, index) => {
    node(element, 'tspan', { x: element.getAttribute('x'), dy: index ? lineHeight : 0 }).textContent = line;
  });
}

function paper(stage, width, height, fill) {
  const svg = node(stage, 'svg', { width, height, viewBox: `0 0 ${width} ${height}` });
  svg.style.fontFamily = 'var(--studio-art-title, "Studio Display", system-ui)';
  node(svg, 'rect', { width, height, rx: 15, fill });
  return svg;
}

function launch(stage, { width, height, wide }, palette) {
  const svg = paper(stage, width, height, '#f7f0df');
  const centerX = width * (wide ? .68 : .50);
  const centerY = height * (wide ? .52 : .37);
  const defs = node(svg, 'defs');
  const metal = node(defs, 'linearGradient', { id: 'launch-metal', x2: '100%', y2: '100%' });
  node(metal, 'stop', { offset: 0, 'stop-color': '#597560' });
  node(metal, 'stop', { offset: 1, 'stop-color': '#20382f' });
  const lid = node(defs, 'linearGradient', { id: 'launch-lid', x2: '100%', y2: '100%' });
  node(lid, 'stop', { offset: 0, 'stop-color': '#efc382' });
  node(lid, 'stop', { offset: 1, 'stop-color': '#b44a2b' });
  for (const multiplier of [1, 2, 3]) {
    node(svg, 'ellipse', { cx: centerX + 18, cy: centerY + 126, rx: 298 + multiplier * 20,
      ry: 42 + multiplier * 20, fill: '#b9a284', opacity: .09 });
  }
  const product = node(svg, 'g', { transform: `translate(${centerX} ${centerY}) rotate(-13)` });
  node(product, 'rect', { x: -282, y: -145, width: 564, height: 332, rx: 55, fill: '#314a3e' });
  node(product, 'rect', { x: -282, y: -174, width: 564, height: 332, rx: 55, fill: 'url(#launch-metal)',
    stroke: '#162d27', 'stroke-width': 4 });
  node(product, 'rect', { x: -254, y: -146, width: 508, height: 272, rx: 43, fill: '#1a342e' });
  for (const x of [-174, -58, 58, 174]) {
    node(product, 'rect', { x: x - 39, y: -113, width: 78, height: 184, rx: 24, fill: '#bf8255',
      stroke: '#f5c58a', 'stroke-width': 2 });
    node(product, 'rect', { x: x - 19, y: -107, width: 38, height: 169, rx: 19, fill: '#dd9d66' });
  }
  const circuit = node(product, 'path', { d: 'M-219 95 H163 Q217 95 217 47 V-94 H175 V82 H55 V-94 H-57 V82 H-171 V-94',
    fill: 'none', stroke: '#fff1bf', 'stroke-width': 6, 'stroke-linejoin': 'round', pathLength: 1, 'stroke-dasharray': 1 });
  const cover = node(product, 'g');
  node(cover, 'rect', { x: -282, y: -174, width: 564, height: 330, rx: 55, fill: 'url(#launch-lid)',
    stroke: '#953d26', 'stroke-width': 3 });
  node(cover, 'rect', { x: -260, y: -151, width: 520, height: 282, rx: 41, fill: 'none',
    stroke: '#ffe0a2', 'stroke-width': 2 });
  for (let index = 0; index < 8; index++) {
    node(cover, 'path', { d: `M${-196 + index * 24} -98 V77`, stroke: '#783827', 'stroke-width': 6,
      'stroke-linecap': 'round', opacity: .46 });
  }
  node(cover, 'circle', { cx: 152, cy: -9, r: 54, fill: '#2c4739' });
  node(cover, 'path', { d: 'M152 -37 V19 M124 -9 H180', stroke: '#f9dcb1', 'stroke-width': 8, 'stroke-linecap': 'round' });
  const ready = node(product, 'circle', { cx: 238, cy: 88, r: 11, fill: '#ffd182' });
  const guideY = wide ? height * .35 : height * .695;
  const textX = wide ? 68 : 81;
  const text = node(svg, 'text', { x: textX, y: guideY + 70, fill: '#263e31',
    'font-size': wide ? 54 : 65, 'font-weight': 720 });
  text.style.fontWeight = 'var(--studio-title-weight, 720)';
  const marks = Array.from({ length: 3 }, (_, i) =>
    node(svg, 'rect', { x: textX + i * 58, y: guideY - 20, width: 45, height: 5, fill: '#c9bba1' }));
  let active = -1;
  let lastPlan;
  return state => {
    const full = state.plan.steps;
    const steps = full.length > 1 ? full.slice(1, 4) : full;
    const next = Math.min(steps.length - 1, Math.floor(state.progress * steps.length));
    if (next !== active || lastPlan !== state.plan) {
      active = next;
      lastPlan = state.plan;
      textLines(text, steps[active] || state.plan.subject, wide ? width * .34 : width - 160, 3);
    }
    marks.forEach((mark, i) => {
      mark.style.display = i >= steps.length ? 'none' : '';
      mark.setAttribute('fill', i <= active ? palette.accentHero : '#c9bba1');
    });
    const opening = ease((state.progress - .06) / .30);
    const folding = ease((state.progress - .76) / .23);
    const exposed = opening * (1 - folding);
    cover.setAttribute('transform', `translate(${-146 * exposed} ${-127 * exposed}) rotate(${-10 * exposed}) scale(${1 - .19 * exposed})`);
    cover.style.opacity = 1 - .48 * exposed;
    circuit.setAttribute('stroke-dashoffset', 1 - ease((state.progress - .29) / .5));
    ready.style.opacity = ease((state.progress - .77) / .18);
    return { backend: 'svg-launch', primitives: 32 };
  };
}

function deck(stage, { width, height, wide }, palette) {
  const svg = paper(stage, width, height, '#fcf8ed');
  const panels = node(svg, 'g');
  const left = wide ? 58 : 48;
  const stepWidth = wide ? width * .36 : width - 96;
  const labelX = left + 48;
  const firstY = wide ? 116 : 98;
  const gap = wide ? 110 : 89;
  const notesX = wide ? width * .43 : left;
  const notesY = wide ? 56 : height * .51;
  const notesWidth = width - notesX - left;
  const notesHeight = height - notesY - 49;
  node(panels, 'rect', { x: notesX, y: notesY, width: notesWidth, height: notesHeight, rx: 14, fill: '#e4ebd9' });
  for (let y = notesY + 54; y < notesY + notesHeight; y += 42) {
    node(panels, 'path', { d: `M${notesX + 2} ${y} h${notesWidth - 4}`,
      stroke: '#c7d3be', 'stroke-width': 1 });
  }
  const rail = node(panels, 'path', { stroke: '#aebca8', fill: 'none', 'stroke-width': 4 });
  const list = node(panels, 'g');
  const stripe = node(panels, 'rect', { x: notesX + 1, y: notesY + 35, width: 7, height: 82, fill: palette.accentHero, rx: 3 });
  const detail = node(panels, 'text', { x: notesX + 45, y: notesY + 126,
    fill: '#1a342b', 'font-size': wide ? 45 : 51, 'font-weight': 640 });
  const optics = node(panels, 'g', { fill: 'none', 'stroke-linecap': 'round' });
  const pivotX = notesX + notesWidth * .50;
  const surfaceY = notesY + notesHeight * .49;
  const reach = notesHeight * .32;
  node(optics, 'path', { d: `M${pivotX - reach * 1.12} ${surfaceY} H${pivotX + reach * 1.12}`,
    stroke: '#6a8076', 'stroke-width': 5 });
  node(optics, 'path', { d: `M${pivotX} ${surfaceY} V${surfaceY - reach}`, stroke: '#6a8076',
    'stroke-width': 3, 'stroke-dasharray': '7 8' });
  const rays = [-1, 1].map(side => node(optics, 'path', {
    d: `M${pivotX + reach * .85 * side} ${surfaceY - reach * .85} L${pivotX} ${surfaceY}`,
    stroke: palette.accentHero, 'stroke-width': 7, pathLength: 1, 'stroke-dasharray': 1,
  }));
  const progressStudy = node(svg, 'g', { fill: 'none' });
  const origin = width * .18, destination = width * .76, center = height * .5;
  const ringRadius = Math.min(height,width) * .19;
  const trackGeometry = `M${origin} ${center} C${width*.38} ${center},${width*.48} ${center-height*.16},${destination} ${center}`;
  for (const radius of [.75,1,1.25]) node(progressStudy,'circle',{
    cx:destination,cy:center,r:ringRadius*radius,stroke:'#b5c8b8','stroke-width':radius===1?2.5:1,
  });
  const track = node(progressStudy,'path',{d:trackGeometry,stroke:'#bdc6b6','stroke-width':3});
  const distance = track.getTotalLength();
  const ink = node(progressStudy,'path',{d:trackGeometry,stroke:palette.accentHero,'stroke-width':5,
    'stroke-linecap':'round',pathLength:1,'stroke-dasharray':1});
  node(progressStudy,'circle',{cx:origin,cy:center,r:8,fill:palette.textPrimary});
  const traveler = node(progressStudy,'circle',{r:14,fill:palette.accentHero,stroke:'#fcf8ed','stroke-width':4});
  const singleBeat = step => !step.monospace && step.label.trim() === step.detail.trim();
  let lastPlan;
  let selectedIndex = -1;
  let items = [];
  let reflection;
  return state => {
    const steps = state.plan.diagramSteps;
    const flow = state.plan.cues.find(cue => cue.action === 'flow');
    const useProgress = steps.length === 1 && singleBeat(steps[0]) && flow;
    progressStudy.style.display = useProgress ? '' : 'none';
    panels.style.display = useProgress ? 'none' : '';
    if (useProgress) {
      const amount = ease((state.frame-flow.frame) / flow.durationFrames);
      const point = track.getPointAtLength(distance*amount);
      ink.setAttribute('stroke-dashoffset',1-amount);
      traveler.setAttribute('cx',point.x);
      traveler.setAttribute('cy',point.y);
      return {backend:'svg-diagram-deck',primitives:7,activeStep:0};
    }
    if (lastPlan !== state.plan) {
      lastPlan = state.plan;
      selectedIndex = -1;
      reflection = /\b(pantul|refleksi)\b/i.test(state.plan.sourceText) &&
        steps.some(step => step.monospace && /θ.+?=.+?θ/.test(step.detail));
      optics.style.display = reflection ? '' : 'none';
      list.replaceChildren();
      rail.setAttribute('d', `M${left + 15} ${firstY} V${firstY + (steps.length - 1) * gap}`);
      items = steps.map((step, index) => {
        const y = firstY + index * gap;
        const panel = node(list, 'rect', { x: left + 31, y: y - 41, width: stepWidth - 32, height: 73,
          rx: 8, fill: '#f0eddf' });
        const marker = node(list, 'circle', { cx: left + 15, cy: y - 5, r: 9, fill: '#aebca8' });
        const label = node(list, 'text', { x: labelX, y: y - 8, 'font-size': wide ? 31 : 36,
          'font-weight': 645, fill: '#40574b' });
        label.style.fontFamily = 'var(--studio-art-body, "Studio Display", system-ui)';
        label.style.fontWeight = 'var(--studio-body-weight, 645)';
        textLines(label, step.label, stepWidth - 68, 2);
        return { panel, marker, label };
      });
    }
    const active = steps.reduce((last, step, index) => step.startFrame <= state.frame ? index : last, 0);
    if (selectedIndex !== active) {
      selectedIndex = active;
      const selection = steps[active];
      items.forEach(({ panel, marker, label }, index) => {
        const selected = index === active;
        panel.setAttribute('fill', selected ? '#213b31' : '#f0eddf');
        marker.setAttribute('fill', selected ? palette.accentHero : '#aebca8');
        label.setAttribute('fill', selected ? '#fff9e6' : '#40574b');
      });
      detail.style.fontFamily = selection.monospace ? 'var(--studio-art-numeric, "Studio Mono", monospace)' :
        'var(--studio-art-body, "Studio Display", system-ui)';
      detail.style.fontWeight = selection.monospace ? 'var(--studio-numeric-weight, 400)' : 'var(--studio-body-weight, 640)';
      detail.setAttribute('font-size', selection.monospace ? (wide ? 53 : 57) : (wide ? 45 : 51));
      detail.setAttribute('y', notesY + (reflection ? notesHeight * .76 : notesHeight * .36));
      textLines(detail, selection.detail, notesWidth - 90, reflection ? 2 : 4);
    }
    const offset = 1 - ease((state.frame - steps[active].startFrame) / 11);
    if (reflection) {
      rays.forEach((ray, index) => {
        const start = steps.length - 2 + index;
        ray.setAttribute('stroke-dashoffset', active < start ? 1 : active === start ? offset : 0);
      });
    }
    detail.setAttribute('transform', `translate(0 ${offset * 18})`);
    stripe.setAttribute('height', 82 + 19 * offset);
    return { backend: 'svg-diagram-deck', primitives: 4 + steps.length * 2, activeStep: active };
  };
}

export async function createReferenceStyle(container, timeline, archetype) {
  const wide = timeline.safeZones.width > timeline.safeZones.height;
  const design = { width: wide ? 1376 : 920, height: wide ? 629 : 908, wide };
  const { width, height } = design;
  const stage = document.createElement('div');
  Object.assign(stage.style, { position: 'absolute', width: `${width}px`, height: `${height}px`,
    transformOrigin: 'top left', overflow: 'hidden', borderRadius: '15px' });
  container.append(stage);
  const { id, palette } = archetype;
  if (!timeline.fontProfile) {
    await Promise.all([document.fonts.load('700 34px "Studio Display"'), document.fonts.load('32px "Studio Mono"')]);
  }
  let draw;
  if (id === 'D1') draw = launch(stage, design, palette);
  else if (id === 'D5') draw = deck(stage, design, palette);
  else if (id === 'D2') draw = await (await import('./studio_assembly.js')).createAssembly(stage, timeline, palette, design);
  else if (id === 'D3') draw = (await import('./studio_shader.js')).createInterference(stage, design);
  else if (id === 'D7' || id === 'D8') {
    draw = (await import('./studio_characters.js')).createCharacter(stage, timeline, design, id === 'D8');
  }
  else {
    const { createSoundField, createSorter } = await import('./studio_particles.js');
    draw = id === 'D4' ? createSoundField(stage, timeline, design) : createSorter(stage, timeline, design);
  }
  return (state, region) => {
    const scale = Math.min(region.w / width, region.h / height);
    const x = region.x + (region.w - width * scale) / 2;
    const y = region.y + (region.h - height * scale) / 2;
    stage.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
    const details = draw(state);
    const labels = [...stage.querySelectorAll('text')].flatMap(element => {
      const { left, top, right, bottom, width } = element.getBoundingClientRect();
      return width ? [{ text: element.dataset.label, left, top, right, bottom,
        fontSize: Number(element.getAttribute('font-size')) * scale }] : [];
    });
    return { ...details, labels, surface: 'webgl-stage' };
  };
}
