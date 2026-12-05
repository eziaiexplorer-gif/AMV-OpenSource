(() => {
  let ctx, w, h;
  const ink = '#0a1824';
  const mint = '#7ad9bc';
  const coral = '#ff8f62';

  window.StudioArtwork = {
    mount({ root, width, height }) {
      const canvas = document.createElement('canvas');
      canvas.width = w = width;
      canvas.height = h = height;
      canvas.dataset.motionObject = 'signal';
      root.append(canvas);
      ctx = canvas.getContext('2d');
    },
    paint({ frame, fps }) {
      const t = frame / fps;
      const cx = w * .50;
      const cy = h * .52;
      const span = w * .32;
      const progress = Math.min(1, t / 2.4);
      const glow = ctx.createRadialGradient(cx, cy, 20, cx, cy, w);
      glow.addColorStop(0, '#203e4c');
      glow.addColorStop(1, ink);
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, w, h);
      ctx.lineWidth = 2;
      ctx.strokeStyle = '#416376';
      ctx.strokeRect(w * .085, h * .17, w * .83, h * .66);

      for (const ratio of [.24, .53, .78, 1]) {
        ctx.strokeStyle = ratio === 1 ? mint : '#416376';
        ctx.beginPath();
        ctx.arc(cx, cy, span * ratio, 0, Math.PI * 2);
        ctx.stroke();
      }

      const angle = -.5 * Math.PI + progress * Math.PI * 1.75;
      ctx.lineWidth = 7;
      ctx.strokeStyle = coral;
      ctx.beginPath();
      ctx.arc(cx, cy, span, -.5 * Math.PI, angle);
      ctx.stroke();
      ctx.fillStyle = coral;
      ctx.beginPath();
      ctx.arc(cx + Math.cos(angle) * span, cy + Math.sin(angle) * span, 18, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = '#e8f5ef';
      ctx.font = '600 104px sans-serif';
      ctx.fillText('Pulse Ring', w * .11, h * .265);
      ctx.font = '34px monospace';
      ctx.fillStyle = mint;
      ctx.fillText('SIGNAL TRACE', w * .115, h * .725);
      const label = progress < 1 ? 'ACQUIRING' : 'LOCKED';
      ctx.fillText(label, w * .115, h * .765);
    },
  };
})();
