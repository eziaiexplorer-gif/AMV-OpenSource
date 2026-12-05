#!/usr/bin/env node
// Extract an SVG's filled outline, holes and user-space linear gradient without loading external content.
const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');
const { launchBrowser } = require('../scripts/render_runtime');

async function main() {
  const [source, output, fill] = process.argv.slice(2);
  if (!source || !output) throw Error('Usage: node tools/extract_svg_character.cjs input.svg model.json [fill]');
  const svg = await fs.readFile(source, 'utf8');
  const three = path.dirname(require.resolve('three'));
  const browser = await launchBrowser(require('playwright'));
  try {
    const page = await browser.newPage();
    await page.route('**/*', async route => {
      const request = new URL(route.request().url());
      if (request.origin !== 'http://svg-extraction.invalid') return route.abort();
      if (request.pathname === '/') return route.fulfill({contentType:'text/html',
        body:'<script type="importmap">{"imports":{"three":"/three.js"}}</script>'});
      const modules = {'/three.js':path.join(three,'three.module.js'),
        '/loader.js':path.join(three,'../examples/jsm/loaders/SVGLoader.js')};
      return modules[request.pathname] ? route.fulfill({path:modules[request.pathname],contentType:'text/javascript'}) : route.abort();
    });
    await page.goto('http://svg-extraction.invalid/');
    const result = await page.evaluate(async ({svg,fill}) => {
      const { SVGLoader } = await import('/loader.js');
      const parsed = new SVGLoader().parse(svg);
      const eligible = parsed.paths.filter(path=>fill ? path.userData.node.getAttribute('fill')===fill :
        /^url\(#/.test(path.userData.node.getAttribute('fill')||''));
      if (eligible.length!==1) throw Error('Expected one selected SVG fill path.');
      const data=eligible[0], node=data.userData.node;
      const [shape,...others]=SVGLoader.createShapes(data);
      if (!shape || others.length) throw Error('Expected one outer contour.');
      const points=shape.getSpacedPoints(184).slice(0,-1);
      const x=points.map(p=>p.x),y=points.map(p=>p.y);
      const bounds=[Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];
      const width=bounds[2]-bounds[0],cx=(bounds[0]+bounds[2])/2,cy=(bounds[1]+bounds[3])/2;
      const project=p=>[+( (p.x-cx)/width ).toFixed(6),+((cy-p.y)/width).toFixed(6)];
      const rawFill=node.getAttribute('fill');
      const gradient=node.ownerDocument.getElementById(rawFill.match(/^url\(#([^)]*)\)$/)?.[1]);
      if (gradient?.localName!=='linearGradient' || gradient.getAttribute('gradientUnits')!=='userSpaceOnUse') {
        throw Error('Expected a user-space linear gradient.');
      }
      const transform=node=>Array.from(node.transform?.baseVal||node.gradientTransform?.baseVal||[]).reduce((m,value)=>
        m.multiply(new DOMMatrix([value.matrix.a,value.matrix.b,value.matrix.c,value.matrix.d,value.matrix.e,value.matrix.f])),new DOMMatrix());
      let matrix=transform(gradient);
      for (let element=node;element;element=element.parentElement) matrix=transform(element).multiply(matrix);
      const x1=Number(gradient.getAttribute('x1')||0),y1=Number(gradient.getAttribute('y1')||0);
      const x2=Number(gradient.getAttribute('x2')||0),y2=Number(gradient.getAttribute('y2')||0);
      const from=new DOMPoint(x1,y1).matrixTransform(matrix);
      const inverse=matrix.inverse(), gx=x2-x1,gy=y2-y1;
      const covx=inverse.a*gx+inverse.b*gy, covy=inverse.c*gx+inverse.d*gy;
      const distance=(gx*gx+gy*gy)/(covx*covx+covy*covy);
      const to=new DOMPoint(from.x+covx*distance,from.y+covy*distance);
      return {version:1,svgViewBox:node.ownerDocument.documentElement.getAttribute('viewBox'),bounds,
        outline:points.map(project),
        inlays:shape.holes.map(hole=>hole.getSpacedPoints(64).slice(0,-1).map(project)),
        gradient:{from:project(from),to:project(to),stops:[...gradient.querySelectorAll('stop')].map(stop=>{
          const raw=stop.getAttribute('offset');
          return [raw.endsWith('%')?parseFloat(raw)/100:Number(raw),stop.getAttribute('stop-color').toUpperCase()];
        })}};
    },{svg,fill});
    result.sourceSha256=crypto.createHash('sha256').update(svg).digest('hex');
    await fs.writeFile(output,JSON.stringify(result)+'\n');
    console.log(JSON.stringify({outlinePoints:result.outline.length,holes:result.inlays.length,gradient:result.gradient,bounds:result.bounds}));
  } finally {
    await browser.close();
  }
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
