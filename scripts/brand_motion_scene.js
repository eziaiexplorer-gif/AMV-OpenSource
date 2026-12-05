/* Browser canvas scene. The path geometry, palette, copy, sequence and score live in the brief. */
(() => {
  const W = 1920, H = 1080, TAU = Math.PI * 2;
  const clamp = x => Math.max(0, Math.min(1, x));
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); }; // cubic Bézier with level end tangents
  const settle = x => x <= 0 ? 0 : x >= 1 ? 1 : 1 - Math.exp(-7.6*x) * (Math.cos(8*x) + .95*Math.sin(8*x));
  const number = /[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g;

  function color(a, b, t) {
    const rgb = h => h[0]==='#' ? [1,3,5].map(i => parseInt(h.slice(i,i+2),16)) : h.match(/\d+/g).map(Number);
    const end = rgb(b);
    return 'rgb(' + rgb(a).map((v,i) => Math.round(mix(v,end[i],clamp(t)))).join(',') + ')';
  }
  function polygon(c, points) {
    c.beginPath();
    points.forEach(([x,y],i) => i ? c.lineTo(x,y) : c.moveTo(x,y));
    c.closePath();
  }
  function label(c, value, x, y, size = 21, align = 'left') {
    c.font = '400 ' + size + 'px Plex';
    c.textAlign = align;
    c.fillText(value.toLocaleUpperCase(), x, y);
    c.textAlign = 'left';
  }
  function segment(c, x,y,x2,y2) {
    c.beginPath(); c.moveTo(x,y); c.lineTo(x2,y2); c.stroke();
  }
  function typeLine(c, word, x, base, size, face, progress, weight = 400) {
    c.save();
    c.font = weight + ' ' + size + 'px ' + face;
    const right = c.measureText(word).actualBoundingBoxRight;
    const available = W - x - 96;
    if (right > available && available > 0) {
      size = Math.floor(size * available / right);
      c.font = weight + ' ' + size + 'px ' + face;
    }
    c.beginPath(); c.rect(x-32, base-size*1.07, W, size*1.33); c.clip();
    c.fillText(word, x, base + (1-settle(progress)) * size*1.4);
    c.restore();
  }
  function imprint(part, progress) {
    if (progress >= 1 || !part.from) return part.solid;
    let i = 0;
    return new Path2D(part.path.replace(number, v => mix(part.numbers[i++], Number(v), progress).toFixed(3)));
  }
  function mark(c, parts, x, y, scale, progress, fill, outline = false) {
    c.save(); c.translate(x,y); c.scale(scale,scale);
    parts.forEach((part,i) => {
      const delay = parts.length > 1 ? .22*i/(parts.length-1) : 0;
      const k = clamp((progress-delay)/(1-.22)), travel = 1-settle(k);
      c.save(); c.translate(travel*part.travel[0], travel*part.travel[1]);
      c.rotate(travel*part.travel[2]*Math.PI/180);
      const p = imprint(part, ease(k));
      if (outline) {
        c.lineWidth = 1.6/scale;
        c.strokeStyle = fill;
        c.setLineDash([part.length*k, part.length+5]); c.stroke(p);
      } else {
        c.fillStyle = fill;
        c.fill(p);
      }
      c.restore();
    });
    c.restore();
  }
  // An open paper strip sampled in three dimensions. Each cross-section twists about
  // the tangent of its helical spine. Paint far segments first, with front/back inks.
  function sculpture(c, p, t, turn) {
    const angle = -.38 + .19*Math.sin(t*.92) + .26*(1-ease(t/1.4));
    const project = ([x,y,z]) => {
      const xx = x*Math.cos(angle) + z*Math.sin(angle);
      const zz = z*Math.cos(angle) - x*Math.sin(angle);
      const q = 1150/(1150-zz);
      return [xx*q, y*q, zz];
    };
    const edge = (v, side) => {
      const a = -1.16 + v*TAU*turn + .13*Math.sin(t);
      const twist = -.75 + v*3.85 + .14*Math.cos(t*.8);
      const w = 74 + 26*Math.sin(v*Math.PI);
      return project([
        256*Math.cos(a) + side*w*Math.cos(a)*Math.cos(twist),
        -273+v*520 + 52*Math.sin(a+.4) + side*w*Math.sin(twist),
        185*Math.sin(a) + side*w*Math.sin(a)*Math.cos(twist)
      ]);
    };
    const sections = 86, quads = [];
    for (let n = 0; n < sections; n++) {
      const a = n/sections, b = (n+1)/sections;
      const q = [edge(a,-1),edge(a,1),edge(b,1),edge(b,-1)];
      const u=q[1].map((val,i)=>val-q[0][i]), v=q[3].map((val,i)=>val-q[0][i]);
      const normal = [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
      const norm = Math.hypot(...normal);
      const incidence = (-.37*normal[0]-.57*normal[1]+.71*normal[2])/norm;
      const front = normal[2] > 0;
      const hue = front ? color(p.accent,p.pale,.22 + .77*Math.max(0,incidence)) :
        color(p.shadow,p.accent,.13 + .83*Math.max(0,-incidence));
      quads.push({q,hue,z:q.reduce((s,a)=>s+a[2],0),a,b});
    }
    c.save(); c.translate(1330,520); c.rotate(.16 + .035*Math.sin(t));
    c.scale(1.2,1.2);
    for (const {q,hue,a,b} of quads.sort((a,b)=>a.z-b.z)) {
      polygon(c,q); c.fillStyle=hue; c.fill(); c.strokeStyle=hue; c.lineWidth=1.45; c.stroke();
      // Thin parallel scores follow the paper through its occlusions.
      for (const side of [-1,-.88,-.80,.92,1]) {
        const a1=edge(a,side), b1=edge(b,side);
        c.strokeStyle=side>0 ? 'rgba(255,241,214,.48)' : 'rgba(85,27,40,.25)';
        c.lineWidth=side===1 ? 1.65 : .85; segment(c,a1[0],a1[1],b1[0],b1[1]);
      }
    }
    c.restore();
  }
  function opening(c, b, s, t) {
    const p=b.palette;
    c.fillStyle=p.ink;
    typeLine(c,s.lines[0],112,445,137,'Space',t/.72,520);
    typeLine(c,s.lines[1],102,693,305,'Instrument',(t-.12)/.86);
    sculpture(c,p,t,s.turn || 1);
  }
  function impression(c,b,s,t,parts) {
    const p=b.palette;
    // Offset impressions of the actual path form a tightly spaced fan.
    c.save(); c.translate(1350,505); c.rotate(-.36 + .13*ease(t/1.8));
    const spread = 1-settle(t/1.15);
    for (let i=42;i>=0;i--) {
      const u=i/42;
      c.save(); c.translate(272*u, -20*u + 105*Math.sin(u*Math.PI));
      c.rotate(.96*u+spread*.38*u);
      c.scale(1-.32*u,1);
      mark(c,parts,0,0,2.05,1,p.ink);
      c.translate(0, -1.4);
      mark(c,parts,0,0,2.05,1,i===0?p.paper:color(p.pale,p.accent,.9*u));
      c.restore();
    }
    c.restore(); c.fillStyle=p.ink;
    typeLine(c,s.lines[0],110,454,150,'Space',t/.66,570);
    typeLine(c,s.lines[1],99,716,323,'Instrument',(t-.1)/.8);
  }
  function assembly(c,b,s,t,parts) {
    const p=b.palette, x=538, y=520;
    c.save();
    c.strokeStyle=color(p.ink,p.pale,.24);
    c.lineWidth=1.4;
    const d=ease(t/.8);
    segment(c,110,y+215,110+830*d,y+215);
    segment(c,x-317,254,x-317,254+516*d);
    for(const [a,v] of [[x-317,y+215],[x+316,y+215],[x-317,y-214],[x+316,y-214]]) {
      c.strokeStyle=p.pale;
      segment(c,a-7,v,a+7,v); segment(c,a,v-7,a,v+7);
    }
    mark(c,parts,x,y,2.45,clamp(t/.92),p.pale,true);
    if(t>.25) {
      c.globalAlpha=ease((t-.25)/.7);
      mark(c,parts,x,y,2.45,clamp((t-.25)/1.45),p.accent);
    }
    c.restore(); c.fillStyle=p.paper;
    typeLine(c,s.lines[0],971,468,130,'Space',(t-.12)/.67,500);
    typeLine(c,s.lines[1],959,655,196,'Instrument',(t-.24)/.82);
  }
  function relief(c,b,s,t,parts) {
    const p=b.palette;
    // Project successive survey transects. Fill from the horizon forward, so
    // valleys occlude the strata behind them and the crest reads in silhouette.
    c.save(); c.translate(1343,585); c.rotate(-.09);
    for(let j=0;j<=68;j++) {
      const depth=j/68*2-1;
      c.beginPath();
      for(let i=0;i<=125;i++) {
        const u=i/125*2-1;
        const peak = (x,y,h,spread) => h*Math.exp(-((u-x)**2+((depth-y)*.84)**2)/spread);
        const ridge = peak(-.20,.05,385,.17)+peak(.33,-.22,215,.09)+peak(-.63,-.33,126,.1);
        const grain = (8*Math.sin(12*u+depth*4)+4*Math.sin(depth*12-u*16)) * Math.min(1,ridge/70);
        const x = u*433+depth*112;
        const y = depth*178-ridge-grain+12*Math.sin(t*1.6+u*2)*Math.exp(-2*depth*depth);
        i ? c.lineTo(x,y) : c.moveTo(x,y);
      }
      c.strokeStyle=color(p.ink,p.shadow,.22+.5*j/68); c.lineWidth=1.6;
      c.stroke();
      c.lineTo(600,300); c.lineTo(-600,300); c.closePath(); c.fillStyle=p.paper; c.fill();
    }
    c.restore();
    c.fillStyle=p.ink;
    typeLine(c,s.lines[0],110,450,144,'Space',t/.6,520);
    typeLine(c,s.lines[1],104,664,220,'Instrument',(t-.08)/.67);
    mark(c,parts,1290,813,.70,clamp(t/1.05),p.ink);
  }
  function lockup(c,b,t,parts) {
    const p=b.palette, size=217, font=b.wordmarkWeight+' '+size+'px '+b.wordmarkFont;
    c.font=font;
    const nameWidth=c.measureText(b.name).width;
    const gap=46;
    const bounds=parts[0].bounds;
    const iconWidth=235, iconScale=Math.min(iconWidth/bounds.width,178/bounds.height);
    const groupWidth=iconWidth+gap+nameWidth;
    const fit=Math.min(1,(W-240)/groupWidth);
    c.save(); c.translate(W/2+b.opticalCenter[0],H/2-23+b.opticalCenter[1]); c.scale(fit,fit);
    const start=-groupWidth/2, y=0;
    mark(c,parts,start+iconWidth/2-bounds.cx*iconScale,y-bounds.cy*iconScale,iconScale,clamp(t/1.05),p.ink);
    c.save();
    c.beginPath(); c.rect(start+iconWidth+gap-19,y-156,nameWidth+55,228); c.clip();
    c.fillStyle=p.ink; c.font=font;
    let dx=start+iconWidth+gap;
    for(const [i,ch] of Array.from(b.name).entries()) {
      const k=settle((t-.12-i*.043)/.82);
      c.fillText(ch,dx,y+72+(1-k)*222);
      dx+=c.measureText(b.name.slice(0,i+1)).width-c.measureText(b.name.slice(0,i)).width;
    }
    c.restore();
    c.save(); c.globalAlpha=ease((t-.58)/.55); c.fillStyle=p.ink;
    c.font='400 35px Space'; c.textAlign='center'; c.fillText(b.tagline,0,y+201,W-240); c.restore();
    c.restore();
  }
  function paintScene(c,b,parts,s,index,t) {
    const p=b.palette, dark=s.kind==='assembly';
    const bg=dark?p.ink:s.kind==='impression'?p.accent:p.paper;
    c.fillStyle=bg; c.fillRect(0,0,W,H);
    const ink=dark?p.paper:p.ink;
    c.fillStyle=ink; c.strokeStyle=ink;
    if(s.kind==='sculpture') opening(c,b,s,t);
    if(s.kind==='impression') impression(c,b,s,t,parts);
    if(s.kind==='assembly') assembly(c,b,s,t,parts);
    if(s.kind==='relief') relief(c,b,s,t,parts);
    if(s.kind==='lockup') lockup(c,b,t,parts);
    c.fillStyle=ink; c.strokeStyle=ink;
    if(s.kind==='lockup') {
      label(c,b.context,108,967,20);
      label(c,b.edition,W-108,967,20,'right');
      return;
    }
    // Editorial furniture stays on the outside of the performance area.
    label(c,b.name,108,110,28); c.globalAlpha=.55;
    segment(c,231,94,268,94); c.globalAlpha=1;
    label(c,b.context,289,106,19);
    label(c,s.chapter,W-108,107,20,'right');
    c.strokeStyle=dark?color(p.ink,p.paper,.40):color(bg,ink,.42);
    c.lineWidth=1.2; segment(c,108,913,W-108,913);
    label(c,s.caption,108,973,21);
    label(c,String(index+1).padStart(2,'0')+'  /  '+String(b.scenes.length).padStart(2,'0'),W-108,973,20,'right');
  }
  window.createBrandRenderer = (canvas,b,logo) => {
    const ctx=canvas.getContext('2d',{alpha:false});
    const layer=document.createElement('canvas'); layer.width=canvas.width; layer.height=canvas.height;
    const c=layer.getContext('2d',{alpha:false});
    const atlas=document.createElementNS('http://www.w3.org/2000/svg','svg');
    atlas.style.cssText='position:absolute;visibility:hidden'; document.body.appendChild(atlas);
    const parts=b.parts.map(part=>{
      const svg=document.createElementNS('http://www.w3.org/2000/svg','path');
      svg.setAttribute('d',part.path); atlas.appendChild(svg);
      return {...part,solid:new Path2D(part.path),numbers:part.from?.match(number).map(Number),length:svg.getTotalLength()};
    });
    const box=atlas.getBBox(); atlas.remove();
    if(!box.width || !box.height) throw Error('Mark needs a nonempty bounding box');
    parts[0].bounds={width:box.width,height:box.height,cx:box.x+box.width/2,cy:box.y+box.height/2};
    const prism=b.motion && window.createBrandPrism(b,parts,{W,H,clamp,mix,ease,color,polygon,label,mark,segment,typeLine});
    const draw=(index,t)=>{
      const scene=b.scenes[index];
      if(prism) prism(c,scene,t,(b.scenes[index+1]?.at??b.seconds)-scene.at);
      else paintScene(c,b,parts,scene,index,t);
    };
    function paint(t) {
      c.setTransform(layer.width/W,0,0,layer.height/H,0,0);
      const index=b.scenes.findLastIndex(s=>s.at<=t), s=b.scenes[index], local=t-s.at;
      const wipe=prism ? .37 : .32;
      if(index && local<wipe) {
        const prev=b.scenes[index-1];
        draw(index-1,t-prev.at);
        const x=mix(-240,W+260,ease(local/wipe));
        c.save(); polygon(c,[[0,0],[x+215,0],[x-180,H],[0,H]]); c.clip();
        draw(index,local); c.restore();
        if(prism) {
          c.globalAlpha=.35*Math.sin(Math.PI*local/wipe);
          c.strokeStyle=b.palette.pale; c.lineWidth=38;
          segment(c,x+215,0,x-180,H); c.globalAlpha=1;
        }
        c.strokeStyle=b.palette.pale; c.lineWidth=prism ? 3 : 9;
        segment(c,x+215,0,x-180,H);
      } else draw(index,local);
    }
    const nativeFillText = c.fillText;
    let labels;
    c.fillText = function (text, x, y, maxWidth) {
      if (labels && text.trim() && c.globalAlpha > .05) {
        const glyph = c.measureText(text), matrix = c.getTransform();
        const fit = maxWidth > 0 ? Math.min(1, maxWidth / glyph.width) : 1;
        const corners = [x-glyph.actualBoundingBoxLeft*fit,x+glyph.actualBoundingBoxRight*fit].flatMap(left =>
          [y-glyph.actualBoundingBoxAscent,y+glyph.actualBoundingBoxDescent].map(top => matrix.transformPoint({x:left,y:top})));
        const xs = corners.map(p => p.x * W / layer.width), ys = corners.map(p => p.y * H / layer.height);
        const size = Number(c.font.match(/([\d.]+)px/)?.[1]) * Math.hypot(matrix.c,matrix.d) * H / layer.height;
        labels.push({id:`brand-text-${labels.length+1}`,rect:{left:Math.min(...xs),right:Math.max(...xs),top:Math.min(...ys),bottom:Math.max(...ys)},
          text,size,role:size >= 75 ? 'headline' : 'annotation'});
      }
      nativeFillText.apply(c, arguments);
    };
    return (frame,fps,inspect) => {
      const t=frame/fps, scene=b.scenes.findLast(s=>s.at<=t), local=t-scene.at;
      labels = undefined;
      if(logo && scene===b.scenes.at(-1)) {
        // Preserve the approved artwork as one static image, outside the wipe and shutter passes.
        const size=320/Math.max(logo.naturalWidth,logo.naturalHeight);
        const w=logo.naturalWidth*size, h=logo.naturalHeight*size;
        ctx.setTransform(canvas.width/W,0,0,canvas.height/H,0,0);
        ctx.fillStyle='#fff'; ctx.fillRect(0,0,W,H);
        ctx.drawImage(logo,(W-w)/2,(H-h)/2,w,h);
        ctx.resetTransform();
        return;
      }
      // Integrate a 180° shutter at reveals and paper wipes, precisely at seek time.
      const movingPrism=prism && scene.kind==='prism';
      const samples=local < .98 || movingPrism ? 3 : 1;
      for(let i=0;i<samples;i++) {
        // The paper wipes and clipped baselines are intentional during the reveal.
        if (inspect && local >= 1.12 && i === samples-1) labels = [];
        paint(Math.max(0,t-(samples-i-1)/(samples*fps*2)));
        ctx.globalAlpha=1/(i+1); ctx.drawImage(layer,0,0);
      }
      ctx.globalAlpha=1;
      return labels;
    };
  };
})();
