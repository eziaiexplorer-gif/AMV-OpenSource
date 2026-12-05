(() => {
  let ctx, w, h;
  const amber = '#de7b37';
  const teal = '#35675b';

  window.StudioArtwork = {
    mount({ root, width, height }) {
      const canvas = document.createElement('canvas');
      canvas.width = w = width;
      canvas.height = h = height;
      canvas.dataset.motionObject = 'heat-flow';
      root.append(canvas);
      ctx = canvas.getContext('2d');
    },
    paint({ scene, sceneFrame, fps }) {
      const storing = scene.round === 1;
      const fill = Math.min(1, sceneFrame / fps);
      const left = w * .11, y = h * .54;
      const nodes = [w * .22, w * .50, w * .78];
      const labels = ['SOLAR COLLECTOR', 'THERMAL STORE', 'HEAT TO USE'];
      ctx.fillStyle = '#f5eddb';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#223535';
      ctx.font = '600 95px serif';
      ctx.fillText(storing ? 'Store sunlight as heat' : 'Release heat after sunset', left, h * .30, w * .78);
      ctx.lineWidth = 6;
      ctx.strokeStyle = '#b6b3a0';
      ctx.beginPath();
      ctx.moveTo(nodes[0], y);
      ctx.lineTo(nodes[2], y);
      ctx.stroke();

      const [start, end] = storing ? [nodes[0], nodes[1]] : [nodes[1], nodes[2]];
      ctx.strokeStyle = amber;
      ctx.lineWidth = 13;
      ctx.beginPath();
      ctx.moveTo(start, y);
      ctx.lineTo(start + (end - start) * fill, y);
      ctx.stroke();

      nodes.forEach((x, index) => {
        ctx.fillStyle = index === (storing ? 0 : 2) ? amber : teal;
        ctx.beginPath();
        ctx.arc(x, y, index === 1 ? 56 : 39, 0, Math.PI * 2);
        ctx.fill();
        ctx.font = 'bold 29px sans-serif';
        ctx.fillStyle = '#223535';
        ctx.textAlign = 'center';
        ctx.fillText(labels[index], x, h * .67);
        ctx.textAlign = 'start';
      });
    },
  };
})();
