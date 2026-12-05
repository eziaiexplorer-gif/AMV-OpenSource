(() => {
  let ctx, w, h;
  window.StudioArtwork = {
    mount({root, width, height}) {
      const canvas = document.createElement('canvas');
      canvas.width = w = width;
      canvas.height = h = height;
      canvas.dataset.motionObject = 'pulse';
      root.append(canvas);
      ctx = canvas.getContext('2d');
    },
    paint({frame}) {
      const radius = Math.min(w, h) * .22;
      const t = Math.min(frame / 24, 1);
      const x = w * (.26 + .24 * t * t * (3 - 2 * t));
      const y = h * .50;
      ctx.fillStyle = '#182127';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#5d9c99';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.arc(w / 2, y, radius, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = '#f1ab7e';
      ctx.beginPath();
      ctx.arc(x, y, radius * .23, 0, Math.PI * 2);
      ctx.fill();
    }
  };
})();
