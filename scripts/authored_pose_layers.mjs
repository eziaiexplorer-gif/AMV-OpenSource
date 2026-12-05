// All points use the artist's pixel space. Rig targets and detached props use
// world coordinates in that same scale, before camera framing.
export const mix = (a,b,t) => a+(b-a)*t;
export const smooth = x => { const t=Math.min(1,Math.max(0,x)); return t*t*(3-2*t); };
export const radians = d => d*Math.PI/180;
export const add = (p,q) => [p[0]+q[0],p[1]+q[1]];
export const sub = (p,q) => [p[0]-q[0],p[1]-q[1]];
export const length = p => Math.hypot(...p);
export function rotate([x,y],a) {
  return [x*Math.cos(a)-y*Math.sin(a),x*Math.sin(a)+y*Math.cos(a)];
}
export function mapPoint(p, bind, current) {
  return add(current.origin,rotate(sub(p,bind.origin).map(v=>v*current.scale/bind.scale),current.angle-bind.angle));
}
export function withBone(ctx, bind, current, draw) {
  ctx.save();
  ctx.translate(...current.origin); ctx.rotate(current.angle-bind.angle);
  ctx.scale(current.scale/bind.scale,current.scale/bind.scale); ctx.translate(-bind.origin[0],-bind.origin[1]);
  draw(); ctx.restore();
}
export function createActor(data) {
  const definition = points => {
    const [origin,joint,end,contact]=points;
    const j=sub(joint,origin), e=sub(end,origin);
    return {pivot:sub(origin,data.root), lengths:[length(j),length(sub(end,joint))],
      bend:e[0]*j[1]-e[1]*j[0]<0?-1:1, anchor:sub(contact,end)};
  };
  const spec={version:1,head:sub(data.neck,data.root),arms:data.arms.map(definition), legs:data.legs.map(definition)};
  const rig=StudioArtRig.create(spec);
  const targets = limbs => limbs.map(limb=>({at:limb[3],angle:0}));
  const bind=rig.solve({root:data.root,hands:targets(data.arms),feet:targets(data.legs)});
  return {spec,bind,rig};
}
// Reach the pose encoded by two art-directed segment angles using the existing
// IK solver. The solver also accepts world-space contact targets directly.
export function anglesTarget(limb, root, lean, upper, lower, tipAngle) {
  const p=add(root,rotate(limb.pivot,lean));
  const wrist=add(add(p,rotate([limb.lengths[0],0],upper)),rotate([limb.lengths[1],0],lower));
  return {at:add(wrist,rotate(limb.anchor,tipAngle)),angle:tipAngle,bend:Math.sin(upper-lower)<0?-1:1};
}
export function propAnchor(held, hand, free, angle) {
  if (![...hand,...free,angle].every(Number.isFinite)) throw Error('Invalid prop contact');
  return {held,at:(held?hand:free).slice(),angle};
}
// One indexed surface per garment. Shared triangle edges keep textured
// cross-sections connected through the knee under scale and rotation.
export function fabricSurface(atlas,width,height) {
  const canvas=document.createElement('canvas');Object.assign(canvas,{width,height});
  const gl=canvas.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:true,preserveDrawingBuffer:true});
  if(!gl)throw Error('Textured fabric requires the local WebGL renderer');
  function shader(type,source){
    const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s;
  }
  const program=gl.createProgram();
  gl.attachShader(program,shader(gl.VERTEX_SHADER,'attribute vec2 pos,uv;uniform vec2 size;varying vec2 tex;void main(){tex=uv;gl_Position=vec4(pos/size*vec2(2.,-2.)+vec2(-1.,1.),0.,1.);}'));
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,'precision mediump float;varying vec2 tex;uniform sampler2D img;void main(){gl_FragColor=texture2D(img,tex);}'));
  gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);gl.uniform2f(gl.getUniformLocation(program,'size'),width,height);
  const texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,atlas);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  for(const [name,offset] of [['pos',0],['uv',8]]){
    const loc=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,16,offset);
  }
  return {canvas,clear(){gl.clear(gl.COLOR_BUFFER_BIT);}, leg(part,bind,live,jointY){
    const [sx,sy,w,h]=part.rect,[ox,oy]=part.origin,vertices=[];
    for(let r=0;r<h+6;r+=6){
      const row=Math.min(r,h),y=oy+row,k=smooth((y-jointY+65)/130);
      for(const dx of [0,w]){
        const point=[ox+dx,y],a=mapPoint(point,bind.upper,live.upper),b=mapPoint(point,bind.lower,live.lower);
        vertices.push(mix(a[0],b[0],k),mix(a[1],b[1],k),(sx+dx)/atlas.width,(sy+row)/atlas.height);
      }
      if(row===h)break;
    }
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.DYNAMIC_DRAW);gl.drawArrays(gl.TRIANGLE_STRIP,0,vertices.length/4);
  }};
}
export function compileTracks(score) {
  return Object.fromEntries(Object.entries(score).map(([name,keys])=>[name,StudioArtRig.track(keys)]));
}

