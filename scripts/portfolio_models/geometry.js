// Model factory recovered from the owner's previously rendered 3D production.
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
export const std=(color,metalness=0,roughness=.45,extra={})=>new THREE.MeshStandardMaterial({color,metalness,roughness,...extra});
export const basic=(color,extra={})=>new THREE.MeshBasicMaterial({color,...extra});
export const soft=(color,extra={})=>new THREE.MeshLambertMaterial({color,...extra});
const geometries=new Map();
export function roundedGeometry(w,h,d,r=.04){const radius=Math.min(r,w/3,h/3,d/3),key=[w,h,d,radius].join('/');if(!geometries.has(key))geometries.set(key,new RoundedBoxGeometry(w,h,d,2,radius));return geometries.get(key)}
export function mesh(parent,geometry,material,x=0,y=0,z=0,shadow=true){const m=new THREE.Mesh(geometry,material);m.position.set(x,y,z);m.castShadow=shadow;m.receiveShadow=shadow;parent.add(m);return m}
export function box(parent,w,h,d,material,x=0,y=0,z=0,r=.04,shadow=true){return mesh(parent,roundedGeometry(w,h,d,r),material,x,y,z,shadow)}
export function instances(parent,geometry,material,positions,{shadow=false,rotation=null}={}){
 const m=new THREE.InstancedMesh(geometry,material,positions.length),matrix=new THREE.Matrix4(),quaternion=new THREE.Quaternion();
 if(rotation)quaternion.setFromEuler(new THREE.Euler(...rotation));
 positions.forEach((p,i)=>{matrix.compose(new THREE.Vector3(...p),quaternion,new THREE.Vector3(1,1,1));m.setMatrixAt(i,matrix)});
 m.castShadow=shadow;m.receiveShadow=shadow;m.computeBoundingBox();parent.add(m);return m;
}
export function textTexture(lines,{width=768,height=384,size=86,color='#EAF2E9',background='#172126'}={}){
 const c=document.createElement('canvas');c.width=width;c.height=height;const ctx=c.getContext('2d');if(background){ctx.fillStyle=background;ctx.fillRect(0,0,width,height)}
 ctx.fillStyle=color;ctx.font=`700 ${size}px "Plus Jakarta Sans"`;ctx.textAlign='center';ctx.textBaseline='middle';lines.forEach((line,i)=>ctx.fillText(line,width/2,height/2+(i-(lines.length-1)/2)*size*1.15));
 const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t;
}
export function label(parent,lines,w,h,x,y,z,options){return mesh(parent,new THREE.PlaneGeometry(w,h),basic(0xffffff,{map:textTexture(lines,options)}),x,y,z,false)}
