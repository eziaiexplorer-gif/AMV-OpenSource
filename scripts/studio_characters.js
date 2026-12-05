import { backdrop, clamp, ellipse, glow, gradient, line, mix, path, rect, smooth, surface, TAU } from './canvas.js';

const seconds = { walk: 1.28, run: 1.16, jump: 1.02, wave: 1.25, point: 1.10, nod: .88 };
const travels = new Set(['walk', 'run', 'jump']);
const faces = {
  neutral:   { eyes: .75, brows: -.08, mouth: .10, open: .06 },
  focused:   { eyes: .52, brows: .42, mouth: -.17, open: .07 },
  surprised: { eyes: 1.36, brows: -.21, mouth: 0, open: .93 },
  happy:     { eyes: .58, brows: -.21, mouth: .81, open: .39 },
  worried:   { eyes: .97, brows: -.73, mouth: -.52, open: .17 },
  sad:       { eyes: .41, brows: -.58, mouth: -.82, open: .04 },
  angry:     { eyes: .59, brows: .82, mouth: -.71, open: .11 },
};

function blendFace(from, to, weight) {
  return {
    eyes: mix(from.eyes, to.eyes, weight), brows: mix(from.brows, to.brows, weight),
    mouth: mix(from.mouth, to.mouth, weight), open: mix(from.open, to.open, weight),
  };
}

export function faceAt(plan, frame, action, progress, fps) {
  const automatic = action === 'jump' ? (progress < .25 ? 'focused' : progress < .75 ? 'surprised' : 'happy') :
    action === 'run' || action === 'point' ? 'focused' : action === 'wave' || action === 'nod' ? 'happy' : 'neutral';
  const gesture = smooth(progress / .20) * smooth((1 - progress) / .17);
  let base = blendFace(faces.neutral, faces[automatic], gesture);
  if (action === 'jump') {
    const rise = blendFace(faces.focused, faces.surprised, smooth((progress - .14) / .23));
    const landing = blendFace(rise, faces.happy, smooth((progress - .61) / .27));
    base = blendFace(faces.neutral, landing, gesture);
  }
  const cues = plan.characterExpressions || [];
  const index = cues.findLastIndex(cue => cue.frame <= frame);
  if (index < 0) return { name: automatic, shape: base };
  const { expression, frame: start } = cues[index];
  const previous = index ? faces[cues[index - 1].expression] : base;
  const duration = Math.max(1, Math.min(fps * .14, (cues[index + 1]?.frame ?? Infinity) - start));
  return { name: expression, shape: blendFace(previous, faces[expression], smooth((frame - start) / duration)) };
}

function scenery(width, height, floor, illustrated) {
  return backdrop(width, height, (ctx, w, h) => {
    if (illustrated) {
      rect(ctx, 0, 0, w, h, gradient(ctx, 0, 0, 0, h, ['#fae5c5', '#eac198']));
      ellipse(ctx, w * .75, h * .30, h * .117, h * .117, '#f5b574');
      path(ctx, `M0 ${h * .67} Q${w * .20} ${h * .48} ${w * .47} ${h * .66}
        Q${w * .76} ${h * .49} ${w} ${h * .63} V${h} H0Z`, '#c29577');
      path(ctx, `M0 ${h * .75} Q${w * .26} ${h * .63} ${w * .57} ${h * .77}
        Q${w * .83} ${h * .68} ${w} ${h * .70} V${h} H0Z`, '#9a9d75');
      path(ctx, `M0 ${floor + 8} Q${w * .46} ${floor - 52} ${w} ${floor + 11} V${h} H0Z`, '#e2bc91');
      for (const [x, y, size] of [[.07,.88,1], [.10,.92,.8], [.23,.95,1], [.84,.91,1.1], [.90,.94,.8], [.94,.87,1.3]]) {
        const stalk = [w * x, h * y];
        const tip = [stalk[0] + size * 10, stalk[1] - size * 21];
        line(ctx, [stalk, tip], '#62725a', 2.2);
        ellipse(ctx, ...tip, size * 4, size * 3, '#a9513d');
      }
      return;
    }
    rect(ctx, 0, 0, w, h, gradient(ctx, 0, 0, 0, h, ['#152d34', '#2b5553', '#60927d']));
    glow(ctx, w * .71, h * .42, h * .48, '#f5c5818a');
    ellipse(ctx, w * .71, h * .40, h * .11, h * .11, '#efc480');
    path(ctx, `M0 ${h * .73} Q${w * .24} ${h * .54} ${w * .51} ${h * .72}
      Q${w * .75} ${h * .58} ${w} ${h * .69} V${h} H0Z`, '#38635e');
    path(ctx, `M0 ${h * .80} Q${w * .29} ${h * .67} ${w * .58} ${h * .78}
      Q${w * .79} ${h * .72} ${w} ${h * .75} V${h} H0Z`, '#27494a');
    rect(ctx, 0, floor, w, h - floor, gradient(ctx, 0, floor, 0, h, ['#526f64', '#243b40']));
    line(ctx, [[0, floor], [w, floor]], '#acb993', 2.5);
    line(ctx, [[0, floor + 37], [w, floor + 37]], '#b3c49a66', 1.5);
    for (let x = w * .09; x < w * .96; x += w * .088) {
      line(ctx, [[x, floor + 55], [x + w * .04, floor + 55]], '#bec29b86', 3);
    }
  });
}

