const clamp = value => Math.max(0, Math.min(1, value));
const smooth = value => {
  const unit = clamp(value);
  return unit * unit * (3 - 2 * unit);
};

function canvasSurface(container, width, height, pixel = false) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  Object.assign(canvas.style, { width: '100%', height: '100%', display: 'block',
    imageRendering: pixel ? 'pixelated' : 'auto' });
  container.append(canvas);
  return canvas.getContext('2d');
}

export function createSoundField(container, timeline, { width, height }) {
  const ctx = canvasSurface(container, width, height);
  const field = ctx.createLinearGradient(0, 0, width, height);
  field.addColorStop(0, '#153239');
  field.addColorStop(.57, '#173642');
  field.addColorStop(1, '#162834');
  const colors = ['#8ce0cd', '#ccf3be', '#fff0b8', '#ffbe6a', '#f77d5e'];
  const beats = new Set(timeline.audioBeatFrames || []);
  const count = 1500;
  const center = height * .48;
  return state => {
    ctx.fillStyle = field;
    ctx.fillRect(0, 0, width, height);
    const energy = state.energy;
    const time = state.frame / timeline.fps;
    const active = [];
    for (let i = Math.max(0, state.frame - timeline.fps); i <= state.frame; i++) {
      if (beats.has(i)) active.push((state.frame - i) / timeline.fps);
    }
    ctx.strokeStyle = '#8ce0cd2a';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(width * .08, center);
    ctx.lineTo(width * .92, center);
    ctx.stroke();
    for (const age of active) {
      const expansion = .07 + .40 * Math.sqrt(age);
      ctx.globalAlpha = .68 * (1 - age);
      ctx.beginPath();
      ctx.ellipse(width * (.2 + age * .6), center, height * expansion * .30, height * expansion,
        -.20, -1.30, 1.18);
      ctx.lineWidth = 4 - 2 * age;
      ctx.strokeStyle = '#ffe1a2';
      ctx.stroke();
    }
    const reach = smooth((state.progress + .32) / .64);
    for (let index = 0; index < count; index++) {
      const column = index % 150;
      const lane = Math.floor(index / 150);
      const fraction = column / 149;
      if (fraction > reach) continue;
      const x = width * (.08 + .84 * fraction);
      const beat = active.reduce((boost, age) => Math.max(boost,
        Math.max(0, 1 - Math.abs(fraction - age * 1.5) * 8) * (1 - age)), 0);
      const spine = Math.sin(fraction * Math.PI * 2.55 - time * .86);
      const swirl = Math.cos(fraction * 11.6 - time * 2.4 + lane * .38);
      const spread = Math.sin(Math.PI * fraction) * (.14 + .22 * energy + beat * .17);
      const y = center + height * (.105 * spine + (lane - 4.5) / 5 * spread + swirl * .042);
      const size = (index % 17 === 0 ? 6 : 3.2) + energy * 1.25 + beat * 1.7;
      ctx.globalAlpha = .45 + .046 * lane + .10 * beat;
      ctx.fillStyle = colors[Math.floor(lane / 2)];
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
    }
    ctx.globalAlpha = 1;
    return { backend: 'Canvas', particles: count, primitives: count, impulses: active.length,
      audioDriven: true, energy };
  };
}

function sorterPhysics(width, height, length) {
  const { Engine, Bodies, Body, Composite } = window.Matter;
  const engine = Engine.create({ enableSleeping: true });
  engine.gravity.y = .86;
  const ramp = (x, y, span, angle) => Bodies.rectangle(width * x, height * y, width * span, 6,
    { isStatic: true, angle, friction: .12 });
  const tracks = [ramp(.32, .40, .48, .29), ramp(.68, .61, .44, -.32), ramp(.43, .77, .29, .27)];
  const floor = Bodies.rectangle(width / 2, height - 8, width, 12, { isStatic: true, friction: .65 });
  const walls = [0, width].map(x => Bodies.rectangle(x, height / 2, 7, height + 120, { isStatic: true }));
  const axle = { x: width * .25, y: height * .245 };
  const arm = width * .14;
  const gate = Bodies.rectangle(axle.x, axle.y, arm, 6, { isStatic: true, friction: .2 });
  const tokens = Array.from({ length: 24 }, (_, i) => Bodies.circle(
    width * .16 + (i % 5) * 11, height * .16 - Math.floor(i / 5) * 15, 4 + i % 3,
    { restitution: .30, friction: .11, frictionAir: .018 },
  ));
  Composite.add(engine.world, [floor, ...walls, ...tracks, gate, ...tokens]);
  const states = [];
  for (let frame = 0; frame < length; frame++) {
    const angle = .045 + 1.18 * smooth((frame - 19) / 27);
    Body.setAngle(gate, angle, true);
    Body.setPosition(gate, { x: axle.x - Math.cos(angle) * arm * .5, y: axle.y + Math.sin(angle) * arm * .5 }, true);
    if (frame) for (let tick = 0; tick < 2; tick++) Engine.update(engine, 1000 / 120);
    states.push({ angle, tokens: tokens.map(({ position }) => [position.x, position.y]) });
  }
  Engine.clear(engine);
  return { states, tracks, axle, arm, bodies: tokens.length };
}

