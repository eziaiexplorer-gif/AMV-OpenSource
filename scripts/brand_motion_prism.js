/* Canvas projection of the artwork's actual vector contours. No textures or models. */
window.createBrandPrism = (b, parts, {W,H,clamp,mix,ease,color,polygon,label,mark,segment,typeLine}) => {
  const p=b.palette;
  const stageOrigin = side => side==='left' ? 546 : 1353;
  const signed = (a,b,c) => [
    (b[1]-a[1])*(c[2]-a[2])-(b[2]-a[2])*(c[1]-a[1]),
    (b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2]),
    (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]),
  ];
  const fill = (c,points,ink) => { polygon(c,points); c.fillStyle=ink; c.fill(); };

  function light(c,s,x,t) {
    const dark=s.stage==='ink';
    const ambient=c.createLinearGradient(0,H, W,0);
    ambient.addColorStop(0,dark ? color(p.ink,p.shadow,.37) : color(p.paper,p.pale,.28));
    ambient.addColorStop(.54,dark ? p.ink : p.paper);
    ambient.addColorStop(1,dark ? color(p.ink,p.shadow,.42) : color(p.paper,p.pale,.22));
    c.fillStyle=ambient; c.fillRect(0,0,W,H);
    if(s.kind==='lockup') return;

    const spot=c.createRadialGradient(x,470,15,x,470,645);
    const lit=dark ? color(p.ink,p.shadow,.85) : color(p.paper,p.pale,.32);
    spot.addColorStop(0,lit);
    spot.addColorStop(1,lit.replace(/^rgb\((.*)\)$/,'rgba($1,0)'));
    c.fillStyle=spot; c.fillRect(0,0,W,H);
    if(s.kind==='register') return;

    // The hard edge and soft falloff belong to a light sheet above the object.
    const side=s.side==='left' ? -1 : 1, shift=105*ease(t/2);
    c.save(); c.translate(x+shift*side,465); c.transform(side,0,0,1,0,0); c.rotate(-.63);
    const wash=c.createLinearGradient(0,-230,0,230);
    wash.addColorStop(0,'rgba(255,255,255,0)');
    wash.addColorStop(.39,dark ? 'rgba(255,255,255,.07)' : 'rgba(255,255,255,.28)');
    wash.addColorStop(.65,dark ? 'rgba(255,255,255,.02)' : 'rgba(255,255,255,.13)');
    wash.addColorStop(1,'rgba(255,255,255,0)');
    c.fillStyle=wash; c.fillRect(-660,-230,1710,460); c.restore();
  }

  function sculpt(c,s,x,t,duration,approach) {
    const [yaw,pitch,spread]=s.from.map((n,i)=>mix(n,s.to[i],ease(t/duration)));
    const cy=Math.cos(yaw), sy=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
    const faces=[];
    const ground=c.createRadialGradient(0,0,8,0,0,1.24*348);
    ground.addColorStop(0,'rgba(15,9,23,.20)'); ground.addColorStop(1,'rgba(15,9,23,0)');
    c.save(); c.translate(x+48,803); c.scale(1,.19); c.fillStyle=ground;
    c.fillRect(-440,-440,880,880); c.restore();
    const scale=mix(2.2,5.4,approach);
    c.save(); c.translate(x,mix(512,473,approach)); c.scale(scale,scale);

    function face(points,normal,front) {
      if(normal[2]<=0) return;
      const magnitude=Math.hypot(...normal);
      const cosine=clamp((-.52*normal[0]-.60*normal[1]+.61*normal[2])/magnitude);
      const project=([x,y,z])=>{const m=1220/(1220-z);return [x*m,y*m];};
      faces.push({outline:points.map(project),z:points.reduce((sum,p)=>sum+p[2],0)/points.length,cosine,front});
    }
    parts.forEach(({vertices,travel},i)=>{
      const [tx,ty,twist]=travel, theta=twist*spread*Math.PI/180;
      const ct=Math.cos(theta), st=Math.sin(theta);
      const stagger=spread*(i-(parts.length-1)/2)*170/Math.max(1,parts.length-1);
      const projectWorld=([x,y],z)=>{
        const a=x*ct-y*st+.75*tx*spread;
        const h=x*st+y*ct+.75*ty*spread;
        const depth=z+stagger;
        const u=a*cy+depth*sy, w=depth*cy-a*sy;
        return [u,h*cp-w*sp,h*sp+w*cp];
      };
      const top=vertices.map(v=>projectWorld(v,b.motion.depth/2));
      const base=vertices.map(v=>projectWorld(v,-b.motion.depth/2));
      face(top,[sy,-cy*sp,cy*cp],true);
      for(let j=0;j<top.length;j++) {
        const k=(j+1)%top.length;
        face([top[j],base[j],base[k],top[k]],signed(top[j],base[j],base[k]),false);
      }
    });
    for(const {outline,cosine,front} of faces.sort((a,b)=>a.z-b.z)) {
      const ink=front ? color(p.accent,p.pale,.20+.43*cosine) : color(p.shadow,p.accent,.21+.71*cosine);
      const finish=c.createLinearGradient(-120,-150,128,152);
      finish.addColorStop(0, color(ink,p.pale,front?.40:.16));
      finish.addColorStop(.44,ink);
      finish.addColorStop(1,color(ink,p.shadow,front?.34:.48));
      fill(c,outline,finish);
      c.strokeStyle=color(ink,p.pale,.37*cosine); c.lineWidth=front?.72:.56; c.stroke();
      if(front) {
        c.save(); c.clip(); c.strokeStyle=color(ink,p.pale,.24); c.lineWidth=.32;
        for(let n=-302;n<286;n+=9) segment(c,n-135,-290,n+136,290);
        c.restore();
      }
    }
    c.restore();
  }

  function register(c,s,x,t,duration) {
    const dark=s.stage==='ink', y=501;
    c.save();
    c.strokeStyle=color(dark?p.ink:p.paper,dark?p.pale:p.ink,.24); c.lineWidth=1;
    const reveal=ease(t/.61);
    for(const shift of [-244,0,244]) {
      segment(c,x-370,y+shift,x-370+740*reveal,y+shift);
      segment(c,x+shift,y-255,x+shift,y-255+510*reveal);
    }
    c.strokeStyle=color(dark?p.ink:p.paper,dark?p.pale:p.ink,.57); c.lineWidth=1.1;
    for(const dx of [-244,244]) for(const dy of [-244,244]) {
      segment(c,x+dx-10,y+dy,x+dx+10,y+dy); segment(c,x+dx,y+dy-10,x+dx,y+dy+10);
    }
    const shape=clamp(t/1.27), opacity=ease((t-.35)/.66);
    c.globalAlpha=1-opacity*.65;
    mark(c,parts,x,y,2.17,shape,dark?p.pale:p.ink,true);
    c.globalAlpha=opacity;
    const ink=dark?p.accent:p.shadow;
    const sweep=x+mix(-535,535,ease((t-.55)/Math.max(.65,duration-.88)));
    const sheen=c.createLinearGradient(sweep-106,y-42,sweep+106,y+42);
    sheen.addColorStop(0,ink);
    sheen.addColorStop(.47,color(ink,p.pale,.52));
    sheen.addColorStop(1,ink);
    mark(c,parts,x,y,2.17,shape,sheen);
    c.restore();
  }

  function type(c,s,t) {
    if(t<=0) return;
    const x=s.side==='left' ? 1035 : 114;
    const contrast=b.motion.type==='contrast';
    const fit=(line,face,weight,max)=>{
      c.font=weight+' '+max+'px '+face;
      return Math.min(max, max*745/c.measureText(line).width);
    };
    const face=contrast ? 'Instrument' : 'Space', weight=contrast ? 400 : 580;
    const dark=s.stage==='ink';
    c.fillStyle=dark?p.paper:p.ink;
    c.save(); c.globalAlpha=ease((t-.06)/.41);
    label(c,s.chapter,x,224,23); c.restore();
    typeLine(c,s.lines[0],x,474,fit(s.lines[0],face,weight,contrast?218:158),face,(t-.07)/.74,weight);
    c.fillStyle=dark ? p.pale : p.shadow;
    typeLine(c,s.lines[1],x+4,623,fit(s.lines[1],'Space',510,126),'Space',(t-.18)/.81,510);
    if(s.caption) {
      c.save(); c.globalAlpha=ease((t-.43)/.52);
      c.fillStyle=dark?p.paper:p.ink; c.font='400 34px Space';
      c.fillText(s.caption,x,820,715); c.restore();
    }
  }

  function signature(c,s,t) {
    const dark=s.stage==='ink', ink=dark?p.paper:p.ink;
    const {width,height,cx,cy}=parts[0].bounds;
    const iconScale=Math.min(252/width,189/height);
    const iconWidth=width*iconScale, gap=48;
    c.font=b.wordmarkWeight+' 238px '+b.wordmarkFont;
    const metrics=c.measureText(b.name), nameWidth=metrics.width;
    const total=iconWidth+gap+nameWidth, x=-total/2, baseline=(metrics.actualBoundingBoxAscent-metrics.actualBoundingBoxDescent)/2;
    const iconProgress=ease(t/.69);
    c.save(); c.translate(W/2+b.opticalCenter[0],H/2-32+b.opticalCenter[1]);
    const fit=Math.min(1, (W-245)/total);
    c.scale(fit,fit);
    c.save(); c.translate(-40*(1-iconProgress),0); c.globalAlpha=iconProgress;
    mark(c,parts,x+iconWidth/2-cx*iconScale,-cy*iconScale,iconScale,1,dark?p.pale:p.ink);
    c.restore();
    c.fillStyle=ink;
    typeLine(c,b.name,x+iconWidth+gap,baseline,238,b.wordmarkFont,(t-.11)/.86,b.wordmarkWeight);
    c.save(); c.globalAlpha=ease((t-.59)/.42);
    c.fillStyle=ink; c.textAlign='center'; c.font='400 36px Space';
    c.fillText(b.tagline,0,179,W-265); c.restore();
    c.restore();
  }

  return (c,s,t,duration) => {
    const approach=s.macro ? 1-ease((t-.42)/1.15) : 0;
    const x=mix(stageOrigin(s.side),W*.51,approach);
    light(c,s,x,t);
    if(s.kind==='lockup') {signature(c,s,t);return;}
    if(s.kind==='prism') sculpt(c,s,x,t,duration,approach);
    else register(c,s,x,t,duration);
    type(c,s,t-(s.macro ? .89 : 0));
  };
};
