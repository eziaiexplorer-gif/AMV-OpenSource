// A small character drawing vocabulary. Geometry lives in the cast registry.
const ink='#192e33',paper='#efdfbc',cheek='#ce9479';
function line(c,points,color,width){
  c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
  c.lineCap='round';c.lineJoin='round';c.strokeStyle=color;c.lineWidth=width;c.stroke();
}
function fill(c,d,color){c.fillStyle=color;c.fill(new Path2D(d));}
function ellipse(c,x,y,rx,ry,color){
  c.beginPath();c.ellipse(x,y,rx,ry,0,0,Math.PI*2);c.fillStyle=color;c.fill();
}
export function register(p){
  const arm=(side)=>({pivot:[side*8,-p.torso+11],lengths:[p.arm,p.arm*.98],anchor:[0,0],bend:side===1?1:-1});
  const leg=(side)=>({pivot:[side*4,0],lengths:[p.leg,p.leg],anchor:[0,0],bend:side===1?1:-1});
  return StudioArtRig.create({version:1,head:[0,-p.torso-29],arms:[arm(-1),arm(1)],legs:[leg(-1),leg(1)]});
}
// Ease the visible contour into and out of a measured joint. Endpoints stay
// on the solved shoulder and wrist (or hip and foot) throughout the motion.
function limbStroke(c,limb,color,width){
  const [a,j,b]=[limb.origin,limb.joint,limb.end];
  const inset=(p,k)=>j[k]+(p[k]-j[k])*.29;
  c.beginPath();c.moveTo(...a);c.lineTo(inset(a,0),inset(a,1));
  c.quadraticCurveTo(...j,inset(b,0),inset(b,1));c.lineTo(...b);
  c.strokeStyle=color;c.lineWidth=width;c.lineJoin='round';c.lineCap='round';c.stroke();
}
export function palm(c,x,y,dir,spread,gesture='open',angle=-.32){
  c.save();c.translate(x,y);c.scale(dir,1);c.rotate(angle);
  const thumb=-7-4*spread;
  let d;
  if(gesture==='point') d='M-5,-5Q1,-7 7,-5L25,-5Q29,-4 26,-1L12,1Q16,5 10,9Q1,11 -6,5Z';
  else if(gesture==='relaxed') d='M-5,-5Q1,-8 7,-5Q13,-5 16,-1Q18,1 15,3L11,3Q9,10 3,9L-5,5Z';
  else d='M-6,-5Q1,-7 4,'+thumb+'Q7,'+(thumb-2)+' 8,'+thumb+'L8,-5L21,-6Q26,-5 23,-1Q20,5 11,8Q2,12 -6,5Z';
  const silhouette=new Path2D(d);
  c.fillStyle=paper;c.fill(silhouette);c.strokeStyle=ink;c.lineWidth=2.2;c.lineJoin='round';c.stroke(silhouette);
  c.restore();
}
export function figure(c,p,b,face){
  const foot=(l,i)=>{
    limbStroke(c,l,i?ink:'#38484a',p.width+1);
    c.save();c.translate(...l.end);c.scale(p.facing,1);
    fill(c,'M-8,-8q9,3 13,1q10,2 20,7q7,6 -3,7h-31q-5,-8 1,-15Z',ink);c.restore();
  };
  const arm=(l,near)=>{
    limbStroke(c,l,'#8d9585',p.width*.87+1.6);
    limbStroke(c,l,near?ink:'#253a40',p.width*.87);
  };
  foot(b.legs[0],0);foot(b.legs[1],1);arm(b.arms[0],false);
  palm(c,...b.arms[0].end,p.facing,.20,'relaxed',face.farAngle??.98);
  c.save();c.translate(...b.body.origin);c.rotate(b.body.angle);
  const t=p.torso;
  c.beginPath();c.moveTo(0,4);c.quadraticCurveTo(-9*p.facing,-t*.48,0,-t-13);c.strokeStyle=ink;c.lineWidth=p.width*1.4;c.stroke();
  if(p.cap){line(c,[[-5,-t+17],[3,-t+48]],p.accent,9);ellipse(c,3,-t+52,6,9,'#c3ae80');}
  else{fill(c,'M-12,'+(-t+4)+'q6,7 24,0l-2,10 -17,5 -17,21 5,-28Z',p.accent);}
  c.restore();
  c.save();c.translate(...b.head.origin);c.rotate(b.head.angle);c.scale(p.facing*p.head/45,p.head/45);
  ellipse(c,-2,-13,45,p.cap?49:44,ink);ellipse(c,0,-15,40,p.cap?43:39,paper);
  if(p.cap){
    fill(c,'M-46,-27Q-45,-59 -14,-65Q10,-70 31,-47L52,-43Q55,-37 39,-34Q10,-42 -43,-19Z',ink);
    fill(c,'M-38,-40q13,-23 34,-21q17,0 25,12q-36,-6 -59,9Z','#59716f');
    line(c,[[-31,-18],[5,-22]],'#526866',2);
    c.strokeStyle=ink;c.lineWidth=2.5;c.strokeRect(4,-28,18,14);c.strokeRect(28,-29,10,12);
  }else{
    ellipse(c,-38,-40,15,17,ink);
    fill(c,'M-41,-29Q-30,-67 1,-59Q29,-58 37,-34Q19,-47 8,-41Q-12,-28 -31,-30L-36,-14Z',ink);
  }
  const e=face.alarm, blink=face.blink;
  for(const [x,w] of [[12,3.6],[32,2.4]]){
    ellipse(c,x+face.gaze*2,-19-e*2,w,Math.max(.7,(5+e*3)*(1-blink)),ink);
    line(c,[[x-5,-31-e*4],[x+3,-32-e*2]],ink,2.4);
  }
  ellipse(c,12,-5,5.6,2.6,cheek);
  c.beginPath();c.moveTo(12,4);c.quadraticCurveTo(20,5+face.relief*11+e*4,29,3+e*4);c.strokeStyle=ink;c.lineWidth=2.6;c.stroke();
  if(e>.45)ellipse(c,22,7,3.8,Math.max(.1,e*4),ink);
  c.restore();arm(b.arms[1],true);
}
