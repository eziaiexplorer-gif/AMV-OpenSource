/* Deterministic scene renderers. Topic illustrations are deliberately schematic. */
(function (global) {
  'use strict';
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  let ctx, state, diagnostics;
  function box(x, y, w, h, fill, radius = 16, stroke) {
    ctx.beginPath(); ctx.roundRect(x, y, w, h, radius);
    ctx.fillStyle = fill; ctx.fill();
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 2; ctx.stroke(); }
    diagnostics.primitives++;
  }
  function line(points, color, width = 3, close = false, fill = null) {
    ctx.beginPath(); ctx.moveTo(...points[0]); points.slice(1).forEach(p => ctx.lineTo(...p));
    if (close) ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineJoin = 'round'; ctx.stroke();
    diagnostics.primitives++;
  }
  function circle(x, y, radius, fill, stroke, width = 2) {
    ctx.beginPath(); ctx.arc(x, y, radius, 0, Math.PI * 2);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width; ctx.stroke(); }
    diagnostics.primitives++;
  }
  function ellipse(x, y, rx, ry, fill) {
    ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2); ctx.fillStyle = fill; ctx.fill();
    diagnostics.primitives++;
  }
  function label(value, x, y, width = 300, size = 27, color = '#e2e8f0', align = 'left', serif = false, fit = false) {
    const words = String(value || '').split(/\s+/).filter(Boolean);
    const fonts = state.fonts;
    const role = serif ? ['--studio-title-weight', '--font-hook-display'] : ['--studio-body-weight', '--font-ui-body'];
    const weight = fonts ? fonts.getPropertyValue(role[0]).trim() : '600';
    const family = fonts ? fonts.getPropertyValue(role[1]).trim() : (serif ? 'Georgia, serif' : '"Plus Jakarta Sans", "Segoe UI", sans-serif');
    ctx.font = `${weight} ${size}px ${family}`;
    if (fit) {
      const measured = ctx.measureText(words.join(' ')).width;
      if (measured > width) {
        size = Math.max(1, Math.floor(size * (width - 1) / measured));
        ctx.font = `${weight} ${size}px ${family}`;
      }
    }
    ctx.textAlign = align; ctx.textBaseline = 'top'; ctx.fillStyle = color;
    let rows = [], row = '';
    for (const word of words) {
      const next = row ? `${row} ${word}` : word;
      if (row && ctx.measureText(next).width > width) { rows.push(row); row = word; } else row = next;
    }
    if (row) rows.push(row);
    if (rows.length > 2) { rows = rows.slice(0, 2); rows[1] = rows[1].replace(/\s+\S+$/, '') + '…'; }
    rows = rows.map(row => {
      while (ctx.measureText(row).width > width && row.length > 1) row = row.slice(0, -2) + '…';
      return row;
    });
    rows.forEach((row, index) => {
      const yy = y + index * size * 1.3;
      ctx.fillText(row, x, yy);
      const measured = ctx.measureText(row).width;
      const xx = align === 'center' ? x - measured / 2 : align === 'right' ? x - measured : x;
      const m = ctx.getTransform();
      const corners = [[xx, yy], [xx + measured, yy], [xx, yy + size * 1.3], [xx + measured, yy + size * 1.3]]
        .map(([a, b]) => ({ x: m.a * a + m.c * b + m.e, y: m.b * a + m.d * b + m.f }));
      diagnostics.labels.push({ text: row, left: Math.min(...corners.map(p => p.x)), right: Math.max(...corners.map(p => p.x)),
        top: Math.min(...corners.map(p => p.y)), bottom: Math.max(...corners.map(p => p.y)), fontSize: size * Math.hypot(m.a, m.b) });
    });
    return rows.join(' ');
  }
  function curve(x1, y1, x2, y2, color, width = 4) {
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.bezierCurveTo((x1+x2)/2, y1, (x1+x2)/2, y2, x2, y2);
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.stroke(); diagnostics.primitives++;
  }
  function cue(name) {
    const found = (state.plan.cues || []).find(c => c.action === name);
    return found ? clamp((state.frame - found.frame) / found.durationFrames) : 0;
  }
  function object(kind, x, y, scale = 1, color = state.a, cut = 0) {
    ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale);
    const light = '#e2f2ee', dark = '#123d42';
    switch (kind) {
      case 'cup':
        ellipse(0, 80, 115, 22, '#102d31'); circle(84, 12, 37, null, color, 14);
        box(-78, -60, 150, 140, light, 20); ellipse(-3, -57, 72, 22, color); ellipse(-3, -54, 57, 14, '#39241c');
        for (let i = 0; i < 3; i++) { const xx = -40 + i*40; curve(xx, -100, xx + Math.sin(state.t*2+i)*20, -180, color, 5); }
        break;
      case 'grinder':
        box(-65, -35, 130, 140, dark, 18, color); line([[-80,-55],[-55,-145],[55,-145],[80,-55]], color, 3, true, '#abc9c4');
        ellipse(0,-142,55,17,'#456967'); box(-34,25,68,14,color,5); box(-40,92,80,24,light,6);
        for (let i=0;i<5;i++) ellipse(-30+i*15,-105+Math.sin(i)*13,9,5,'#493422');
        break;
      case 'shoe':
        ctx.beginPath(); ctx.moveTo(-145,40-cut*25); ctx.bezierCurveTo(-85,-10,10,-110,55,-75);
        ctx.bezierCurveTo(55,-25,130,-4,155,20); ctx.lineTo(155,55-cut*25); ctx.lineTo(-145,65-cut*25); ctx.closePath();
        ctx.fillStyle=color;ctx.fill();diagnostics.primitives++;
        for (let i=0;i<4;i++) line([[-40+i*22,-30+i*8],[-15+i*22,-18+i*8]],light,5);
        for(let i=0;i<3;i++) box(-145,65+i*(12+cut*12),300,12,i%2?dark:light,5);
        break;
      case 'layers':
        for(let i=2;i>=0;i--) line([[-120,20+i*(25+cut*25)],[0,-25+i*(25+cut*25)],[125,15+i*(25+cut*25)],[0,65+i*(25+cut*25)]],color,3,true,i===1?'#e6dac6':dark);
        break;
      case 'solar':
        line([[-120,-65],[95,-110],[125,45],[-90,90]],light,4,true,'#164b75');
        for(let i=1;i<4;i++) line([[-120+i*54,-65-i*11],[-90+i*54,90-i*11]],color,2);
        for(let i=1;i<4;i++) line([[-120+i*7,-65+i*39],[95+i*7,-110+i*39]],color,2);
        line([[0,70],[0,145],[-70,170]],light,10); line([[0,145],[75,165]],light,10);
        circle(-160,-150,35,'#facc15');
        break;
      case 'battery':
        box(-85,-110,170,220,dark,20,light); box(-32,-130,64,22,light,6);
        box(-63,-82,126,170,color,8); line([[12,-50],[-20,8],[10,8],[-10,58]],dark,9);
        break;
      case 'server':
        for(let i=0;i<3;i++){box(-105,-120+i*(76+cut*15),210,65,dark,12,color);circle(-72,-87+i*(76+cut*15),7,color);line([[-42,-90+i*(76+cut*15)],[72,-90+i*(76+cut*15)]],light,4);}
        break;
      case 'network':
        for(let i=0;i<5;i++){const a=i*Math.PI*2/5;const xx=Math.cos(a)*120,yy=Math.sin(a)*100;line([[0,0],[xx,yy]],color,4);box(xx-24,yy-22,48,44,dark,10,color);}
        circle(0,0,35,light);break;
      case 'satellite':
        ctx.rotate(-.25);box(-48,-55,96,110,'#c9ac6b',10,light);
        for(const side of [-1,1]){box(side<0?-195:65,-70,130,140,'#15395b',4,color);for(let i=1;i<4;i++)line([[side<0?-195:65,-70+i*35],[side<0?-65:195,-70+i*35]],color,2);}
        line([[0,-55],[0,-115],[60,-150]],light,5);circle(65,-151,15,color);break;
      case 'rocket':
        box(-45,-95,90,190,light,30);line([[-45,-80],[0,-155],[45,-80]],color,2,true,color);
        line([[-45,45],[-90,110],[-45,85]],color,2,true,color);line([[45,45],[90,110],[45,85]],color,2,true,color);
        circle(0,-35,22,dark,color,5);line([[-22,95],[0,160+Math.sin(state.t*15)*16],[22,95]],'#fbbf24',2,true,'#fbbf24');break;
      case 'coins':
        for(let j=0;j<3;j++)for(let i=0;i<3+j;i++){const xx=-95+j*95,yy=85-i*20;box(xx-38,yy-10,76,16,'#9e7734',4);ellipse(xx,yy-10,38,13,j===1?light:color);}break;
      case 'house':
        line([[-100,-5],[0,-55],[105,-5],[0,50]],color,2,true,'#e3d6bb');
        line([[-100,-5],[0,50],[0,145],[-100,90]],'#7d987f',2,true,'#bfd4b6');
        line([[0,50],[105,-5],[105,90],[0,145]],'#698f8e',2,true,'#7eaaa4');
        line([[-125,-10],[-20,-130],[125,-20],[0,50]],'#cf745b',2,true,'#d98b64');
        box(22,55,42,65,dark,3);box(-70,35,35,32,color,3);break;
      case 'store':
        box(-140,-80,280,190,'#e8e0ce',10);box(-120,-10,240,100,dark,4);
        for(let i=0;i<7;i++)box(-140+i*40,-80,40,45,i%2?color:light,3);
        for(let i=0;i<3;i++)box(-90+i*70,12,45,55,color,8);break;
      case 'vessel':
        box(-80,-115,160,230,dark,35,color);ellipse(0,-112,72,23,light);ellipse(0,110,72,20,color);
        line([[80,-55],[125,-55],[125,80],[80,80]],light,10);circle(-15,-10,26,color);break;
      case 'pipe':
        line([[-140,-45],[-45,-45],[-45,75],[80,75],[80,-60],[140,-60]],dark,30);
        line([[-140,-45],[-45,-45],[-45,75],[80,75],[80,-60],[140,-60]],color,16);
        for(let i=0;i<4;i++)circle(-125+(state.t*50+i*65)%250, i%2?-45:75,5,light);break;
      default:
        for(let i=2;i>=0;i--)box(-100+i*18,-110-i*12,200,230,i===0?dark:'#19343d',16,color);
        for(let i=0;i<4;i++)box(-70,-70+i*40,110-(i%2)*25,8,light,4);
    }
    ctx.restore();
  }
  function subject(index, fallback = 0) { return state.plan.objects[index] || state.plan.objects[fallback]; }
  function compare() {
    if (state.plan.objects.length < 2 && state.metrics.length < 2) {
      box(210,75,604,560,'rgba(14,36,41,.82)',28,state.a);
      object(subject(0).kind,512,330,1.15,state.a,cue('cutaway'));
      label(subject(0).label,512,565,540,30,'#e7f4ed','center');
      return;
    }
    for(const [i,x] of [260,764].entries()){
      const a=i?state.b:state.a;
      box(x-205,125,410,490,'rgba(14,36,41,.82)',28,a);
      ellipse(x,475,145,38,'#183b3e');
      const item=subject(i);object(item.kind,x,365,.82,a,cue('cutaway'));
      label(state.metrics[i]?.label || item.label,x,530,350,29,'#e7f4ed','center');
    }
    label('↔',512,330,80,54,state.gold,'center');
    if(cue('focus')){ctx.globalAlpha=.25*cue('focus');box(45,125,420,490,state.a,28);ctx.globalAlpha=1;}
  }
  function isometricRoom() {
    line([[90,330],[515,145],[940,330],[515,570]],state.a,3,true,'#173d3b');
    line([[90,330],[90,95],[515,-10],[515,145]],state.a,3,true,'#174c49');
    line([[515,-10],[940,95],[940,330],[515,145]],state.a,3,true,'#0d2d30');
    for(let i=1;i<5;i++) line([[90+i*85,330-i*37],[515+i*85,570-i*48]],'#2d625a',2);
    const objects=state.plan.objects.slice(0,3);
    objects.forEach((item,i)=>{
      const x=260+i*250,y=300+(i%2)*90;
      object(item.kind,x,y,.58,i===1?state.b:state.a,cue('cutaway'));
      label(item.label,x,y+150,220,27,'#d9f8ed','center');
    });
    line([[120,105],[515,12],[910,105]],state.gold,5);
  }
  function radar() {
    const cx=495,cy=340;
    for(const r of [100,190,285])circle(cx,cy,r,null,'#275247',2);
    line([[150,cy],[840,cy]],'#21473e',2);line([[cx,35],[cx,650]],'#21473e',2);
    ctx.save();ctx.translate(cx,cy);ctx.rotate(state.t*.65);ctx.beginPath();ctx.moveTo(0,0);ctx.arc(0,0,285,-.42,.08);ctx.closePath();ctx.fillStyle='rgba(163,230,53,.12)';ctx.fill();line([[0,0],[285,0]],state.a,4);ctx.restore();
    const item=subject(0);object(item.kind,cx,cy,.78,state.a,cue('cutaway'));
    for(let i=0;i<3;i++){const angle=i*2.1+.5,xx=cx+Math.cos(angle)*250,yy=cy+Math.sin(angle)*250;circle(xx,yy,7,state.gold);}
    label(item.label,495,610,620,30,state.a,'center');
  }
  function workbench() {
    const steps=state.plan.steps.slice(0,3),count=Math.max(1,steps.length);
    const pan=clamp(state.progress*(count-.05),0,count-1);
    box(20,470,984,60,'#65503d',12);line([[65,530],[65,655]],'#9e8465',20);line([[955,530],[955,655]],'#9e8465',20);
    ctx.save();ctx.beginPath();ctx.rect(20,20,984,650);ctx.clip();ctx.translate(-pan*550,0);
    for(let i=0;i<count;i++){
      const x=470+i*550,item=subject(i);
      box(x-210,70,420,390,'#102b32',20,i===Math.round(pan)?state.a:'#305158');
      object(item.kind,x,290,.78,i%2?state.b:state.a,cue('cutaway'));
      const screenX=x-pan*550;
      if(screenX>220&&screenX<804)label(steps[i]||item.label,x,555,400,28,'#e3e6db','center');
    }
    ctx.restore();
  }
  function speakerIllustration() {
    box(130,30,470,620,'#e7e1d5',26);circle(365,220,90,'#ba896a');
    ctx.beginPath();ctx.moveTo(195,590);ctx.bezierCurveTo(195,345,535,345,535,590);ctx.fillStyle='#315477';ctx.fill();
    circle(335,210,7,'#18323d');circle(395,210,7,'#18323d');line([[344,255],[384,255]],'#643d35',5);
    box(645,115,300,190,'#173c43',20,state.a);label(state.plan.steps[0],670,150,250,27);
    box(645,355,300,190,'#f5f0e6',20);label(state.plan.steps[1]||subject(0).label,670,390,250,27,'#253c42');
    label('Ilustrasi pembicara',365,665,500,25,'#a5c5bf','center');
  }
  function documentary() {
    box(30,25,964,650,'#e5dac2',24);
    for(let j=0;j<7;j++){
      const points=[];for(let i=0;i<25;i++){const x=95+i*34,y=150+j*48+Math.sin(i*.45+j*.8)*35;points.push([x,y]);}
      line(points,j%2?'#a59b80':'#c4b796',2);
    }
    const route=[[145,470],[335,360],[530,420],[715,255],[890,300]];
    line(route,'#b89955',6);const n=Math.floor(state.progress*4);circle(...route[n],13,'#a33c36');
    box(105,85,340,150,'#f9f1df',10,'#bca778');label(state.plan.steps[0],128,112,295,29,'#443728','left',true);
    const years=state.plan.years;
    for(let i=0;i<years.length;i++)label(years[i],140+i*135,575,125,30,'#69492b','left',true);
    if(!years.length)label(subject(0).label,110,580,750,30,'#69492b','left',true);
    label('Peta ilustrasi',890,635,240,23,'#76684e','right',true);
  }
  function bento() {
    const entries=state.plan.steps.slice(0,4),active=Math.floor(state.progress*Math.max(1,entries.length))%Math.max(1,entries.length);
    const cards=[[35,40,580,310],[640,40,350,310],[35,375,350,280],[410,375,580,280]];
    cards.forEach(([x,y,w,h],i)=>{
      ctx.save();ctx.globalAlpha=i===active?1:.65;
      box(x,y,w,h,i===active?'#213654':'#122239',25,i===active?state.a:'#2b3d52');
      if(i===0){object(subject(0).kind,x+w*.72,y+h*.53,.52,state.a,cue('cutaway'));label(entries[i]||subject(0).label,x+25,y+30,w*.52,28);}
      else{circle(x+46,y+45,13,[state.a,state.b,state.gold][i%3]);label(entries[i]||state.plan.subject,x+25,y+85,w-50,29);}
      ctx.restore();
    });
  }
  function beatProgress(beat, next, duration = 26) {
    const end = Math.min(state.scene.endFrame - 1, next ? next.frame : beat.frame + duration);
    if (end === beat.frame) return Number(state.frame >= beat.frame);
    const t = clamp((state.frame - beat.frame) / Math.min(duration, end - beat.frame));
    return 1 - (1 - t)**3;
  }

  function spokenRoute(beats) {
    const points = beats.length === 2 ? [[166, 478], [835, 200]] : [[166, 478], [514, 304], [835, 200]];
    const land = [[40,65],[360,65],[390,125],[326,226],[420,264],[391,341],[316,363],[290,485],[346,610],[40,610]];
    box(40, 65, 944, 545, '#132b33', 20);
    line(land, '#5d796b', 1, true, '#456050');
    line([[720,65],[984,65],[984,366],[884,337],[826,228],[746,189]], '#5d796b', 1, true, '#456050');
    label('Route sketch', 965, 561, 200, 23, '#dfebde', 'right');
    for (let i = 1; i < points.length; i++) {
      const [x,y] = points[i-1], [a,b] = points[i];
      const p = beatProgress(beats[i-1], beats[i], 46);
      const midY = (y+b)/2 + 50;
      const path = amount => Array.from({length:21}, (_, step) => {
        const t=amount*step/20, q=1-t;
        return [x+(a-x)*t, q*q*y+2*q*t*midY+t*t*b];
      });
      line(path(1), '#9cafaa', 2);
      if (p > 0) {
        const trace = path(p);
        line(trace, '#ffda87', 7);
        if (p < 1) circle(...trace.at(-1), 7, '#fff0c7');
      }
    }
    beats.forEach((beat,i) => {
      const [x,y] = points[i], active = state.frame >= beat.frame;
      circle(x,y,active ? 14 : 8,active ? '#ffe4a7' : '#9cafaa','#132b33');
      label(beat.label,x,y+26,245,35,active ? '#fff4d7' : '#d4dfdc','center',false,true);
    });
  }

  function spokenSequence(beats) {
    const wide = state.landscape;
    const stride = wide ? 303 : 177;
    const points = beats.map((_,i) => wide ? [512+(i-(beats.length-1)/2)*stride,315] : [512,350+(i-(beats.length-1)/2)*stride]);
    for (let i=1;i<points.length;i++) {
      const [x,y]=points[i-1], [a,b]=points[i];
      const start=wide?[x+127,y]:[x,y+49], end=wide?[a-127,b]:[a,b-49];
      const p = beatProgress(beats[i-1], beats[i], 46);
      line([start,end],'#5c665c',5);
      const nose = start.map((value,k)=>value+(end[k]-value)*p);
      if (p > 0) {
        line([start,nose],'#ffcf75',6);
        if (p < 1) circle(...nose,7,'#fff0ce');
      }
    }
    beats.forEach((beat,i)=>{
      const [x,y] = points[i], p = beatProgress(beat,beats[i+1]), active = p > 0;
      const w=wide?254:598, h=wide?170:98;
      box(x-w/2,y-h/2,w,h,active ? '#423520' : '#1d2725',14,active ? '#e6b866' : '#7f9186');
      label(beat.label,x,y-27+(1-p)*11,w-29,wide?42:49,active ? '#fff4d1' : '#dae9dc','center',false,true);
    });
  }

  function formatMetric(metric) {
    const number = Number(metric.value).toLocaleString(metric.locale ?? 'id-ID', {
      minimumFractionDigits: metric.decimals, maximumFractionDigits: metric.decimals,
    });
    return metric.prefix + number + metric.suffix;
  }

  function spokenMetric(beat) {
    const metric=state.metrics[0], p=beatProgress(beat, null, 35);
    label(beat.label,512,124,820,57,'#c0deef','center',false,true);
    ctx.save();
    ctx.globalAlpha = p;
    const text=label(formatMetric(metric),512,230+(1-p)*42,880,142,'#f1f9ff','center',false,true);
    ctx.restore();
    box(145,443,734,14,'#233a55',7);
    if (p > .003) box(145,443,734*p,14,'#38bdf8',7);
    diagnostics.metrics=[{target:metric.value,text}];
  }

  function barChart(beats) {
    const metrics = state.metrics;
    const low = Math.min(0, ...metrics.map(metric => metric.baseValue));
    const high = Math.max(0, ...metrics.map(metric => metric.baseValue));
    const x = value => 85 + 854 * (value - low) / (high - low || 1);
    const zero = x(0);
    const rowHeight = 485 / metrics.length;
    const reveal = clamp(state.progress * 3);
    if (!beats) box(32, 40, 960, 610, '#101e31', 26, '#31465e');
    diagnostics.metrics = metrics.map((metric, index) => {
      const y = 94 + index * rowHeight;
      const p = beats ? beatProgress(beats[index], beats[index+1], 40) : reveal;
      const valueX = x(metric.baseValue * p);
      const accent = index % 2 ? state.b : state.a;
      label(beats?.[index].label || metric.label, 85, y, 420, beats ? 41 : 32, '#dbe7f4');
      ctx.save();
      if (beats) ctx.globalAlpha = p;
      const text = label(formatMetric(metric), 939, y, 415, beats ? 54 : 38, '#f7f9fe', 'right', false, true);
      ctx.restore();
      box(85, y + 85, 854, 21, '#24374f', 10);
      if (Math.abs(valueX - zero) >= 1) {
        box(Math.min(zero, valueX), y + 85, Math.abs(valueX - zero), 21, accent, 8);
      }
      line([[zero, y + 80], [zero, y + 111]], '#afc1d4', 2);
      return {label: metric.label, target: metric.value, text};
    });
    const axisAlignment = zero < 130 ? 'left' : zero > 890 ? 'right' : 'center';
    label('0', zero, 598, 55, 24, '#c0ccda', axisAlignment);
  }

  function flowchart() {
    const steps=state.plan.steps.slice(0,4),count=Math.max(1,steps.length);
    const positions=count===1?[[512,320]]:count===2?[[250,320],[760,320]]:[[250,180],[770,180],[770,480],[250,480]];
    for(let i=0;i<count-1;i++){
      const a=positions[i],b=positions[i+1];curve(a[0],a[1],b[0],b[1],'#277f72',8);
      const p=((state.t*.45-i*.18)%1+1)%1,q=1-p,middle=(a[0]+b[0])/2;
      const x=q*q*q*a[0]+3*q*q*p*middle+3*q*p*p*middle+p*p*p*b[0];
      const y=q*q*q*a[1]+3*q*q*p*a[1]+3*q*p*p*b[1]+p*p*p*b[1];
      circle(x,y,10,state.gold);
    }
    for(let i=0;i<count;i++){
      const [x,y]=positions[i],active=Math.floor(state.progress*count)===i;
      box(x-195,y-95,390,190,active?'#174e47':'#102d30',22,active?state.a:'#32645e');
      label(steps[i],x,y-42,335,28,'#def9ec','center');
    }
  }
  function lowpoly() {
    const phase=state.progress,night=phase>.72;
    box(20,15,984,650,night?'#13254c':phase>.43?'#b89aab':'#9bd6ec',24);
    circle(835,100,38,night?'#f3edc6':'#fff2b0');
    line([[70,340],[250,200],[440,345],[650,175],[950,345]],'#93b0b1',1,true,'#91a9a8');
    ellipse(515,455,410,170,night?'#244a44':'#99c66e');
    line([[240,475],[470,375],[810,485]],'#c5b89c',35);
    const construction=state.plan.cues.some(c=>c.action==='grow')?cue('grow'):clamp(phase*1.3);
    ctx.save();ctx.beginPath();ctx.rect(250,130+(1-construction)*360,490,500);ctx.clip();
    object(subject(0).kind,500,320,1.3,night?'#fcd34d':state.a,cue('cutaway'));ctx.restore();
    for(const [x,y] of [[220,380],[800,430],[750,275]]){line([[x,y],[x,y+65]],'#806646',12);circle(x,y-10,42,night?'#2c684d':'#3d9354');}
    label(subject(0).label,515,610,760,29,night?'#e7eedc':'#254540','center');
  }
  let shader, shaderFailure;
  function makeShader() {
    const surface = document.createElement('canvas');
    surface.width = 1024;
    surface.height = 700;
    const gl = surface.getContext('webgl', {preserveDrawingBuffer:true, alpha:false});
    if (!gl) throw new Error('WebGL unavailable');
    const program = gl.createProgram();
    const sources = [
      [gl.VERTEX_SHADER, 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'],
      [gl.FRAGMENT_SHADER, 'precision mediump float;uniform float t;uniform float energy;void main(){vec2 p=gl_FragCoord.xy/vec2(1024.,700.);vec2 q=(p-.5)*vec2(2.9,2.);float r=length(q);float a=atan(q.y,q.x);float waves=sin(r*16.-t*2.8+sin(a*4.+t))*0.5+0.5;float core=exp(-r*r*2.)*(.35+energy*.65);vec3 c=mix(vec3(.02,.025,.09),vec3(.56,.18,.88),waves*core);c+=vec3(.04,.65,.8)*exp(-abs(r-(.55+energy*.22))*26.)*.7;gl_FragColor=vec4(c,1.);}'],
    ];
    for (const [type, source] of sources) {
      const part = gl.createShader(type);
      gl.shaderSource(part, source);
      gl.compileShader(part);
      if (!gl.getShaderParameter(part, gl.COMPILE_STATUS)) throw new Error('Shader compilation failed');
      gl.attachShader(program, part);
      gl.deleteShader(part);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error('Shader linking failed');
    gl.useProgram(program);
    gl.viewport(0, 0, surface.width, surface.height);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,1,-1,-1,1,1,1]), gl.STATIC_DRAW);
    const point = gl.getAttribLocation(program, 'p');
    gl.enableVertexAttribArray(point);
    gl.vertexAttribPointer(point, 2, gl.FLOAT, false, 0, 0);
    return {surface, gl, time:gl.getUniformLocation(program, 't'), energy:gl.getUniformLocation(program, 'energy')};
  }
  function shaderArt() {
    if (!shaderFailure) {
      try {
        shader ??= makeShader();
        if (shader.gl.isContextLost()) throw new Error('WebGL context lost');
        shader.gl.uniform1f(shader.time, state.t);
        shader.gl.uniform1f(shader.energy, state.energy);
        shader.gl.drawArrays(shader.gl.TRIANGLE_STRIP, 0, 4);
        ctx.drawImage(shader.surface, 0, 0, 1024, 700);
      } catch (error) {
        shader = undefined;
        shaderFailure = error.message;
      }
    }
    const glOkay = !shaderFailure;
    diagnostics.backend = glOkay ? 'webgl-shader' : 'canvas-particles';
    if (shaderFailure) diagnostics.warning = shaderFailure;
    diagnostics.energy = state.energy;
    if(!glOkay){box(0,0,1024,700,'#110d25',28);for(let i=0;i<12;i++){ctx.beginPath();ctx.ellipse(512,350,70+i*26,40+i*18,state.t*.2+i*.1,0,Math.PI*2);ctx.strokeStyle=i%2?state.a:state.b;ctx.lineWidth=2;ctx.stroke();}}
    for(let i=0;i<95;i++){const angle=i*2.399+state.t*.16,rad=45+(i*53)%310+state.energy*30;circle(512+Math.cos(angle)*rad,350+Math.sin(angle)*rad*.68,2+i%3,i%3?state.a:state.b);}
    label(subject(0).label,512,625,800,28,'#e9e2ff','center');
  }
  const registry={
    'VS-01':compare,'ISO-02':isometricRoom,'RAD-03':radar,'PAN-04':workbench,'TH-05':speakerIllustration,
    'DOC-06':documentary,'BENTO-07':bento,'NODE-08':flowchart,'SIM-09':lowpoly,'SHADER-10':shaderArt,
  };
  function render(canvas,frame,scene,blueprint,palette,style,timeline,referenceRender){
    if(!registry[style]&&!referenceRender)throw new Error(`No visual renderer for ${style}`);
    ctx=canvas.getContext('2d');ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,canvas.width,canvas.height);
    const z=timeline.safeZones,landscape=canvas.width>canvas.height;
    const header=document.getElementById('header-stack').getBoundingClientRect();
    const widget=document.getElementById('style-widget');const dock=document.getElementById('caption-dock');
    const bottom=getComputedStyle(widget).display==='none'?dock.getBoundingClientRect().top-35:widget.getBoundingClientRect().top-35;
    const referenceTop=Math.max(z.top+(landscape?105:134),header.bottom+18);
    const treatment = timeline.scenePlan ? blueprint.renderTreatment : undefined;
    const chart = treatment === 'bar-chart';
    const design = timeline.scenePlan?.version === 2 ? blueprint.renderDesign : null;
    const region=(referenceRender || chart || timeline.scenePlan?.version === 2)?{x:z.left,y:referenceTop,w:canvas.width-z.left-z.right,h:bottom-referenceTop}:
      landscape?{x:canvas.width*.49,y:z.top+20,w:canvas.width*.51-z.right-20,h:canvas.height-z.top-z.bottom-50}:
      {x:z.left,y:Math.max(400,header.bottom+30),w:canvas.width-z.left-z.right,h:bottom-Math.max(400,header.bottom+30)};
    const scale=Math.min(region.w/1024,region.h/700);
    if(!(scale>0))throw new Error('No room for visual stage');
    const plan=blueprint.visualPlan||scene.visualPlan;
    if(!plan)throw new Error('Scene is missing a visual plan');
    diagnostics={renderer:style,domain:plan.domain,objects:plan.objects.map(o=>o.kind),primitives:0,labels:[],region,backend:'canvas-vector'};
    if (treatment) diagnostics.treatment = treatment;
    state={frame,scene,plan,landscape,metrics:blueprint.detectedMetrics||[],t:(frame-scene.startFrame)/timeline.fps,
      fonts:timeline.fontProfile ? getComputedStyle(canvas) : null,
      progress:clamp((frame-scene.startFrame)/Math.max(1,scene.endFrame-scene.startFrame-1)),energy:timeline.audioEnvelope?.[frame]||0,
      a:palette.accentHero||'#00f5d4',b:palette.accentContender||'#f43f5e',gold:palette.accentWarning||'#facc15'};
    if(referenceRender){
      Object.assign(diagnostics,referenceRender(state,region));
    }else{
      ctx.save();ctx.beginPath();ctx.rect(region.x,region.y,region.w,region.h);ctx.clip();
      ctx.translate(region.x+(region.w-1024*scale)/2,region.y+(region.h-700*scale)/2);ctx.scale(scale,scale);
      const directed = timeline.scenePlan?.version === 2;
      if (!directed) {
        const shake=cue('reject')>0&&cue('reject')<1?Math.sin(state.t*40)*4:0;
        ctx.translate(shake,Math.sin(state.t*1.7)*2);
      }
      if (chart) barChart(design?.beats);
      else if (design?.intent === 'route') spokenRoute(design.beats);
      else if (design?.intent === 'sequence') spokenSequence(design.beats);
      else if (design?.intent === 'focus') spokenMetric(design.beats[0]);
      else if (directed) bento();
      else registry[style]();
      if(cue('reject')){line([[360,650],[664,650]],'#f87171',6);}
      ctx.restore();
    }
    canvas.dataset.renderer=style;canvas.dataset.domain=plan.domain;global.__visualDiagnostics=diagnostics;
    return diagnostics;
  }
  const api={render,registry:Object.keys(registry)};
  global.StudioVisualStyles=api;if(typeof module!=='undefined')module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
