(() => {
  let ctx, w, h;
  const copy = [['GATHER', 'THE SIGNAL'], ['GIVE IT', 'A SHAPE']];
  const rise = t => 1 - (1 - Math.max(0, Math.min(t, 1))) ** 3;

  window.StudioArtwork = {
    mount({ root, width, height }) {
      const canvas = document.createElement('canvas');
      canvas.width = w = width;
      canvas.height = h = height;
      canvas.dataset.motionObject = 'kinetic-type';
      root.append(canvas);
      ctx = canvas.getContext('2d');
    },
    paint({ scene, sceneFrame, fps }) {
      const stage = scene.round - 1;
      const rows = copy[stage];
      ctx.fillStyle = stage ? '#142b28' : '#efe8d7';
      ctx.fillRect(0, 0, w, h);
      const pale = stage ? '#e7ecdc' : '#142b28';
      const accent = stage ? '#e59b65' : '#b85133';
      const x = w * .13;
      ctx.fillStyle = accent;
      ctx.fillRect(x, h * .31, (w * .74) * rise(sceneFrame / (.33 * fps)), 8);

      rows.forEach((row, index) => {
        const reveal = rise((sceneFrame / fps - index * .20) / .42);
        ctx.save();
        ctx.beginPath();
        ctx.rect(x - 5, h * (.39 + index * .145), w * .74 + 10, h * .125);
        ctx.clip();
        ctx.font = `700 ${w * .126}px sans-serif`;
        ctx.fillStyle = index ? accent : pale;
        ctx.textBaseline = 'middle';
        ctx.fillText(row, x, h * (.45 + index * .145 + .095 * (1 - reveal)), w * .74);
        ctx.restore();
      });
    },
  };
})();
