#!/usr/bin/env node
/* Local-only 16:9 identity film and deterministic PNG still export. */
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');
const {spawn, spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {pipeline} = require('node:stream/promises');
const {launchBrowser, requireNewOutput, publishRender} = require('./render_runtime');
const {probe, validateExport, validateExportEncoding, bt709Tags} = require('./render_checks');
const {validateOverrides, inspectDesign, summarizeDesign} = require('./design_gate');
const {writeScore} = require('./brand_motion_audio');
const fontFiles = {Space:'SpaceGrotesk', Instrument:'InstrumentSerif', Plex:'IBMPlexMono'};
const arity = {M:2,L:2,C:6,Q:4,Z:0};
const svgNumber = /[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g;

function pathTopology(d) {
  if (typeof d!=='string' || !d.length || d.length>8000) throw Error('Invalid SVG path');
  const token=/[MLCQZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g;
  if(d.replace(token,'').replace(/[\s,]/g,'')!=='') throw Error('Use explicit absolute M/L/C/Q/Z commands');
  const terms=d.match(token) || [];
  if(terms[0]!=='M' || terms.at(-1)!=='Z') throw Error('Use closed SVG subpaths');
  const commands=[];
  for(let i=0;i<terms.length;) {
    const cmd=terms[i++];
    if(!Object.hasOwn(arity,cmd)) throw Error('Every SVG segment needs an explicit command');
    commands.push(cmd);
    for(let j=0;j<arity[cmd];j++) {
      const v=Number(terms[i++]);
      if(!Number.isFinite(v) || Math.abs(v)>10000) throw Error('Invalid SVG coordinate');
    }
  }
  return commands.join('');
}
function polygonVertices(d, topology=pathTopology(d)) {
  if (!/^ML{2,23}Z$/.test(topology)) throw Error('A prism contour must be one closed M/L polygon with 3–24 vertices');
  const coords=d.match(svgNumber).map(Number), vertices=[];
  for (let i=0;i<coords.length;i+=2) vertices.push([coords[i],coords[i+1]]);
  const area=vertices.reduce((sum,[x,y],i)=>{
    const [nextX,nextY]=vertices[(i+1)%vertices.length];
    return sum+x*nextY-y*nextX;
  },0);
  if (Math.abs(area)<1 || coords.some(v=>Math.abs(v)>300) || new Set(vertices.map(v=>v.join(','))).size!==vertices.length) {
    throw Error('A prism polygon needs distinct vertices, nonzero area and coordinates through ±300');
  }
  return area>0 ? vertices : vertices.reverse();
}
function validateBrief(b) {
  const phrase=s=>typeof s==='string' && s.trim().length>0 && s.length<=95;
  if(!b || b.version!==1 || ![b.name,b.tagline,b.context,b.edition].every(phrase)) throw Error('Invalid brand brief');
  if(!Number.isFinite(b.seconds) || b.seconds<=0 || b.seconds>60) throw Error('Invalid duration');
  if(!['Space','Instrument'].includes(b.wordmarkFont) || !Number.isFinite(b.wordmarkWeight) || b.wordmarkWeight<100 || b.wordmarkWeight>900) throw Error('Invalid wordmark font or weight');
  if(!Array.isArray(b.opticalCenter) || b.opticalCenter.length!==2 || !b.opticalCenter.every(Number.isFinite)) throw Error('Invalid optical center');
  if(!['paper','ink','accent','pale','shadow'].every(k=>/^#[a-f0-9]{6}$/i.test(b.palette?.[k]))) throw Error('Invalid palette');
  const prism=b.motion!==undefined;
  if(prism && (!Number.isFinite(b.motion?.depth) || b.motion.depth<1 || b.motion.depth>100 || !['contrast','mono'].includes(b.motion.type))) {
    throw Error('Prism motion needs a depth of 1–100 and contrast or mono typography');
  }
  if(b.motion?.lockupAsset!==undefined && !/^[0-9a-f]{64}$/.test(b.motion.lockupAsset)) throw Error('Lockup asset needs a SHA-256 digest');
  if(!Array.isArray(b.parts) || !b.parts.length || b.parts.length>24) throw Error('Expected 1–24 vector parts');
  for(const part of b.parts) {
    const topology=pathTopology(part.path);
    if(part.from!==undefined && pathTopology(part.from)!==topology) throw Error('Morph path topology differs');
    if(!Array.isArray(part.travel) || part.travel.length!==3 || !part.travel.every(Number.isFinite)) throw Error('Invalid travel vector');
    if(prism) {
      polygonVertices(part.path,topology);
      if(part.travel.some((v,i)=>Math.abs(v)>(i===2?180:220))) throw Error('Prism travel outside bounded stage');
    }
  }
  if(!Array.isArray(b.scenes) || !b.scenes.length || b.scenes[0].at!==0 || b.scenes.at(-1).kind!=='lockup') throw Error('Start at zero and finish on a lockup');
  const kinds=prism ? ['prism','register','lockup'] : ['sculpture','impression','assembly','relief','lockup'];
  const camera=k=>Array.isArray(k) && k.length===3 && k.every(Number.isFinite) && Math.abs(k[0])<=1.2 && Math.abs(k[1])<=1.2 && k[2]>=0 && k[2]<=1.6;
  b.scenes.forEach((s,i)=>{
    if(!Number.isFinite(s.at) || s.at>=b.seconds || (i && s.at<=b.scenes[i-1].at)) throw Error('Invalid scene timing');
    if(!kinds.includes(s.kind) || !phrase(s.chapter)) throw Error('Invalid scene');
    if(s.kind!=='lockup' && (!Array.isArray(s.lines) || s.lines.length!==2 || !s.lines.every(phrase) || ((!prism || s.caption!==undefined) && !phrase(s.caption)))) {
      throw Error('Invalid chapter typography');
    }
    if(s.turn!==undefined && (!Number.isFinite(s.turn) || s.turn<=0 || s.turn>3)) throw Error('Invalid paper ribbon turns');
    if(prism && (!['paper','ink'].includes(s.stage) || (s.kind!=='lockup' && !['left','right'].includes(s.side)))) throw Error('Invalid prism stage or mark position');
    if(prism && s.kind==='lockup' && i!==b.scenes.length-1) throw Error('The prism lockup belongs at the end');
    if(s.kind==='prism' && ![s.from,s.to].every(camera)) throw Error('Prism scene needs bounded camera poses [yaw, pitch, spread]');
    if(s.macro!==undefined && (s.kind!=='prism' || typeof s.macro!=='boolean')) throw Error('Only prism scenes can request a macro opening');
  });
  if(!Number.isFinite(b.score?.bpm) || b.score.bpm<=0 || b.score.bpm>360 || !Array.isArray(b.score.notes) || !b.score.notes.length || b.score.notes.length>512) throw Error('Invalid score');
  for(const note of b.score.notes) {
    if(!Array.isArray(note) || note.length!==4) throw Error('Invalid score event');
    const [beat,midi,voice,gain]=note;
    if(!Number.isFinite(beat) || beat<0 || beat*60/b.score.bpm>=b.seconds || !Number.isInteger(midi) || midi<0 || midi>127 ||
        !['felt','pluck','glass','hit'].includes(voice) || !Number.isFinite(gain) || gain<=0 || gain>1) throw Error('Invalid score event');
  }
}
function format(b, args) {
  const width=Number(args.width??b.width??1920), fps=Number(args.fps??b.fps??60);
  if(!Number.isInteger(width) || width<32 || width>3840 || width%32 || !Number.isInteger(fps) || fps<1 || fps>120) throw Error('Width must be a multiple of 32 through 3840; fps must be 1–120');
  const totalFrames=Math.round(b.seconds*fps);
  if(totalFrames<1 || Math.abs(totalFrames-b.seconds*fps)>1e-6) throw Error('Duration must equal a whole number of output frames');
  const frame=args.frame===undefined ? undefined : Number(args.frame);
  if(frame!==undefined && (!Number.isInteger(frame) || frame<0 || frame>=totalFrames)) throw Error('Frame outside timeline');
  validateOverrides(b.design?.overrides??[], totalFrames);
  return {width,height:width*9/16,fps,totalFrames,frame};
}
function readLockupAsset(b, filename) {
  const expected=b.motion?.lockupAsset;
  if(!expected && !filename) return;
  if(!expected || !filename || path.extname(filename).toLowerCase()!=='.svg') throw Error('Pass the local SVG with --logo for a brief with a lockup asset digest');
  const data=fs.readFileSync(filename);
  if(createHash('sha256').update(data).digest('hex')!==expected) throw Error('Lockup SVG does not match the brief digest');
  const pathOnly=/^\s*<svg\s+([^<>]+)>\s*<path\s+d=(['"])[MmLlCcQqHhVvSsTtAaZz\d+.,eE\s-]+\2\s*\/>\s*<\/svg>\s*$/;
  const attributes=data.length<=262144 ? data.toString('utf8').match(pathOnly)?.[1] : undefined;
  const box=attributes?.match(/(?:^|\s)viewBox=(['"])([-+\d.eE,\s]+)\1(?=\s|$)/);
  const dimensions=box?.[2].trim().split(/[\s,]+/).map(Number);
  const namespace=box && attributes.replace(box[0],'').trim();
  if(!/^xmlns=(['"])http:\/\/www\.w3\.org\/2000\/svg\1$/.test(namespace) ||
     dimensions?.length!==4 || !dimensions.every(Number.isFinite) || dimensions[2]<=0 || dimensions[3]<=0) {
    throw Error('Lockup needs a path-only SVG with one path and an explicit viewBox');
  }
  return 'data:image/svg+xml;base64,'+data.toString('base64');
}
async function createScene(browser,b,dimensions,lockupAsset) {
  if(Boolean(b.motion?.lockupAsset)!==Boolean(lockupAsset)) throw Error('The brief and supplied lockup must agree');
  const page=await browser.newPage();
  await page.setContent('<canvas></canvas>');
  for(const [family,file] of Object.entries(fontFiles)) {
    const data=fs.readFileSync(path.join(__dirname,'studio_fonts',file+'.ttf')).toString('base64');
    await page.evaluate(async ({family,data})=>{
      const font=new FontFace(family,'url(data:font/ttf;base64,'+data+')',{weight:family==='Space'?'300 700':'400'});
      document.fonts.add(await font.load());
    },{family,data});
  }
  if(b.motion) {
    await page.addScriptTag({path:path.join(__dirname,'brand_motion_prism.js')});
    b={...b,parts:b.parts.map(part=>({...part,vertices:polygonVertices(part.path)}))};
  }
  await page.addScriptTag({path:path.join(__dirname,'brand_motion_scene.js')});
  await page.evaluate(async ({b,width,height,lockupAsset})=>{
    const canvas=document.querySelector('canvas'); canvas.width=width; canvas.height=height;
    let logo;
    if(lockupAsset) {
      logo=new Image(); logo.src=lockupAsset; await logo.decode();
      if(!logo.naturalWidth || !logo.naturalHeight) throw Error('The lockup SVG needs finite intrinsic dimensions');
    }
    const render=window.createBrandRenderer(canvas,b,logo);
    window.frameBytes=(index,fps,png)=>{
      render(index,fps);
      return canvas.toDataURL(png?'image/png':'image/jpeg',.975).split(',')[1];
    };
    window.brandLayout=(index,fps)=>render(index,fps,true);
  },{b,...dimensions,lockupAsset});
  const capture=async (index,png=false)=>Buffer.from(await page.evaluate(([i,f,p])=>window.frameBytes(i,f,p),[index,dimensions.fps,png]),'base64');
  capture.inspect=index=>page.evaluate(([i,f])=>window.brandLayout(i,f),[index,dimensions.fps]);
  return capture;
}
async function encode(capture,b,f,tmp) {
  const wav=path.join(tmp,'score.wav'), outfile=path.join(tmp,'film.mp4');
  writeScore(wav,b.score,b.seconds);
  const command=['-v','error','-nostdin','-f','image2pipe','-vcodec','mjpeg','-framerate',String(f.fps),'-i','pipe:0','-i',wav,
    '-map','0:v','-map','1:a','-c:v','libx264','-threads','2','-preset','veryfast','-crf','16',
    '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,'+bt709Tags,'-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
    '-c:a','aac','-b:a','192k','-movflags','+faststart','-metadata','title='+b.name,'-metadata','comment=Independent original motion study',outfile];
  const ffmpeg=spawn('ffmpeg',command,{stdio:['pipe','ignore','pipe']});
  let detail='';
  ffmpeg.stderr.on('data',v=>{detail=(detail+v).slice(-4000);});
  const exit=new Promise((resolve,reject)=>{ffmpeg.once('error',reject); ffmpeg.once('close',code=>code===0?resolve():reject(Error('FFmpeg failed: '+detail)));});
  async function* frames() {for(let i=0;i<f.totalFrames;i++) yield await capture(i);}
  try {
    await Promise.all([exit,pipeline(frames(),ffmpeg.stdin)]);
    const metadata=probe(outfile);
    validateExport(metadata,f); validateExportEncoding(metadata);
    const decode=spawnSync('ffmpeg',['-v','error','-nostdin','-i',outfile,'-f','null','-'],{encoding:'utf8',timeout:120000});
    if(decode.error || decode.status!==0 || decode.stderr.trim()) throw Error(`Export decode validation failed: ${decode.error?.message || decode.stderr}`);
    return outfile;
  } finally { if(ffmpeg.exitCode===null) ffmpeg.kill(); }
}
async function main() {
  const {values:a}=parseArgs({options:Object.fromEntries(['brief','out','width','fps','frame','logo'].map(key=>[key,{type:'string'}]))});
  if(!a.brief || !a.out) throw Error('Use --brief brand.json --out film.mp4 [--width 960] [--fps 30] [--logo lockup.svg] or --frame N --out pose.png');
  const b=JSON.parse(fs.readFileSync(a.brief,'utf8')); validateBrief(b);
  const lockupAsset=readLockupAsset(b,a.logo);
  const f=format(b,a), out=path.resolve(a.out), png=f.frame!==undefined;
  if(path.extname(out).toLowerCase()!==(png?'.png':'.mp4')) throw Error('Use .png for stills or .mp4 for video');
  requireNewOutput(out);
  fs.mkdirSync(path.dirname(out),{recursive:true});
  const tmp=fs.mkdtempSync(path.join(path.dirname(out),'.brand-motion-'));
  let browser;
  try {
    browser=await launchBrowser(require('playwright'));
    const capture=await createScene(browser,b,f,lockupAsset);
    const samples=png?[f.frame]:b.scenes.flatMap((scene,index)=>{
      const end=b.scenes[index+1]?.at??b.seconds;
      return [Math.ceil((scene.at+1.13)*f.fps),Math.ceil(end*f.fps)-1].filter(frame=>frame/f.fps<end);
    });
    const designFrames=[];
    for(const frame of new Set(samples)) {
      const labels=await capture.inspect(frame);
      if(!labels?.length) continue;
      const blocks=labels.filter(label=>label.text.length>1);
      const pairs=blocks.flatMap((label,i)=>blocks.slice(i+1).map(other=>[label,other]));
      const designQuality=inspectDesign({width:1920,height:1080,safe:{left:88,right:88,top:48,bottom:48},labels,pairs,
        authorizedCopy:[b.name,b.tagline,b.context,b.edition,...b.scenes.flatMap(s=>[s.chapter,s.caption,...s.lines??[]])].join(' ')},
      frame,b.design?.overrides);
      if(designQuality.hardFails.length) throw Error(`Brand layout at frame ${frame}: ${designQuality.hardFails.join('; ')}`);
      designFrames.push({frame,designQuality});
    }
    let file;
    if(png) {file=path.join(tmp,'frame.png'); fs.writeFileSync(file,await capture(f.frame,true));}
    else file=await encode(capture,b,f,tmp);
    publishRender([[file,out]]);
    console.log(JSON.stringify({output:out,name:b.name,...f,designQuality:{
      ...summarizeDesign(designFrames,{route:'brand'}),hardFails:[],coverage:'readable holds',measuredFrames:designFrames.map(s=>s.frame),
      pendingBrief:['audience','objective','message','artDirection','typography','grid','hierarchy','motion','rhythm','storytelling','sound'].filter(key=>!b.design?.brief?.[key]),
    }}));
  } finally {
    try {if(browser) await browser.close();}
    finally {fs.rmSync(tmp,{recursive:true,force:true});}
  }
}
module.exports={validateBrief,format,createScene,readLockupAsset};
if(require.main===module) main().catch(error=>{console.error(error.message);process.exitCode=1;});
