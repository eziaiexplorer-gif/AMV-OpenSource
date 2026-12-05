/* Optional Canvas choreography for authored artwork. Coordinates are x-right, y-down. */
(function (global) {
  'use strict';

  const builds = {
    lithe: { head: [16, 20], shoulder: 11, hip: 9, torso: 41, neck: 7, arm: [23, 22], leg: [30, 29], shoe: 14 },
    broad: { head: [19, 18], shoulder: 17, hip: 11, torso: 43, neck: 6, arm: [24, 22], leg: [29, 27], shoe: 16 },
    round: { head: [21, 19], shoulder: 15, hip: 15, torso: 35, neck: 5, arm: [21, 21], leg: [23, 22], shoe: 13 },
  };
  const faces = {
    neutral: [1, 0, 0, 0, 0],
    sleepy: [.18, -.9, .1, -.12, .04],
    surprised: [1.6, 3.5, .1, -.12, .94],
    worried: [.77, 1.5, -.85, -.8, .14],
    focused: [.68, -1, .7, -.22, .02],
    happy: [.62, 1.9, 0, 1, .36],
    relieved: [.38, 0, -.3, .73, .12],
  };
  const appearances = ['cutout', 'painted'];
  const haircuts = ['knot', 'crop', 'bob', 'curls'];
  const outfits = ['satchel', 'uniform', 'coat', 'apron', 'vest', 'cardigan'];
  const gestures = ['relaxed', 'pinch', 'palm', 'grip'];
  const colors = ['skin', 'shade', 'hair', 'cloth', 'trim', 'leg', 'ink'];
  const TAU = 2 * Math.PI;
  const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(x, hi));
  const lerp = (a, b, t) => a + (b - a) * t;
  const mix = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));
  const ease = x => { const u = clamp(x); return u * u * (3 - 2 * u); };
  const curves = { linear: clamp, smooth: ease, out: x => 1 - (1 - clamp(x)) ** 3 };
  const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
  const mul = (a, s) => [a[0] * s, a[1] * s];
  const length = ([x, y]) => Math.hypot(x, y);
  const rotate = ([x, y], a) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)];
  const number = (v, lo, hi) => Number.isFinite(v) && lo <= v && v <= hi;
  const point = v => Array.isArray(v) && v.length === 2 && v.every(Number.isFinite);
  const pair = (value, valid) => Array.isArray(value) && value.length === 2 && value.every(valid);

  function need(valid, field) {
    if (!valid) throw new TypeError('Character rig v1: invalid ' + field);
  }

  function fields(obj, allowed, field) {
    need(obj && typeof obj === 'object' && !Array.isArray(obj) &&
      Object.keys(obj).every(key => allowed.includes(key)), field + ' fields');
  }

  function create(spec) {
    fields(spec, ['version', 'style', 'build', 'hair', 'outfit', 'palette'], 'identity');
    need(spec.version === 1, 'identity version');
    need(appearances.includes(spec.style), 'style');
    need(Object.hasOwn(builds, spec.build), 'build');
    need(haircuts.includes(spec.hair), 'hair');
    need(outfits.includes(spec.outfit), 'outfit');
    fields(spec.palette, colors, 'palette');
    for (const key of colors) need(typeof spec.palette[key] === 'string' && /^#[a-f\d]{6}$/i.test(spec.palette[key]), 'palette.' + key);
    return Object.freeze({ ...spec, palette: Object.freeze({ ...spec.palette }) });
  }

  // Keys use authored frame coordinates, including their optional incoming easing.
  function track(keys) {
    need(Array.isArray(keys) && keys.length > 0, 'track');
    const first = keys[0]?.[1];
    const array = Array.isArray(first);
    const entries = keys.map((key, index) => {
      need(Array.isArray(key) && (key.length === 2 || key.length === 3), 'keyframe');
      const [time, value, curve = 'smooth'] = key;
      need(Number.isFinite(time) && (index === 0 || time > keys[index - 1][0]), 'keyframe time');
      need(array ? Array.isArray(value) && value.length === first.length && value.every(Number.isFinite)
        : Number.isFinite(value), 'keyframe value');
      need(Object.hasOwn(curves, curve), 'keyframe easing');
      return [time, array ? value.slice() : value, curves[curve]];
    });
    return time => {
      need(Number.isFinite(time), 'track time');
      const right = entries.findIndex(entry => time < entry[0]);
      if (right <= 0) {
        const value = entries[right === 0 ? 0 : entries.length - 1][1];
        return array ? value.slice() : value;
      }
      const [a, from] = entries[right - 1];
      const [b, to, curve] = entries[right];
      const t = curve((time - a) / (b - a));
      return array ? mix(from, to, t) : lerp(from, to, t);
    };
  }

  function sceneTime(sceneFrame, scene, authoredFrames) {
    need(Number.isSafeInteger(authoredFrames) && authoredFrames >= 2, 'authored frame count');
    const lastFrame = scene.endFrame - scene.startFrame - 1;
    if (lastFrame === authoredFrames - 1) return clamp(sceneFrame, 0, lastFrame);
    return clamp(sceneFrame / Math.max(1, lastFrame)) * (authoredFrames - 1);
  }

  function expression(from, to = from, progress = 0) {
    need(Object.hasOwn(faces, from) && Object.hasOwn(faces, to), 'expression');
    need(Number.isFinite(progress), 'expression weight');
    return mix(faces[from], faces[to], clamp(progress));
  }

  function blink(time, center, span = 9) {
    need(Number.isFinite(time) && Number.isFinite(center) && Number.isFinite(span) && span > 0, 'blink timing');
    return 1 - ease(Math.abs(time - center) / (span / 2));
  }

  function stand(rig, x, ground, scale = 1) {
    const d = builds[rig.build];
    const stepWidth = d.hip * .75 * scale;
    return {
      root: [x, ground - (d.leg[0] + d.leg[1] + 2.3) * scale], scale,
      feet: [[x - stepWidth, ground], [x + stepWidth, ground]],
    };
  }

  // Feet travel only in swing. The root accelerates and brakes across the walk.
  function walk(rig, { from, to, ground, scale = 1 }, progress) {
    need([from, to, ground].every(Number.isFinite) && number(scale, .1, 10) &&
      Number.isFinite(progress), 'walk dimensions');
    const d = builds[rig.build];
    const t = clamp(progress);
    const ramp = .13;
    const distance = Math.abs(to - from);
    const direction = Math.sign(to - from) || 1;
    const steps = Math.max(2, Math.ceil(distance / (Math.min(...d.leg) * .73 * scale)));
    const initial = stand(rig, from, ground, scale);
    if (!distance) return { pose: initial, planted: [true, true] };
    const finish = stand(rig, to, ground, scale);
    const q = t * steps;
    const index = Math.min(steps - 1, Math.floor(q));
    const u = q - index;
    const first = direction > 0 ? 0 : 1;
    const swing = (first + index) % 2;
    const feet = initial.feet;
    const target = k => k >= steps - 2 ? finish.feet[(first + k) % 2][0]
      : lerp(from, to, (k + 1.48) / steps);
    for (let k = Math.max(0, index - 2); k < index; k++) {
      feet[(first + k) % 2][0] = target(k);
    }
    const through = clamp((u - .07) / .86);
    const lift = Math.sin(Math.PI * through) ** 2;
    feet[swing] = [lerp(feet[swing][0], target(index), ease(through)), ground - lift * 8 * scale];
    const progressAt = p => p < ramp ? p * p / (2 * ramp) : p - ramp / 2;
    const x = t <= .5 ? progressAt(t) / (1 - ramp) : 1 - progressAt(1 - t) / (1 - ramp);
    const rootX = lerp(from, to, x);
    // Lower the pelvis for the wider double support interval. This preserves reach.
    const hipWidth = d.hip * (1 - .76 * .43) * scale;
    const span = Math.max(...feet.map((foot, i) => Math.abs(rootX + (i ? hipWidth : -hipWidth) - foot[0])));
    const hipHeight = Math.sqrt(Math.max(0, ((d.leg[0] + d.leg[1] - .85) * scale) ** 2 - span ** 2));
    const envelope = ease(t * steps) * ease((1 - t) * steps);
    const root = [rootX, lerp(initial.root[1], ground - hipHeight - 3 * scale + .75 * lift * scale, envelope)];
    const lean = direction * envelope * .11;
    const footAngles = [0, 0];
    footAngles[swing] = direction * .39 * lift * (2 * through - 1);
    const planted = [true, true];
    planted[swing] = through <= 0 || through >= 1;
    const counter = Math.cos(q * Math.PI) * envelope * direction * 9 * scale;
    const swingArms = [-counter, counter].map((offset, i) =>
      ({ at: [rootX + offset + (i ? 8 : -8) * scale, root[1] + (-d.torso + d.arm[0] + d.arm[1] - 1.5) * scale - Math.abs(offset) * .39],
        angle: Math.PI / 2 + offset / (50 * scale), gesture: 'relaxed' }));
    return { pose: { ...initial, root, feet, footAngles, turn: direction * .76, lean, hands: swingArms }, planted };
  }

  // cycles is continuous stride time. A full cycle returns the same leg to
  // contact one stride farther along; both feet leave the ground between stances.
  function run(rig, {x, ground, direction = 1, scale = 1}, cycles) {
    need([x,ground,cycles].every(Number.isFinite) && Math.abs(direction) === 1 &&
      number(scale,.1,10), 'running dimensions');
    const d = builds[rig.build];
    const leg = (d.leg[0]+d.leg[1])*scale;
    const stride = direction*leg*1.24;
    const stance = .36;
    const rootX = x+cycles*stride;
    const root = [rootX, ground-leg*(.82-.05*Math.cos((cycles-stance/2)*2*TAU))];
    const planted = [];
    const feet = [-1,1].map((side,i) => {
      const step = cycles+i/2;
      const phase = step-Math.floor(step);
      const swing = clamp((phase-stance)/(1-stance));
      planted.push(phase < stance);
      return [x+(Math.floor(step)-i/2+stance/2+ease(swing))*stride+side*d.hip*.62*scale,
        ground-leg*.28*Math.sin(Math.PI*swing)**2];
    });
    const hands = [-1,1].map(side => {
      const counter = direction*side*Math.cos(TAU*(cycles-stance/2));
      return {at:[rootX+scale*(side*d.shoulder*.6+counter*d.arm[0]*.63),
        root[1]+scale*(8-d.torso+d.arm[0]*(.9-.18*counter))],angle:1.1+counter*.32,gesture:'relaxed'};
    });
    return {pose:{root,feet,hands,scale,turn:direction*.88,lean:direction*.13}, planted};
  }

  // seat is the pelvis contact point in stage space. Approaching and leaving
  // the same seat use the same progress in opposite directions.
  function sit(rig, {x,ground,seat,scale=1,direction=1}, progress) {
    need(Number.isFinite(x) && Number.isFinite(ground) && point(seat) && seat[1]<ground &&
      number(scale,.1,10) && Math.abs(direction)===1 && Number.isFinite(progress), 'seat dimensions');
    const pose = stand(rig,x,ground,scale);
    const t = ease(progress);
    pose.root = mix(pose.root,seat,t);
    pose.turn = direction*.85;
    pose.lean = direction*(.27*Math.sin(t*Math.PI)+.04*t);
    return {pose, seated:t===1};
  }

  function chain(origin, target, upper, lower, bend) {
    const delta = sub(target, origin);
    const dist = length(delta);
    const axis = dist > 1e-9 ? mul(delta, 1 / dist) : [0, 1];
    // Clip the endpoint to the reachable annulus, preserving both segment lengths.
    const reach = clamp(dist, Math.abs(upper - lower) + 1e-5, upper + lower - 1e-5);
    const along = (upper * upper + reach * reach - lower * lower) / (2 * reach);
    const rise = Math.sqrt(Math.max(0, upper * upper - along * along));
    const joint = add(add(origin, mul(axis, along)), mul([-axis[1], axis[0]], rise * bend));
    const end = add(origin, mul(axis, reach));
    return { origin, joint, end, gap: length(sub(target, end)) };
  }

  function solve(rig, state) {
    fields(state, ['root', 'scale', 'turn', 'lean', 'tilt', 'feet', 'footAngles', 'hands', 'face', 'gaze', 'blink'], 'pose');
    const {
      root, scale = 1, turn = .62, lean = 0, tilt = 0, feet, footAngles = [0, 0],
      hands = [null, null], face = faces.neutral, gaze = null, blink = 0,
    } = state;
    need(point(root) && pair(feet, point), 'root or soles');
    need(number(scale, .1, 10) && number(turn, -1, 1) && number(lean, -1.6, 1.6) &&
      number(tilt, -1.2, 1.2), 'scale or pose angles');
    need(pair(footAngles, angle => number(angle, -1.2, 1.2)), 'foot angles');
    const channels = [[0, 1.7], [-2, 4], [-1, 1], [-1, 1], [0, 1]];
    need(Array.isArray(face) && face.length === channels.length &&
      face.every((value, i) => number(value, ...channels[i])), 'expression channels');
    need((gaze === null || point(gaze)) && number(blink, 0, 1), 'gaze or blink');
    need(pair(hands, hand => hand === null || typeof hand === 'object'), 'hands');
    const d = builds[rig.build];
    const dir = turn < 0 ? -1 : 1;
    const extent = 1 - Math.abs(turn) * .43;
    const body = local => add(root, mul(rotate(local, lean), scale));
    const head = body([6 * turn, -d.torso - d.neck - d.head[1] + 3]);
    const arms = [], legs = [];
    for (const [i, side] of [-1, 1].entries()) {
      const hip = add(root, [side * d.hip * extent * scale, -scale]);
      const shoe = feet[i];
      const ankle = add(shoe, mul(rotate([0, -4], footAngles[i]), scale));
      const leg = chain(hip, ankle, d.leg[0] * scale, d.leg[1] * scale, -dir);
      legs.push({ ...leg, sole: add(shoe, sub(leg.end, ankle)), desired: shoe, angle: footAngles[i] });
      const shoulder = body([side * d.shoulder * extent + 3 * turn, -d.torso + 4 + side * turn * 2]);
      const hand = hands[i] ?? { at: body([side * d.shoulder * .91 + 2 * turn, -d.torso + d.arm[0] + d.arm[1] - 1.5]), angle: Math.PI / 2, gesture: 'relaxed' };
      fields(hand, ['at', 'angle', 'gesture'], 'hand');
      need(point(hand.at) && Number.isFinite(hand.angle) && gestures.includes(hand.gesture), 'hand anchor or gesture');
      const offset = mul(rotate([3.4, 0], hand.angle), scale);
      const arm = chain(shoulder, sub(hand.at, offset), d.arm[0] * scale, d.arm[1] * scale, dir);
      arms.push({ ...arm, palm: add(arm.end, offset), desired: hand.at, angle: hand.angle, gesture: hand.gesture });
    }
    return { root, scale, turn, lean, tilt, gaze, face, blink, head, arms, legs, far: turn < 0 ? 1 : 0 };
  }

  function shape(c, path, fill, stroke, width = 1) {
    const p = new Path2D(path);
    if (fill) { c.fillStyle = fill; c.fill(p); }
    if (stroke) { c.strokeStyle = stroke; c.lineWidth = width; c.stroke(p); }
  }
  function ellipse(c, x, y, rx, ry, fill) {
    c.beginPath();
    c.ellipse(x, y, rx, ry, 0, 0, TAU);
    c.fillStyle = fill;
    c.fill();
  }
  function line(c, from, to, fill, width) {
    c.beginPath(); c.moveTo(...from); c.lineTo(...to);
    c.strokeStyle = fill; c.lineWidth = width; c.stroke();
  }
  function tone(c, rig, color, shade, height) {
    if (rig.style === 'cutout') return color;
    const wash = c.createLinearGradient(-16, -height * .85, 19, height * .8);
    wash.addColorStop(0, color);
    wash.addColorStop(.55, color);
    wash.addColorStop(1, shade);
    return wash;
  }

  function limb(c, from, to, top, end, fill, edge) {
    c.save();
    c.translate(...from);
    const delta = sub(to, from), len = length(delta);
    c.rotate(Math.atan2(delta[1], delta[0]));
    shape(c, 'M0 ' + (-top) + ' L' + len + ' ' + (-end) + ' Q' + (len + end) + ' 0 ' + len + ' ' + end +
      ' L0 ' + top + ' Q' + (-top) + ' 0 0 ' + (-top) + 'Z', fill, edge, .9);
    c.restore();
  }

  function drawLeg(c, rig, bones, i) {
    const l = bones.legs[i], s = bones.scale, p = rig.palette;
    const wide = builds[rig.build].hip * .57 * s;
    const far = i === bones.far;
    const shade = far && rig.style === 'painted' ? p.ink : p.leg;
    limb(c, l.origin, l.joint, wide, wide * .77, shade, p.ink);
    limb(c, l.joint, l.end, wide * .77, wide * .63, shade, p.ink);
    c.save(); c.translate(...l.sole); c.rotate(l.angle);
    c.scale((bones.turn < 0 ? -1 : 1) * s, s);
    const toe = builds[rig.build].shoe * .79;
    shape(c, 'M-5 -8 Q-1 -10 4 -7 L' + toe + ' -5 Q' + (toe + 4) + ' -4 ' + toe +
      ' 0 H-6 Q-7 -2 -5 -8Z', p.ink);
    line(c, [-4, -1], [toe - 1, -1], far ? p.shade : p.trim, 1);
    c.restore();
  }

  function drawHand(c, rig, bones, i) {
    const hand = bones.arms[i], p = rig.palette;
    c.save();
    c.translate(...hand.palm); c.rotate(hand.angle); c.scale(bones.scale, bones.scale);
    c.lineCap = c.lineJoin = 'round';
    if (hand.gesture === 'palm') {
      shape(c, 'M-5 -3 Q-2 -5 1 -3 L5 -5 Q7 -5 7 -3 L4 -1 8 -2 Q10 -1 8 1 L5 2 8 3 Q8 5 5 5 L1 4 Q-3 6 -5 3Z',
        p.skin, p.ink, .8);
    } else if (hand.gesture === 'pinch') {
      shape(c, 'M-5 -3 Q0 -5 6 -2 Q8 0 5 1 L2 0 Q6 4 3 5 L-3 4 Q-6 2 -5 -3Z', p.skin, p.ink, .8);
    } else {
      ellipse(c, 0, 0, 5.1, 3.9, p.skin);
      if (hand.gesture === 'grip') shape(c, 'M2 -2 Q0 1 2 3', null, p.shade, 1.1);
    }
    c.restore();
  }

  function drawArm(c, rig, bones, i) {
    const a = bones.arms[i], s = bones.scale, p = rig.palette;
    const width = s * (rig.build === 'lithe' ? 4.8 : 6.1);
    const sleeved = ['coat', 'cardigan'].includes(rig.outfit) ? .78 : .19;
    const cuff = mix(a.joint, a.end, sleeved);
    limb(c, a.origin, a.joint, width, width * .82, p.cloth, p.ink);
    limb(c, a.joint, a.end, width * .74, width * .58, p.skin, p.ink);
    limb(c, a.joint, cuff, width * .82, width * .72, p.cloth, null);
    if (sleeved > .5) ellipse(c, cuff[0], cuff[1], width * .65, width * .55, p.trim);
    drawHand(c, rig, bones, i);
  }

  function drawTorso(c, rig, bones) {
    const d = builds[rig.build], p = rig.palette;
    const collar = -d.torso, w = d.shoulder + 1, hip = d.hip + 3;
    const coat = rig.outfit === 'coat' || rig.outfit === 'apron';
    const hem = coat ? 9 : 3;
    c.save(); c.translate(...bones.root); c.rotate(bones.lean); c.scale(bones.scale, bones.scale);
    const fill = tone(c, rig, p.cloth, p.shade, d.torso);
    shape(c, 'M' + (-w + 5) + ' ' + (collar + 2) + ' Q0 ' + (collar - 8) + ' ' + (w - 4) + ' ' + (collar + 2) +
      ' Q' + (w + 3) + ' ' + (collar + 7) + ' ' + (hip - 2) + ' -17 L' + hip + ' ' + hem +
      ' Q0 ' + (hem + 5) + ' ' + (-hip) + ' ' + hem +
      ' L' + (-hip + 2) + ' -17 Q' + (-w - 3) + ' ' + (collar + 7) + ' ' + (-w + 5) + ' ' + (collar + 2) + 'Z',
    fill, p.ink, rig.style === 'cutout' ? 1.5 : .85);
    const seam = bones.turn * 6;
    if (rig.outfit === 'apron' || rig.outfit === 'vest') {
      shape(c, 'M-9 ' + (collar + 3) + ' L-6 -23 H7 L10 ' + (collar + 1) +
        ' L13 ' + (collar + 4) + ' L' + (hip - 2) + ' ' + hem + ' Q0 ' + (hem + 4) + ' ' + (-hip + 2) + ' ' +
        hem + ' L-13 ' + (collar + 4) + 'Z', p.trim, p.ink, .8);
      shape(c, 'M-5 -6 L8 -7 L6 2 Q0 5 -5 3Z', null, p.ink, .85);
    } else {
      shape(c, 'M-8 ' + (collar + 1) + ' L' + seam + ' ' + (collar + 10) +
        ' L9 ' + (collar + 1) + ' L13 ' + (collar + 5) + ' L' + seam + ' ' + (collar + 14) +
        ' L-13 ' + (collar + 6) + 'Z', p.trim);
      line(c, [seam, collar + 12], [seam + 1, hem - 2], p.shade, .9);
      for (let y = collar + 16; y < hem - 4; y += 8) ellipse(c, seam + 2, y, .85, .85, p.trim);
      if (rig.outfit === 'uniform') shape(c, 'M-10 -27 H-3 V-20 Q-7 -17 -10 -20Z', p.trim);
    }
    if (rig.outfit === 'satchel') {
      line(c, [10, collar + 4], [-10, -3], p.ink, 2.7);
      shape(c, 'M-16 -11 Q-11 -15 -4 -11 L0 7 Q-7 12 -16 8Z', p.trim, p.ink, 1.35);
      shape(c, 'M-16 -8 Q-9 -4 -4 -9 M-10 -5l1 3', null, p.shade, 1);
    }
    c.restore();
  }

  function drawFace(c, rig, bones) {
    const d = builds[rig.build], p = rig.palette;
    const [rx, ry] = d.head;
    const [open, raise, slope, smile, mouth] = bones.face;
    const yaw = bones.turn, nose = yaw * rx * .48;
    const squint = Math.max(.06, open * (1 - bones.blink) * 2.5);
    const angle = bones.lean * .48 + bones.tilt;
    c.save();
    c.translate(...bones.head); c.rotate(angle); c.scale(bones.scale, bones.scale);
    const side = yaw < 0 ? -1 : 1;
    const edge = rig.style === 'cutout' ? 1.35 : .8;
    const color = tone(c, rig, p.skin, p.shade, ry);
    if (rig.hair === 'bob') {
      shape(c, 'M-18 -5 Q-24 -28 -5 -30 Q23 -29 21 -5 L23 17 Q4 24 -24 18Z', p.hair, p.ink, edge);
    } else if (rig.hair === 'knot') {
      ellipse(c, -side * 16, -16, 11, 12, p.hair);
      shape(c, 'M' + (-side * 23) + ' -19 Q' + (-side * 19) + ' -24 ' + (-side * 12) + ' -22', null, p.trim, 1.3);
    }
    ellipse(c, -side * rx * .91, 3, 4.1, 5.3, p.skin);
    shape(c, 'M' + (-rx) + ' 0 Q' + (-rx - 4) + ' ' + (-ry - 4) + ' -2 ' + (-ry) +
      ' Q' + (rx + 4) + ' ' + (-ry - 5) + ' ' + rx + ' 1 Q' + (rx + 1) + ' ' + (ry - 1) + ' ' + (nose * .65) +
      ' ' + ry + ' Q' + (-rx * .94) + ' ' + (ry + 1) + ' ' + (-rx) + ' 0Z', color, p.ink, edge);
    c.save(); c.scale(side, 1);
    if (rig.hair === 'curls') {
      ellipse(c, -5, -ry + 1, rx * .92, 9, p.hair);
      for (const [x, y, r] of [[-16, -11, 7], [-14, -19, 7], [-5, -24, 8], [4, -24, 8], [13, -20, 7], [17, -15, 6]]) {
        ellipse(c, x, y, r, r * .9, p.hair);
      }
      shape(c, 'M-14 -17 q5 -4 8 -1 M0 -22 q5 -4 9 0', null, p.shade, 1.15);
    } else {
      const fringe = rig.hair === 'crop' ? 'Q12 -13 5 -12 L-10 -15 L-14 -1 L' : 'Q10 -8 2 -15 Q-2 -3 -11 -6 L-12 1 L';
      shape(c, 'M' + (-rx) + ' 3 Q' + (-rx - 6) + ' ' + (-ry + 4) + ' -13 ' + (-ry - 1) +
        ' Q0 ' + (-ry - 12) + ' ' + (rx - 2) + ' ' + (-ry + 2) + ' L' + rx + ' -9 ' +
        fringe + (-rx) + ' 3Z', p.hair, p.ink, edge);
      shape(c, 'M-13 -15 Q-4 -24 8 -20 M-15 -11 Q-10 -18 -2 -18', null, p.shade, 1.05);
    }
    c.restore();
    const gaze = bones.gaze ? rotate(sub(bones.gaze, bones.head), -angle) : [yaw * 25, 0];
    const lookX = clamp(gaze[0] / 56, -1, 1), lookY = clamp(gaze[1] / 75, -1, 1);
    for (const side of [-1, 1]) {
      const x = nose + side * rx * (.39 - .105 * Math.abs(yaw));
      const y = -2 + side * yaw * .8;
      const width = (4.4 + side * yaw * .65) * (rig.style === 'painted' ? 1.06 : 1);
      if (squint <= .42) {
        shape(c, 'M' + (x - width) + ' ' + y + ' Q' + x + ' ' + (y - 2 * smile) + ' ' + (x + width) + ' ' + y,
          null, p.ink, 1.2);
      } else {
        ellipse(c, x, y, width, squint + .25, '#fff1d8');
        ellipse(c, x + lookX * width * .48, y + lookY * squint * .42, 1.9, Math.min(3.3, squint), p.ink);
        if (squint >= 2) ellipse(c, x + lookX * width * .48 - .45, y + lookY * squint * .42 - .62, .48, .48, '#fff5dd');
      }
      const brow = y - 5.9 - raise;
      shape(c, 'M' + (x - width) + ' ' + (brow - side * slope * 1.4) + ' Q' + x + ' ' + (brow - 2) +
        ' ' + (x + width) + ' ' + (brow + side * slope * 1.4), null, p.hair, 1.52);
      if (rig.outfit === 'vest') {
        c.beginPath(); c.ellipse(x, y, width + 2.2, 5.9, 0, 0, TAU);
        c.strokeStyle = p.ink; c.lineWidth = 1; c.stroke();
      }
    }
    if (rig.outfit === 'vest') line(c, [nose - 2, -3], [nose + 2, -3], p.ink, 1);
    shape(c, 'M' + nose + ' 0 l' + (1.7 * side) + ' 5 q-1.4 1.5 -3.5 .25', null, p.shade, 1.08);
    if (rig.style === 'painted') {
      c.globalAlpha *= .46;
      ellipse(c, nose - 8, 6, 4.7, 2.1, p.shade);
      ellipse(c, nose + 8, 7, 3.8, 1.9, p.shade);
      c.globalAlpha /= .46;
    }
    const y = ry * .53, spread = 4.8 + smile * 2.5 - mouth;
    const corner = y - 1.8 * smile;
    const center = y + smile * 4.2;
    const gape = .7 + mouth * 5.1;
    shape(c, 'M' + (nose - spread) + ' ' + corner + ' Q' + nose + ' ' + (center - gape) + ' ' +
      (nose + spread) + ' ' + corner + ' Q' + nose + ' ' + (center + gape) + ' ' + (nose - spread) + ' ' + corner + 'Z',
      p.ink, p.ink, .65);
    if (mouth > .49) ellipse(c, nose, center + 1.1, spread * .37, Math.max(.05, mouth - .49) * 2.1, p.shade);
    if (rig.outfit === 'apron') ellipse(c, -side * rx * .88, 8, 1.8, 2.2, p.trim);
    c.restore();
  }

  function draw(c, rig, bones) {
    const s = bones.scale, p = rig.palette;
    c.save(); c.lineJoin = c.lineCap = 'round';
    drawLeg(c, rig, bones, bones.far);
    drawLeg(c, rig, bones, 1 - bones.far);
    drawArm(c, rig, bones, bones.far);
    line(c, add(bones.head, [0, builds[rig.build].head[1] * s - 2 * s]),
      add(bones.root, mul(rotate([0, -builds[rig.build].torso + 3], bones.lean), s)), p.skin, 10 * s);
    drawTorso(c, rig, bones);
    drawFace(c, rig, bones);
    drawArm(c, rig, bones, 1 - bones.far);
    c.restore();
  }

  const api = Object.freeze({ version: 1, create, track, sceneTime, expression, blink, stand, walk, run, sit, solve, draw, drawHand,
    solveChain: chain });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else global.StudioCharacterRig = api;
})(globalThis);