function joint(origin, length, angle) {
  return [origin[0] + length * Math.sin(angle), origin[1] + length * Math.cos(angle)];
}

export function pose(action, t) {
  const gait = action === 'walk' || action === 'run';
  const run = action === 'run';
  const drive = Math.sin(Math.PI * t) ** .8;
  const cycle = t * TAU * (run ? 3 : 2);
  const leap = clamp((t - .17) / .64);
  const jumping = action === 'jump';
  const parabola = jumping ? 4 * leap * (1 - leap) : 0;
  const crouch = jumping ? 25 * Math.sin(Math.PI * clamp(t / .20)) +
    15 * Math.sin(Math.PI * clamp((t - .81) / .19)) : 0;
  const gesture = smooth(t / .21) * smooth((1 - t) / .24);
  const hip = [0, -113 + crouch + 9 * parabola + (gait ? Math.abs(Math.cos(cycle)) * 7 * drive : 0)];
  const tilt = gait ? (run ? 22 : 11) * drive : (jumping ? crouch * .42 + parabola * 11 : 0);
  const neck = [tilt, hip[1] - 81];
  const head = [tilt + 5, neck[1] - 32 + (action === 'nod' ? 12 * Math.sin(t * Math.PI) : 0)];
  const arms = [];
  const legs = [];
  for (const side of [-1, 1]) {
    const phase = cycle + (side < 0 ? Math.PI : 0);
    const ankle = [side * 15 + (gait ? Math.sin(phase) * (run ? 55 : 33) * drive : side * 31 * parabola),
      gait ? -Math.max(0, Math.cos(phase)) * (run ? 33 : 20) * drive : -parabola * (side < 0 ? 32 : 14)];
    const pocket = [side * 13, hip[1]];
    const dx = ankle[0] - pocket[0], dy = ankle[1] - pocket[1];
    const distance = Math.hypot(dx, dy);
    const bend = Math.sqrt(Math.max(0, 61 ** 2 - (distance / 2) ** 2));
    const knee = [pocket[0] + dx / 2 + dy * bend / distance, pocket[1] + dy / 2 - dx * bend / distance];
    legs.push([pocket, knee, ankle]);

    const shoulder = [neck[0] + side * 18, neck[1] + 9];
    let angle = side * .19 - (gait ? Math.sin(phase) * (run ? 1.15 : .58) * drive : 0);
    let reach = angle + .32;
    if (jumping) {
      angle += parabola * (side < 0 ? -.68 : 1.4);
      reach = angle + parabola * .57;
    } else if (side > 0 && action === 'wave') {
      angle = mix(angle, 1.62, gesture);
      reach = mix(reach, 2.84 + .41 * Math.sin(t * TAU * 3), gesture);
    } else if (side > 0 && action === 'point') {
      angle = mix(angle, 1.48, gesture);
      reach = mix(reach, 1.66, gesture);
    }
    const elbow = joint(shoulder, 45, angle);
    arms.push([shoulder, elbow, joint(elbow, 42, reach)]);
  }
  return { hip, neck, head, arms, legs, lift: 87 * parabola };
}

