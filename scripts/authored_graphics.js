/* Measured typography for editable Canvas artwork at an absolute frame. */
(function (studio) {
  'use strict';

  const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' });
  const clamp = value => Math.max(0, Math.min(1, value));
  const fontSpec = (family, weight, size) => `${weight} ${size}px ${JSON.stringify(family)}`;

  function layoutType(context, text, {
    family, weight = 400, maxSize, minSize = 12, maxWidth, tracking = 0, unit = 'character',
  }) {
    if (typeof family !== 'string' || !family.trim() || !Number.isInteger(weight) || weight < 100 || weight > 900 ||
        !Number.isInteger(maxSize) || !Number.isInteger(minSize) || minSize < 1 || maxSize < minSize ||
        !Number.isFinite(maxWidth) || maxWidth <= 0 || !Number.isFinite(tracking) ||
        !['character', 'word'].includes(unit) || typeof text !== 'string' || !text.trim() || /[\r\n]/.test(text)) {
      throw new Error('Typography needs a font, one line of text, a size range and a positive width.');
    }
    const tokens = unit === 'word' ? text.match(/\s+|\S+/gu) :
      Array.from(graphemes.segment(text), ({ segment }) => segment);

    function measure(size) {
      const font = fontSpec(family, weight, size);
      context.font = font;
      let cursor = 0, left = 0, right = 0, ascent = 0, descent = 0;
      const spans = [];
      for (const token of tokens) {
        const ink = context.measureText(token);
        if (/\S/u.test(token)) {
          left = Math.min(left, cursor - ink.actualBoundingBoxLeft);
          right = Math.max(right, cursor + ink.actualBoundingBoxRight);
          ascent = Math.max(ascent, ink.actualBoundingBoxAscent);
          descent = Math.max(descent, ink.actualBoundingBoxDescent);
          spans.push({ text: token, x: cursor });
        }
        cursor += ink.width + tracking;
      }
      return { font, size, spans, left, ascent, descent, width: Math.max(right, cursor - tracking) - left };
    }

    context.save();
    try {
      context.textAlign = 'left';
      context.textBaseline = 'alphabetic';
      let best = measure(minSize);
      if (best.width > maxWidth) throw new Error('Typography cannot fit at the minimum size.');
      let lo = minSize + 1, hi = maxSize;
      while (lo <= hi) {
        const next = measure(Math.floor((lo + hi) / 2));
        if (next.width <= maxWidth) {
          best = next;
          lo = next.size + 1;
        } else {
          hi = next.size - 1;
        }
      }
      return { ...best, family, text };
    } finally {
      context.restore();
    }
  }

  function paintType(context, layout, {
    x, y, align = 'left', progress = 1, stagger = .25, lift = layout.size * .8,
    fill, clip = true, alpha = 1, designId, role = 'headline',
  }) {
    if (![x, y, progress, stagger, lift, alpha].every(Number.isFinite) ||
        stagger < 0 || stagger >= 1 || !['left', 'center', 'right'].includes(align)) {
      throw new Error('Typography placement needs finite coordinates, alignment and stagger below one.');
    }
    const offset = align === 'center' ? layout.width / 2 : align === 'right' ? layout.width : 0;
    const bounds = { left: x - offset, top: y - layout.ascent, width: layout.width,
      height: layout.ascent + layout.descent };
    if (progress <= 0 || alpha <= 0) return bounds;
    context.save();
    try {
      context.font = layout.font;
      context.textAlign = 'left';
      context.textBaseline = 'alphabetic';
      const opacity = context.globalAlpha * clamp(alpha);
      const canvas = context.canvas;
      if (designId && progress >= 1 && opacity > .05 && canvas.isConnected && studio.__amvTypeBounds) {
        const box = canvas.getBoundingClientRect(), matrix = context.getTransform();
        const corners = [bounds.left, bounds.left+bounds.width].flatMap(left =>
          [bounds.top, bounds.top+bounds.height].map(top => matrix.transformPoint({x:left,y:top})));
        const xs = corners.map(point => box.left + point.x * box.width / canvas.width);
        const ys = corners.map(point => box.top + point.y * box.height / canvas.height);
        const fontLoaded = [...document.fonts].some(face => face.family.replace(/^["']|["']$/g,'') === layout.family && face.status === 'loaded');
        studio.__amvTypeBounds.push({id:designId,role,text:layout.text,
          size:layout.size * Math.hypot(matrix.c,matrix.d) * box.height / canvas.height,
          rect:{left:Math.min(...xs),right:Math.max(...xs),top:Math.min(...ys),bottom:Math.max(...ys)},
          missingFont:fontLoaded ? null : layout.family});
      }
      if (fill !== undefined) context.fillStyle = fill;
      if (clip) {
        context.beginPath();
        context.rect(bounds.left - 1, bounds.top - 1, bounds.width + 2, bounds.height + 2);
        context.clip();
      }
      const origin = bounds.left - layout.left;
      layout.spans.forEach(({ text, x: span }, index) => {
        const delay = stagger * index / Math.max(1, layout.spans.length - 1);
        const local = clamp((progress - delay) / (1 - stagger));
        if (local === 0) return;
        const enter = 1 - (1 - local) ** 3;
        context.globalAlpha = opacity * enter;
        context.fillText(text, origin + span, y + (1 - enter) * lift);
      });
      return bounds;
    } finally {
      context.restore();
    }
  }

  studio.StudioMotionGraphics = Object.freeze({ layoutType, paintType });
})(globalThis);
