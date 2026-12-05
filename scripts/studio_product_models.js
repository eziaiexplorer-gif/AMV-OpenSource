import * as THREE from 'three';
import { box, mesh, std } from './geometry.js';

function lathe(parent, profile, material) {
  const points = profile.map(([radius, y]) => new THREE.Vector2(radius, y));
  return mesh(parent, new THREE.LatheGeometry(points, 64), material);
}

function coffee(group) {
  const glaze = std('#ead2a4', .04, .32);
  const blue = std('#255b60', .05, .36);
  mesh(group, new THREE.CylinderGeometry(.88, .75, .10, 64), blue, 0, .05, 0);

  const cup = new THREE.Group();
  cup.position.y = .112;
  group.add(cup);
  lathe(cup, [[0,.02],[.37,.02],[.47,.09],[.57,.70],[.57,.78],[.51,.78],[.49,.72],[.39,.15],[0,.15]], glaze);
  mesh(cup, new THREE.TorusGeometry(.215, .046, 12, 48), glaze, .59, .46, 0);
  mesh(cup, new THREE.CylinderGeometry(.488, .488, .014, 64), std('#3c1c14', .02, .26), 0, .70, 0);

  const filter = new THREE.Group();
  filter.position.y = .91;
  group.add(filter);
  mesh(filter, new THREE.CylinderGeometry(.55, .52, .085, 64), blue, 0, .0425, 0);
  lathe(filter, [[.19,.085],[.28,.085],[.63,.63],[.63,.69],[.57,.69],[.53,.63],[.17,.16]], blue);
  lathe(filter, [[.13,.18],[.19,.18],[.556,.665],[.55,.68],[.51,.67],[.128,.21]], std('#dfaa71', 0, .74));
  for (let index = 0; index < 12; index++) {
    const angle = index * Math.PI / 6;
    const from = new THREE.Vector3(Math.cos(angle) * .31, .13, Math.sin(angle) * .31);
    const to = new THREE.Vector3(Math.cos(angle) * .62, .60, Math.sin(angle) * .62);
    mesh(filter, new THREE.TubeGeometry(new THREE.LineCurve3(from, to), 1, .012, 6, false), blue);
  }
}

function battery(group) {
  const shell = std('#223b46', .43, .37);
  const copper = std('#c48a53', .68, .31);
  const teal = std('#29767c', .41, .42);
  const tray = new THREE.Group();
  group.add(tray);
  box(tray, 2.7, .22, 1.63, shell, 0, -.11, 0, .07);
  for (const x of [-1.07, -.83]) box(tray, .14, .078, .08, copper, x, -.12, .83);

  const cells = new THREE.Group();
  cells.position.y = .024;
  group.add(cells);
  for (const x of [-.91, -.31, .31, .91]) for (const z of [-.36, .36]) {
    mesh(cells, new THREE.CylinderGeometry(.23, .23, .50, 32), teal, x, .25, z);
    mesh(cells, new THREE.CylinderGeometry(.223, .223, .038, 32), copper, x, .516, z);
    mesh(cells, new THREE.CylinderGeometry(.095, .095, .046, 24), copper, x, .552, z);
  }
  const lid = new THREE.Group();
  lid.position.y = .66;
  group.add(lid);
  box(lid, 2.7, .19, 1.63, shell, 0, .095, 0, .064);
  for (const z of [-.19, 0, .19]) box(lid, 1.28, .036, .056, teal, 0, .194, z, .01);
}

function solar(group) {
  const frame = std('#93aeb4', .72, .33);
  box(group, 2.9, .14, 1.78, frame, 0, 0, 0, .046);
  const cells = new THREE.Group();
  cells.position.y = .085;
  group.add(cells);
  box(cells, 2.7, .065, 1.57, std('#172631'), 0, .0325, 0, .026);
  const blue = [std('#142e50', .34, .28), std('#214264', .35, .32)];
  for (const [i, x] of [-1.06, -.53, 0, .53, 1.06].entries()) {
    for (const z of [-.50, 0, .50]) {
      box(cells, .499, .022, .465, blue[i % 2], x, .074, z, .006);
      for (const d of [-.12, .12]) box(cells, .46, .008, .015, frame, x, .088, z + d, .002);
    }
  }
  const rim = new THREE.Group();
  rim.position.y = .19;
  group.add(rim);
  for (const z of [-.84, .84]) box(rim, 2.9, .105, .103, frame, 0, .0525, z, .017);
  for (const x of [-1.398, 1.398]) box(rim, .103, .105, 1.57, frame, x, .0525, 0, .017);
}

function water(group) {
  const bronze = std('#b9764a', .71, .33);
  const steel = std('#a8bdbd', .76, .30);
  const hose = [[.24,-1.36],[.35,-1.36],[.35,1.36],[.24,1.36],[.24,-1.36]];
  lathe(group, hose, steel).rotation.z = Math.PI / 2;
  for (const position of [-1.07, 1.07]) {
    const flange = [[.26,-.065],[.47,-.065],[.47,.065],[.26,.065],[.26,-.065]];
    const ring = lathe(group, flange, bronze);
    ring.position.x = position;
    ring.rotation.z = Math.PI / 2;
  }
  const casing = mesh(group, new THREE.SphereGeometry(.49, 40, 24), bronze);
  casing.scale.x = 1.23;
  // The pipe, flanges and valve body meet in one rigid assembly.
  const valve = new THREE.Group();
  for (const part of [...group.children]) valve.add(part);
  group.add(valve);
  box(group, 1.85, .15, .91, std('#304956', .42, .47), 0, -.57, 0, .035);

  const stem = new THREE.Group();
  group.add(stem);
  mesh(stem, new THREE.CylinderGeometry(.36, .41, .17, 48), bronze, 0, .587, 0);
  mesh(stem, new THREE.CylinderGeometry(.101, .101, .40, 24), steel, 0, .872, 0);
  const wheel = new THREE.Group();
  wheel.position.y = 1.13;
  group.add(wheel);
  const enamel = std('#1a6661', .32, .36);
  mesh(wheel, new THREE.TorusGeometry(.39, .052, 12, 48), enamel).rotation.x = Math.PI / 2;
  for (let i = 0; i < 3; i++) box(wheel, .80, .06, .061, enamel, 0, 0, 0, .018).rotation.y = Math.PI * i / 3;
}

export const productModels = { coffee, battery, solar, water };