function drawFace(ctx, face, profile = false) {
  const { eyes, brows, mouth, open } = face;
  const ink = '#382928';
  const center = profile ? 20 : 7;
  const positions = profile ? [center] : [center - 11, center + 11];
  for (const [index, x] of positions.entries()) {
    const tilt = brows * (index === 1 ? -1 : 1);
    const browY = -12 - Math.max(0, eyes - .72) * 6;
    line(ctx, [[x - 5, browY - tilt * 5], [x + 5, browY + tilt * 5]], ink, 2.5);
    ellipse(ctx, x, -1, 3.2, 5.4 * eyes, ink);
    if (eyes > .8) ellipse(ctx, x + .8, -3.2, .9, 1.2, '#fff2c4');
  }
  const lip = 13 - mouth * 3;
  const width = open > .7 ? 6 : 8 + 4 * Math.abs(mouth);
  if (open > .7) ellipse(ctx, center + 2, lip + 1, width, 8.1 * open, ink);
  else path(ctx, `M${center - width} ${lip} Q${center + 1} ${lip + 13 * mouth} ${center + width} ${lip}
    Q${center + 1} ${lip + 13 * mouth + 13 * open} ${center - width} ${lip}Z`, ink, ink, 1.7);
}

export function drawStickman(ctx, { hip, neck, head, arms, legs, lift }, action, progress, face) {
  const outline = '#142a33';
  const front = '#f6e2ad';
  const far = '#a7bc9c';
  const stroke = (points, color) => {
    line(ctx, points, outline, 16);
    line(ctx, points, color, 10);
  };
  for (const [index, [start, knee, ankle]] of legs.entries()) {
    stroke([hip, start, knee, ankle, [ankle[0] + 17, ankle[1]]], index ? front : far);
  }
  stroke([neck, ...arms[0]], far);
  stroke([neck, hip], front);
  stroke([neck, ...arms[1]], front);
  ellipse(ctx, ...arms[1][2], 7, 7, '#efaf64');

  const [x, y] = neck;
  const momentum = travels.has(action) ? Math.sin(progress * Math.PI) : 0;
  const flutter = Math.sin(progress * TAU * 2) * 8 * momentum;
  path(ctx, `M${x + 11} ${y - 4} Q${x - 22} ${y + 13} ${x - 36 - 37 * momentum} ${y + 22 - 42 * momentum + flutter}
    L${x - 39 - 39 * momentum} ${y + 36 - 40 * momentum + flutter}
    Q${x - 20} ${y + 25} ${x + 13} ${y + 6}Z`, '#d97645');
  ellipse(ctx, x + 3, y + 2, 16, 7, '#f2aa63', -.16);

  ctx.save();
  ctx.translate(...head);
  ctx.rotate(action === 'nod' ? .24 * Math.sin(progress * Math.PI) : -.0024 * lift + momentum * .085);
  ctx.scale(1 - lift * .00048, 1 + lift * .00065);
  ellipse(ctx, 0, 0, 38, 37, outline);
  ellipse(ctx, 0, -1, 33, 32, gradient(ctx, -22, -31, 25, 29, ['#fff2bf', '#efd692', '#d5a671']));
  ellipse(ctx, -21, -15, 7, 3, '#fff6d1', -.90);
  drawFace(ctx, face);
  ctx.restore();
}

function drawTrackAction(ctx, action, progress, lift) {
  const strength = Math.sin(progress * Math.PI);
  if (action === 'run') {
    for (const [i, y] of [-130, -87, -23].entries()) {
      const length = (32 + 19 * i) * strength;
      if (length > 1) line(ctx, [[-75 - length, y + 5], [-75, y]], '#e2cda983', 3);
    }
  }
  if (action === 'jump' && progress > .80) {
    const spread = smooth((progress - .80) / .20);
    for (const direction of [-1, 1]) {
      const color = `rgba(239, 208, 148, ${.6 * (1 - spread)})`;
      line(ctx, [[direction * (44 + spread * 39), 1], [direction * (62 + spread * 40), -6 - lift * .15]], color, 3.2);
    }
  }
}

