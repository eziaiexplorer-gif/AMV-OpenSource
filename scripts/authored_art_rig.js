/* Opt-in geometry adapter for authored character art. No paths or materials. */
(function (global) {
  'use strict';

  const legacy = typeof module !== 'undefined' && module.exports
    ? require('./authored_character_rig.js') : global.StudioCharacterRig;

  function requireValue(condition, field) {
    if (!condition) throw new TypeError('Custom art rig v1: invalid ' + field);
  }

  function fields(value, allowed, field) {
    requireValue(value && typeof value === 'object' && !Array.isArray(value) &&
      Object.keys(value).every(key => allowed.includes(key)), field);
  }

  const pair = (value, check) => Array.isArray(value) && value.length === 2 &&
    check(value[0]) && check(value[1]);
  const point = value => pair(value, Number.isFinite);
  const direction = value => value === -1 || value === 1;

  function transform(origin, angle, scale) {
    return { origin, angle, scale };
  }

  function offset(angle, scale, [x, y]) {
    const cos = Math.cos(angle), sin = Math.sin(angle);
    return [(x * cos - y * sin) * scale, (x * sin + y * cos) * scale];
  }

  function place(part, local) {
    const [x, y] = offset(part.angle, part.scale, local);
    return [part.origin[0] + x, part.origin[1] + y];
  }

  function limbSpec(limb, field) {
    fields(limb, ['pivot', 'lengths', 'anchor', 'bend'], field);
    requireValue(point(limb.pivot), field + '.pivot');
    requireValue(pair(limb.lengths, length => Number.isFinite(length) && length >= 1 && length <= 5000),
      field + '.lengths');
    requireValue(point(limb.anchor) && direction(limb.bend), field + '.anchor or bend');
    return { pivot: limb.pivot.slice(), lengths: limb.lengths.slice(), anchor: limb.anchor.slice(), bend: limb.bend };
  }

  function solveLimb(body, limb, target, field) {
    fields(target, ['at', 'angle', 'bend'], field);
    const { at, angle = 0, bend = limb.bend } = target;
    requireValue(point(at) && Number.isFinite(angle) && direction(bend), field + ' target');
    const [dx, dy] = offset(angle, body.scale, limb.anchor);
    const chain = legacy.solveChain(place(body, limb.pivot), [at[0] - dx, at[1] - dy],
      limb.lengths[0] * body.scale, limb.lengths[1] * body.scale, bend);
    const segment = (start, end) => transform(start, Math.atan2(end[1] - start[1], end[0] - start[0]), body.scale);
    const tip = transform(chain.end, angle, body.scale);
    return {
      ...chain, desired: at.slice(), anchor: place(tip, limb.anchor), tip,
      upper: segment(chain.origin, chain.joint), lower: segment(chain.joint, chain.end),
    };
  }

  function create(spec) {
    fields(spec, ['version', 'head', 'arms', 'legs'], 'geometry');
    requireValue(spec.version === 1 && point(spec.head), 'geometry version or head pivot');
    requireValue(pair(spec.arms, Boolean) && pair(spec.legs, Boolean), 'two arms and two legs');
    const headPivot = spec.head.slice();
    const arms = spec.arms.map((limb, i) => limbSpec(limb, 'arms[' + i + ']'));
    const legs = spec.legs.map((limb, i) => limbSpec(limb, 'legs[' + i + ']'));
    return Object.freeze({
      solve(pose) {
        fields(pose, ['root', 'scale', 'lean', 'tilt', 'hands', 'feet'], 'pose');
        const { root, scale = 1, lean = 0, tilt = 0, hands, feet } = pose;
        requireValue(point(root) && Number.isFinite(scale) && scale >= .05 && scale <= 20 &&
          Number.isFinite(lean) && Number.isFinite(tilt), 'root, scale or angles');
        requireValue(pair(hands, Boolean) && pair(feet, Boolean), 'hand and foot targets');
        const body = transform(root.slice(), lean, scale);
        return {
          body,
          head: transform(place(body, headPivot), lean + tilt, scale),
          arms: arms.map((limb, i) => solveLimb(body, limb, hands[i], 'hands[' + i + ']')),
          legs: legs.map((limb, i) => solveLimb(body, limb, feet[i], 'feet[' + i + ']')),
        };
      },
    });
  }

  function paintPart(context, part, paint) {
    context.save();
    try {
      context.translate(...part.origin);
      context.rotate(part.angle);
      context.scale(part.scale, part.scale);
      paint(context);
    } finally {
      context.restore();
    }
  }

  function svgTransform(part) {
    return 'translate(' + part.origin.join(' ') + ') rotate(' + part.angle * 180 / Math.PI +
      ') scale(' + part.scale + ')';
  }

  const api = Object.freeze({ create, paintPart, svgTransform, track: legacy.track, sceneTime: legacy.sceneTime });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else global.StudioArtRig = api;
})(globalThis);
