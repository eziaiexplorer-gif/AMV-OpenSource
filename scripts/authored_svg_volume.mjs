// Construct native bevel volume and separately articulated inlays from a local contour model.
function pathFrom(points, width, Shape) {
  if (!Array.isArray(points) || points.length < 3 ||
      points.some(point => !Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite))) {
    throw new Error('An SVG contour needs three or more finite points.');
  }
  return new Shape(points.map(([x,y]) => ({x:x*width,y:y*width})));
}

function smoothWalls(THREE, geom) {
  // Keep the planar cap normals. Adjacent bevel strips share smoothed wall normals.
  const positions = geom.attributes.position, normals = geom.attributes.normal;
  const vertex = new THREE.Vector3(), normal = new THREE.Vector3(), generated = new Map();
  function key(i) {
    vertex.fromBufferAttribute(positions, i);
    return vertex.toArray().map(value=>Math.round(value*1e5)).join(',');
  }
  for (const group of geom.groups.filter(part=>part.materialIndex===1)) {
    const limit=group.start+group.count;
    for (let i=group.start;i<limit;i++) {
      const match=key(i);
      if (!generated.has(match)) generated.set(match,new THREE.Vector3());
      generated.get(match).add(normal.fromBufferAttribute(normals,i));
    }
    for (let i=group.start;i<limit;i++) {
      normal.copy(generated.get(key(i))).normalize();
      normals.setXYZ(i,normal.x,normal.y,normal.z);
    }
  }
}

function paintGradient(THREE, geometry, gradient, width) {
  const positions=geometry.getAttribute('position'), data=new Float32Array(positions.count*3);
  const [x,y]=gradient.from, dx=gradient.to[0]-x, dy=gradient.to[1]-y;
  const length=dx*dx+dy*dy;
  if (!length || gradient.stops.length < 2) throw new Error('Invalid SVG linear gradient.');
  const stops=gradient.stops.map(([offset,color])=>[offset,new THREE.Color(color)]);
  const color=new THREE.Color();
  for (let i=0;i<positions.count;i++) {
    const t=Math.max(0,Math.min(1,((positions.getX(i)/width-x)*dx+(positions.getY(i)/width-y)*dy)/length));
    const index=stops.findIndex(stop=>stop[0]>=t);
    if (index===-1) color.copy(stops.at(-1)[1]);
    else if (index===0) color.copy(stops[0][1]);
    else {
      const [lo,a]=stops[index-1], [hi,b]=stops[index];
      color.copy(a).lerp(b,(t-lo)/(hi-lo));
    }
    color.toArray(data,i*3);
  }
  geometry.setAttribute('color',new THREE.BufferAttribute(data,3));
}

export function createIconGeometry(THREE, model, {width, depth, bevel, bevelSize = bevel * .66}) {
  if (![width,depth,bevel,bevelSize].every(value=>Number.isFinite(value)&&value>0)) {
    throw new Error('Icon width, depth and bevel must be positive.');
  }
  const contour=pathFrom(model.outline,width,THREE.Shape);
  const body=new THREE.ExtrudeGeometry(contour,{depth,bevelEnabled:true,bevelThickness:bevel,
    bevelSize,bevelSegments:6,curveSegments:1,steps:1});
  body.translate(0,0,-depth/2);
  smoothWalls(THREE,body);
  paintGradient(THREE,body,model.gradient,width);
  const faceZ=depth/2+bevel;
  const inlays=model.inlays.map(points=>{
    const bounds=new THREE.Box2().setFromPoints(points.map(point=>new THREE.Vector2(...point)));
    const center=bounds.getCenter(new THREE.Vector2());
    const contour=pathFrom(points.map(([x,y])=>[x-center.x,y-center.y]),width,THREE.Shape);
    const trim=.012*width;
    const geometry=new THREE.ExtrudeGeometry(contour,{depth:trim,bevelEnabled:true,
      bevelThickness:trim*.45,bevelSize:trim*.25,bevelSegments:3,curveSegments:1,steps:1});
    smoothWalls(THREE,geometry);
    return {geometry,center:[center.x*width,center.y*width,faceZ-.005]};
  });
  return {body,inlays,faceZ};
}