export function createSorter(container, timeline, design) {
  const width = 384;
  const height = Math.round(width * design.height / design.width);
  const ctx = canvasSurface(container, width, height, true);
  const longest = Math.max(...timeline.scenes.map(scene => scene.endFrame - scene.startFrame));
  // shortcut: Cache up to 12 seconds per round, extend if longer active simulations are needed.
  const frames = Math.max(1, Math.min(720, Math.ceil(longest * 60 / timeline.fps)));
  const { states, tracks, axle, arm, bodies } = sorterPhysics(width, height, frames);
  const colors = ['#f1b76c', '#91e1d2', '#ee7c68'];
  const rect = (x, y, w, h, color) => {
    ctx.fillStyle = color;
    ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  };
  return state => {
    const { tokens, angle } = states[Math.min(frames - 1, Math.round(state.t * 60))];
    rect(0, 0, width, height, '#223845');
    rect(7, 7, width - 14, height - 14, '#294551');
    for (let x = 15; x < width - 12; x += 14) {
      for (let y = 16; y < height - 9; y += 14) rect(x, y, 1, 1, '#42616c');
    }
    rect(16, height * .05, width * .27, height * .2, '#1b303c');
    rect(16, height * .05, width * .27, 5, '#f1b76c');
    rect(16, height * .10, 7, height * .17, '#d99459');
    rect(width * .29, height * .1, 7, height * .17, '#d99459');
    for (const track of tracks) {
      const length = Math.hypot(track.bounds.max.x - track.bounds.min.x, track.bounds.max.y - track.bounds.min.y) - 3;
      ctx.save();
      ctx.translate(track.position.x, track.position.y);
      ctx.rotate(track.angle);
      rect(-length / 2, -3, length, 8, '#1c2c3d');
      rect(-length / 2, -4, length, 4, '#86aaa6');
      for (let x = -length / 2 + 4; x < length / 2 - 4; x += 12) rect(x, 0, 4, 2, '#ecae71');
      ctx.restore();
    }
    ctx.save();
    ctx.translate(axle.x, axle.y);
    ctx.rotate(-angle);
    rect(-arm, -3, arm, 6, '#dd8657');
    ctx.restore();
    rect(axle.x - 3, axle.y - 3, 7, 7, '#f6cb89');
    const bottom = height - 21;
    rect(0, bottom + 8, width, 13, '#172936');
    for (let index = 0; index < 3; index++) {
      const x = 25 + index * 112;
      rect(x, bottom, 93, 8, '#182d39');
      rect(x, bottom + 5, 93, 4, '#597b7f');
      rect(x + 9, bottom + 12, 14, 2, colors[index]);
    }
    tokens.forEach(([x, y], i) => {
      if (y < -7) return;
      const r = 4 + i % 3;
      rect(x - r + 1, y - r, (r - 1) * 2, r * 2, colors[i % 3]);
      rect(x - r, y - r + 2, r * 2, (r - 2) * 2, colors[i % 3]);
      rect(x - r + 2, y - r + 1, 3, 2, '#fff1bb');
    });
    const escaped = tokens.some(([x, y]) => x < -6 || x > width + 6 || y > height + 8);
    return { backend: 'Canvas + Matter.js 0.20.0', primitives: bodies + tracks.length,
      physicsBodies: bodies, fixedStepHz: 120, violations: escaped ? ['D6 token escaped the sorting stage'] : [] };
  };
}