// A through-pose carries velocity into the next interval. Equal keys hold a
// contact exactly, while a change of direction comes to rest at the extremum.
export function throughPoses(keys) {
  if (!Array.isArray(keys) || !keys.length) throw new Error('Expected timed poses');
  const vector = Array.isArray(keys[0]?.[1]);
  const dimensions = vector ? keys[0][1].length : 1;
  const rows = keys.map(([time, value], i) => {
    const point = vector ? value : [value];
    if (!Number.isFinite(time) || (i && time <= keys[i-1][0]) || !dimensions ||
        !Array.isArray(point) || point.length !== dimensions || !point.every(Number.isFinite))
      throw new Error('Invalid timed pose');
    return { time, point:point.slice(), velocity:Array(dimensions).fill(0) };
  });
  for (let i=1; i<rows.length-1; i++) {
    const [before, here, after] = rows.slice(i-1,i+2);
    here.velocity = here.point.map((v,j) => {
      const left = (v-before.point[j])/(here.time-before.time);
      const right = (after.point[j]-v)/(after.time-here.time);
      return left*right>0 ? 2*left*right/(left+right) : 0;
    });
  }
  return time => {
    if (!Number.isFinite(time)) throw new Error('Invalid sample time');
    const i = rows.findIndex(key => key.time > time);
    let point;
    if (i<1) point = rows[i===0 ? 0 : rows.length-1].point.slice();
    else {
      const a=rows[i-1], b=rows[i], span=b.time-a.time, u=(time-a.time)/span;
      point = a.point.map((v,j) => mix(v,b.point[j],smooth(u)) +
        span*u*(1-u)*((1-u)*a.velocity[j]-u*b.velocity[j]));
    }
    return vector ? point : point[0];
  };
}

// Art supplies the endpoints in world space and the four edit-clock frames.
// Grounded anticipation/settle alter the pelvis while the support stays planted.
export function sampleLeap({from,to,height,prepare,takeoff,landing,settled},frame) {
  if (![from,to].every(p=>Array.isArray(p) && p.length===2 && p.every(Number.isFinite)) ||
      ![frame,height,prepare,takeoff,landing,settled].every(Number.isFinite) ||
      height<0 || !(prepare<takeoff && takeoff<landing && landing<settled)) {
    throw new Error('Invalid authored leap endpoints, height or timing.');
  }
  const unit=x=>Math.max(0,Math.min(1,x));
  const travel=unit((frame-takeoff)/(landing-takeoff));
  const arc=4*travel*(1-travel);
  const planted=frame<=takeoff || frame>=landing;
  const phase=frame<=takeoff ? unit((frame-prepare)/(takeoff-prepare)) : unit((frame-landing)/(settled-landing));
  return {travel,arc,planted,load:planted && phase>0 && phase<1 ? Math.sin(phase*Math.PI) : 0,
    contact:[mix(from[0],to[0],travel),mix(from[1],to[1],travel)-height*arc]};
}

// Two-segment spatial IK with a bend guide in world space. Keep the solved
// tip separate from the request so an animator can check unreachable targets.
export function solveSpatialChain(origin, target, [upper, lower], guide) {
  if (![upper,lower].every(n=>Number.isFinite(n)&&n>0)) throw new Error('Invalid spatial limb lengths');
  const axis=target.clone().sub(origin);
  const reach=axis.length();
  if (reach<1e-8) axis.set(0,-1,0); else axis.divideScalar(reach);
  const length=Math.max(Math.abs(upper-lower)+1e-6,Math.min(upper+lower-1e-6,reach));
  const bend=guide.clone().addScaledVector(axis,-guide.dot(axis));
  if (bend.lengthSq()<1e-8) {
    bend.set(Math.abs(axis.x)<.9?1:0,Math.abs(axis.x)<.9?0:1,0);
    bend.addScaledVector(axis,-bend.dot(axis));
  }
  bend.normalize();
  const run=(upper*upper-lower*lower+length*length)/(2*length);
  const joint=origin.clone().addScaledVector(axis,run).addScaledVector(bend,Math.sqrt(Math.max(0,upper*upper-run*run)));
  const tip=origin.clone().addScaledVector(axis,length);
  return {joint,tip,error:tip.distanceTo(target)};
}

// A step moves only during swing. The endpoint is locked in world coordinates
// throughout stance, including when the pelvis or camera moves.
export function samplePlantedFoot([startX,startZ], steps, frame) {
  let x=startX,z=startZ;
  for (const step of steps) {
    if (frame<step.start) break;
    if (frame<step.land) {
      const t=(frame-step.start)/(step.land-step.start), arc=Math.sin(Math.PI*t);
      return {x:mix(x,step.x,smooth(t)),z:mix(z,step.z,smooth(t)),
        lift:step.lift*arc,pitch:.30*arc*(1-2*t),planted:t===0};
    }
    x=step.x; z=step.z;
  }
  return {x,z,lift:0,pitch:0,planted:true};
}