function drawIllustrated(ctx, { hip, neck, head, arms, legs }, action, progress, face) {
  for (const [index, leg] of legs.entries()) {
    line(ctx, leg, index ? '#334e53' : '#263a41', 23);
    const [x, y] = leg[2];
    line(ctx, [[x - 7, y], [x + 17, y]], index ? '#402b26' : '#5b3b30', 14);
    line(ctx, [[x + 1, y + 4], [x + 17, y + 4]], '#d39d73', 2.8);
  }
  const skin = '#c98562';
  const sweater = '#aa4c35';
  const arm = (bones, tone) => {
    const [shoulder, elbow, hand] = bones;
    line(ctx, [shoulder, elbow], tone, 22);
    line(ctx, [elbow, hand], tone, 17);
    ellipse(ctx, ...hand, 9, 10, skin, -.2);
  };
  arm(arms[0], '#854433');
  path(ctx, `M${neck[0] - 28} ${neck[1] + 14} Q${neck[0]} ${neck[1] - 8} ${neck[0] + 26} ${neck[1] + 14}
    L${hip[0] + 27} ${hip[1] + 8} Q${hip[0]} ${hip[1] + 21} ${hip[0] - 24} ${hip[1] + 7}Z`, sweater);
  line(ctx, [[neck[0] - 12, neck[1] + 18], [hip[0] - 10, hip[1] + 2]], '#c4724b', 2.5);
  ellipse(ctx, neck[0] + 3, neck[1] + 4, 23, 10, '#e6ac62', -.11);
  path(ctx, `M${neck[0] - 8} ${neck[1] + 7} q-8 24 -20 32 l11 10 q15 -15 18 -40Z`, '#e6ac62');
  arm(arms[1], '#ba5c3e');

  ctx.save();
  ctx.translate(...head);
  ctx.rotate(action === 'nod' ? .22 * Math.sin(progress * Math.PI) : -.035);
  ellipse(ctx, -5, -4, 36, 37, '#4e3228');
  ellipse(ctx, 6, 2, 33, 34, '#dda484');
  ellipse(ctx, -20, 7, 9, 11, skin);
  path(ctx, 'M-35 -5 Q-43 -47 0 -37 Q37 -37 37 -11 Q21 -20 9 -25 Q-2 -4 -20 -1Z', '#4e3228');
  path(ctx, 'M-34 -18 Q-34 -45 -5 -46 Q19 -47 35 -23 L30 -19 Q-1 -31 -34 -18Z', '#b75539');
  ellipse(ctx, 28, 10, 9, 5.5, '#cb816c');
  drawFace(ctx, face, true);
  ctx.restore();
}

export function createCharacter(stage, timeline, { width, height }, illustrated) {
  const canvas = surface(width, height);
  stage.append(canvas);
  const ctx = canvas.getContext('2d');
  const floor = height * .82;
  const scale = Math.min(width / 670, height / 465);
  const background = scenery(width, height, floor, illustrated);
  const layouts = new WeakMap();

  return ({ plan, scene, frame }) => {
    if (!layouts.has(plan)) {
      const cues = plan.characterBeats || [];
      const count = cues.filter(cue => travels.has(cue.action)).length;
      const initialX = width * (count ? .27 : .50);
      let nextX = initialX;
      const beats = cues.map(({ action, frame: start }, i) => {
        const end = Math.min(cues[i + 1]?.frame ?? scene.endFrame, start + Math.round(seconds[action] * timeline.fps));
        const x = nextX;
        const distance = travels.has(action) ? width * .46 / count : 0;
        nextX += distance;
        return { action, start, end, x, distance };
      });
      layouts.set(plan, { initialX, beats });
    }
    const { initialX, beats } = layouts.get(plan);
    const beat = beats.findLast(item => item.start <= frame);
    const progress = beat ? clamp((frame - beat.start) / Math.max(1, beat.end - beat.start)) : 0;
    const action = beat && progress < 1 ? beat.action : 'idle';
    const x = beat ? beat.x + beat.distance * (beat.action === 'jump' ? smooth((progress - .17) / .64) : smooth(progress)) : initialX;
    const figure = pose(action, progress);
    const expression = faceAt(plan, frame, action, progress, timeline.fps);
    ctx.drawImage(background, 0, 0);
    ellipse(ctx, x + scale * 6, floor + 11, scale * (59 + figure.lift * .21), scale * (8 + figure.lift * .034),
      illustrated ? '#634a3e45' : `rgba(16, 39, 43, ${.42 - figure.lift * .002})`);
    ctx.save();
    ctx.translate(x, floor);
    ctx.scale(scale, scale);
    if (!illustrated) drawTrackAction(ctx, action, progress, figure.lift);
    ctx.translate(0, -figure.lift);
    if (illustrated) drawIllustrated(ctx, figure, action, progress, expression.shape);
    else drawStickman(ctx, figure, action, progress, expression.shape);
    ctx.restore();

    const [headX, headY] = figure.head;
    const points = [...figure.arms.flat(), ...figure.legs.flat(), [headX - 37, headY - 47], [headX + 38, headY]];
    const outside = points.some(([px, py]) => x + px * scale < 0 || x + px * scale > width ||
      floor + (py - figure.lift) * scale < 0 || floor + (py - figure.lift) * scale > height);
    return { backend: 'Canvas 2D', primitives: illustrated ? 22 : 10, character: illustrated ? 'illustrated' : 'stickman',
      action, expression: expression.name, lift: figure.lift, violations: outside ? ['Character leaves the motion stage'] : [] };
  };
}
