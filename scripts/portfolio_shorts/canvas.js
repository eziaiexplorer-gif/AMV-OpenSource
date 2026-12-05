export const TAU = Math.PI * 2;
export const clamp = value => Math.min(1, Math.max(0, value));
export const mix = (a, b, amount) => a + (b - a) * amount;
export const smooth = value => {
  const p = clamp(value);
  return p * p * (3 - 2 * p);
};
export const range = (time, start, end) => smooth((time - start) / (end - start));
export const easeOut = value => 1 - (1 - clamp(value)) ** 3;

export function random(seed) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}

export function surface(width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

export function backdrop(width, height, paint) {
  const canvas = surface(width, height);
  paint(canvas.getContext('2d'), width, height);
  return canvas;
}

export function rect(ctx, x, y, width, height, color, radius = 0) {
  ctx.fillStyle = color;
  if (!radius) {
    ctx.fillRect(x, y, width, height);
    return;
  }
  ctx.beginPath();
  ctx.roundRect(x, y, width, height, radius);
  ctx.fill();
}

export function ellipse(ctx, x, y, rx, ry, color, angle = 0) {
  ctx.beginPath();
  ctx.ellipse(x, y, Math.max(.001, rx), Math.max(.001, ry), angle, 0, TAU);
  ctx.fillStyle = color;
  ctx.fill();
}

export function shape(ctx, coordinates, color, stroke, lineWidth = 2) {
  ctx.beginPath();
  ctx.moveTo(coordinates[0][0], coordinates[0][1]);
  for (const [x, y] of coordinates.slice(1)) ctx.lineTo(x, y);
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }
}

export function line(ctx, coordinates, color, width = 2) {
  ctx.beginPath();
  ctx.moveTo(coordinates[0][0], coordinates[0][1]);
  for (const [x, y] of coordinates.slice(1)) ctx.lineTo(x, y);
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.stroke();
}

export function path(ctx, data, color, stroke, width = 2) {
  const outline = new Path2D(data);
  if (color) {
    ctx.fillStyle = color;
    ctx.fill(outline);
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.lineWidth = width;
    ctx.stroke(outline);
  }
}

export function gradient(ctx, x, y, x2, y2, colors) {
  const brush = ctx.createLinearGradient(x, y, x2, y2);
  colors.forEach((color, index) => brush.addColorStop(index / (colors.length - 1), color));
  return brush;
}

export function glow(ctx, x, y, radius, color) {
  const brush = ctx.createRadialGradient(x, y, 0, x, y, radius);
  brush.addColorStop(0, color);
  brush.addColorStop(1, 'transparent');
  ellipse(ctx, x, y, radius, radius, brush);
}

export function grain(width, height, seed, opacity = .13) {
  return backdrop(width, height, ctx => {
    const next = random(seed);
    const samples = Math.round(width * height / 21);
    for (let index = 0; index < samples; index++) {
      ctx.fillStyle = next() < .52 ? '#fbead6' : '#362234';
      ctx.globalAlpha = next() * opacity;
      ctx.fillRect(Math.floor(next() * width), Math.floor(next() * height), 1 + next(), 1 + next() * 2);
    }
  });
}

export function drawText(ctx, value, x, y, options = {}) {
  const { size = 42, color = '#fff', weight = 700, align = 'left', font = 'Bricolage' } = options;
  ctx.font = weight + ' ' + size + 'px ' + font;
  ctx.textAlign = align;
  ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = color;
  ctx.fillText(value, x, y);
  return ctx.measureText(value);
}

export function arrow(ctx, x, y, angle, length, color) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  shape(ctx, [[0, 0], [-length, length * .52], [-length * .76, 0], [-length, -length * .52]], color);
  ctx.restore();
}

// Reveals a hand-drawn stroke over its actual length, at any requested time.
export function trace(ctx, data, length, progress, color, width) {
  if (progress <= 0) return;
  ctx.save();
  ctx.setLineDash([length, length]);
  ctx.lineDashOffset = length * (1 - clamp(progress));
  path(ctx, data, null, color, width);
  ctx.restore();
}
