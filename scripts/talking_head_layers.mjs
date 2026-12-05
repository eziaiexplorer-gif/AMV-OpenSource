import { THREE, mountThreeStage } from './authored_three.mjs';

export function mountEditLayers(root, count) {
  const stage = mountThreeStage({root, width: 560, height: 232, alpha: true});
  const colors = [0xc1f278, 0xb59eff, 0xffad80, 0x84dace];
  const cards = [];
  stage.camera.position.set(0, 1.35, 6.5);
  stage.camera.lookAt(0, 0, 0);
  stage.scene.add(new THREE.HemisphereLight(0xffffff, 0x493461, 2.1));
  const light = new THREE.DirectionalLight(0xffeee3, 2.4);
  light.position.set(-2, 3, 5);
  stage.scene.add(light);
  for (let i = 0; i < count; i++) {
    const card = new THREE.Group();
    const border = new THREE.Mesh(new THREE.BoxGeometry(2.1, 1.21, .14),
      new THREE.MeshStandardMaterial({color: colors[i], roughness: .53}));
    const inset = new THREE.Mesh(new THREE.BoxGeometry(1.89, .98, .025),
      new THREE.MeshStandardMaterial({color: 0x211e29, roughness: .78}));
    inset.position.z = .09;
    card.add(border, inset);
    for (let line = 0; line < 3; line++) {
      const width = .78 + Math.sin(line + i * 1.4) * .34;
      const strip = new THREE.Mesh(new THREE.BoxGeometry(width, .038, .025),
        new THREE.MeshBasicMaterial({color: colors[i]}));
      strip.position.set(-.73 + width / 2, .24 - line * .22, .113);
      card.add(strip);
    }
    cards.push(card);
    stage.scene.add(card);
  }
  return progress => {
    for (const [i, card] of cards.entries()) {
      const distance = i - (count - 1) / 2;
      const reveal = Math.min(1, Math.max(0, (progress * 1.5 - i * .11) * 3));
      card.visible = reveal > 0;
      card.position.set(distance * (1.13 + .7 * reveal), (1 - reveal) * -.94, distance * -.28);
      card.rotation.set(-.12 + .12 * Math.sin(progress * Math.PI), -.44 + progress * .3 + distance * .11, .03 * distance);
    }
    return stage.render();
  };
}
