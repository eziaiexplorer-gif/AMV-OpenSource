'use strict';

// Geometry from the active renderer, in that renderer's stage coordinates.
const rules = { 'safe-area': 1, 'viewport': 1, clipping: 1, overlap: 2 };
const targetName = /^[a-z][a-z0-9_.:-]{0,79}$/i;
const overlap = (a, b, slack = 2) => a && b &&
  Math.min(a.right,b.right)-Math.max(a.left,b.left)>slack &&
  Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>slack;

function validateOverrides(overrides, totalFrames) {
  if (!Array.isArray(overrides) || overrides.length > 50) throw Error('Design overrides must be an array of at most 50 exceptions');
  for (const entry of overrides) {
    if (!entry || !Object.hasOwn(rules, entry.rule) || !Array.isArray(entry.targets) ||
        entry.targets.length !== rules[entry.rule] || new Set(entry.targets).size !== entry.targets.length ||
        !entry.targets.every(id => typeof id === 'string' && targetName.test(id)) ||
        typeof entry.reason !== 'string' || !entry.reason.trim() || entry.reason.length > 300 ||
        !Number.isInteger(entry.startFrame) || !Number.isInteger(entry.endFrame) ||
        entry.startFrame < 0 || entry.endFrame <= entry.startFrame || entry.endFrame > totalFrames) {
      throw Error('Design override needs an allowed rule, exact target IDs, a reason and a bounded frame range');
    }
  }
}

function inspectDesign({ width, height, safe, labels, pairs = [], face, captionInk = [], allowedHandles = [], authorizedCopy = '' }, frame, overrides = []) {
  const issues = [], warnings = [], applied = [];
  function fail(rule, message, targets, overridable = true) {
    const entry = overridable && overrides.find(item => item.rule === rule && frame >= item.startFrame &&
      frame < item.endFrame && item.targets.length === targets.length && item.targets.every(id => targets.includes(id)));
    if (entry) applied.push(entry);
    else issues.push(message);
  }
  const handles = value => value.match(/(?<![\w.])@[a-z0-9_.-]+/gi) ?? [];
  const allowed = new Set([...allowedHandles,...handles(authorizedCopy)].map(value => value.toLowerCase()));
  const effectivePhoneScale = 360 / width;
  const readable = { headline: 16, caption: 12, body: 11, annotation: 9 };
  for (const label of labels) {
    const { id, rect: r, size, role, text = '' } = label;
    if (!r || ![r.left,r.top,r.right,r.bottom].every(Number.isFinite)) {
      issues.push(`Text geometry invalid: ${id}`);
      continue;
    }
    if (r.left < -2 || r.top < -2 || r.right > width + 2 || r.bottom > height + 2) fail('viewport', `Text outside viewport: ${id}`, [id]);
    if (r.left < (safe.left ?? 0) - 2 || r.right > width - (safe.right ?? 0) + 2 ||
        r.top < (safe.top ?? 0) - 2 || r.bottom > height - (safe.bottom ?? 0) + 2) {
      fail('safe-area', `Text outside safe area: ${id}`, [id]);
    }
    if (label.clipped) fail('clipping', `Text clipped: ${id}`, [id]);
    if (label.missingFont) issues.push(`Required font not used: ${id} (${label.missingFont})`);
    if (label.internal) issues.push(`Visible internal label: ${id}`);
    for (const value of handles(text)) {
      if (!allowed.has(value.toLowerCase())) issues.push(`Unrequested handle: ${value}`);
    }
    if (!label.container && Number.isFinite(size) && size < 16) issues.push(`Text too small: ${id}`);
    else if (!label.container && size * effectivePhoneScale < (readable[role] ?? 11)) warnings.push({ rule: 'small-type', target: id });
    if (role !== 'caption' && !label.container && text.trim().length > 160) warnings.push({ rule: 'text-density', target: id });
    if (label.contrast !== undefined && label.contrast < 3) warnings.push({ rule: 'low-flat-contrast', target: id, ratio: label.contrast });
  }
  for (const [a,b,message] of pairs) if (overlap(a.rect, b.rect)) fail('overlap', message || `Text blocks overlap: ${a.id} / ${b.id}`, [a.id,b.id]);
  if (face && captionInk.some(rect => overlap(rect,face,3))) fail('caption-face', 'Caption text covers tracked face', ['caption-dock'], false);
  return { hardFails: [...new Set(issues)], designWarnings: warnings, appliedOverrides: [...new Set(applied)] };
}

function summarizeDesign(frames, design) {
  const warnings = new Map(), applied = new Map();
  for (const { frame, designQuality: qa } of frames) {
    for (const warning of qa?.designWarnings ?? []) {
      const key = `${warning.rule}/${warning.target}`;
      if (!warnings.has(key)) warnings.set(key, { ...warning, firstFrame: frame });
    }
    for (const exception of qa?.appliedOverrides ?? []) applied.set(JSON.stringify(exception), exception);
  }
  return {
    route: design?.route ?? 'legacy', designWarnings: [...warnings.values()],
    appliedOverrides: [...applied.values()], creativeReview: { picture: 'pending', listening: 'pending' },
  };
}

module.exports = { validateOverrides, inspectDesign, summarizeDesign };
