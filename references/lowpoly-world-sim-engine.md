# 3D Low-Poly Interactive World & Modular Time-Lapse Builder Engine (`Style SIM-09`)
*Brand-Neutral 3D Low-Poly Simulation World, Day/Sunset/Night Cycle, 5-Stage Modular Building Assembly, & Community HUD Blueprint*

The SIM-09 script preset draws a Canvas 2.5D illustration. For a mesh-based
world with camera parallax, animated lights and authored assembly, build
the editable scene through the local Three.js route. [Production guide](authored-three-production.md)

The world architecture, community input and Three.js factory below are design references. A production build maps the relevant ideas into the authored world and camera.

---

## 1. Visual & 3D World Architecture (`Style SIM-09`)

### A. 3-Phase Dynamic Sky & Lighting Cycle
1. **Daytime (`07:00 – 16:30`)**:
   - **Sky Gradient**: Clear sky blue (`#6EC1F6` top -> `#BEE3F8` horizon) with fluffy low-poly white/cream cloud clusters (`IcosahedronGeometry(r, 1)` scaled flat).
   - **Horizon Backdrop**: Faceted low-poly pastel mountains (`#A48AB8` lit face, `#826799` shadow face, `flatShading: true`).
   - **Terrain Grid**: Checkerboard fields (`#9EE065`, `#86CC52`, `#B4EC7E`) surrounding a central clearing (`#76C945`) with a dirt/stone path (`#C4A47C`), conical grass tufts (`ConeGeometry(0.08, 0.28, 5)`), and low-poly icosahedron trees (`#4CAF36`).
2. **Sunset / Golden Hour (`17:30 – 18:30`)**:
   - **Sky Gradient**: Warm lavender-amber dusk (`#A58FAA` -> `#E2A687`), warm golden directional light (`0xFDBA74`), long soft shadows.
3. **Nighttime Overtime (`19:30 – 00:00`)**:
   - **Sky Gradient**: Deep indigo-navy night sky (`#0F1738` -> `#1E2552`) with star particles, dark indigo mountains (`#262254`), and dark emerald grass (`#1C4D29`).
   - **Night Lighting & Volumetric Cones**: Warm streetlamps (`#FDE047` bulb) and builder characters holding flashlights with translucent volumetric light cones (`THREE.ConeGeometry(0.85, 3.2, 20, 1, true)`, `MeshBasicMaterial({ color: 0xFEF08A, transparent: true, opacity: 0.22, depthWrite: false })`).

---

### B. Customizable 3D Low-Poly Characters (`Mayor / Chief Architect`, `Builder Crew`, `Town Pet`)
1. **Town Mayor / Chief Architect (`createTownMayor3D`)**:
   - Smooth-faceted low-poly head (`SphereGeometry(0.42, 16, 12)`, `flatShading: true`), expressive eyebrows, customizable hat (`cap`, `hardhat`, `beret`, or `crown`), patterned jacket/shirt, and articulated arms that swing a hammer, wave, or carry blueprints.
2. **Builder Crew & Citizens (`createCitizenBuilder3D`)**:
   - Customizable per viewer comment role:
     - **Lead Engineer / Builder**: Yellow construction hardhat (`#FACC15`), work vest, carrying timber/steel beams or hammering.
     - **Citizen / Requester**: Casual attire or farmer hat, holding wooden request signs dynamically populated from viewer comments.
3. **Town Mascot Pet (`createLowPolyPet3D`)**:
   - Low-poly faceted bird/cat/dog mascot (`IcosahedronGeometry(0.22, 1)`) that hops along the path as a lively secondary motion detail.

---

### C. Modular 5-Stage Time-Lapse Building Assembly (`x24 TIME-LAPSE`)
Never pop a finished building in all at once! Animate construction in **5 sequential stages** using `SmoothPhysicsEngine.staggeredSpring()`:
- **Stage 1 (0–20%)**: 4 vertical corner foundation pillars drop into the ground with damped spring bounce (`stiffness: 180, damping: 20`).
- **Stage 2 (20–45%)**: Floor joists and horizontal deck planks snap into place one by one while builders hammer.
- **Stage 3 (45–70%)**: Side walls, framed windows (`#4ADE80` accent), and front entrance door assemble.
- **Stage 4 (70–90%)**: Gabled terracotta/wood roof (`#C85A28`) and porch stairs snap on.
- **Stage 5 (90–100%)**: Exterior details pop in: lantern, garden bench, fence, and the **Citizen Dedication Board**!

---

## 2. Copy-Paste Three.js Factory for `Style SIM-09` (`lowpoly-sim-factory.js`)

```javascript
export function createTownMayor3D(THREE, { hatType = 'hardhat', shirtColor = 0x2563eb } = {}) {
  const group = new THREE.Group();
  const matSkin = new THREE.MeshStandardMaterial({ color: 0xc68652, roughness: 0.65, flatShading: true });
  const matDark = new THREE.MeshStandardMaterial({ color: 0x141414, roughness: 0.8 });
  const matShirt = new THREE.MeshStandardMaterial({ color: shirtColor, roughness: 0.6, flatShading: true });
  const matPants = new THREE.MeshStandardMaterial({ color: 0xe2dfd2, roughness: 0.7, flatShading: true });

  const shadow = new THREE.Mesh(
    new THREE.CircleGeometry(0.58, 20),
    new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.28 })
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = 0.02;
  group.add(shadow);

  [-0.18, 0.18].forEach((lx) => {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.12, 0.55, 10), matPants);
    leg.position.set(lx, 0.32, 0);
    const shoe = new THREE.Mesh(new THREE.SphereGeometry(0.15, 10, 8), matDark);
    shoe.scale.set(1, 0.6, 1.35);
    shoe.position.set(lx, 0.08, 0.06);
    group.add(leg, shoe);
  });

  const torso = new THREE.Mesh(new THREE.SphereGeometry(0.52, 14, 12), matShirt);
  torso.scale.set(1.05, 1.12, 0.92);
  torso.position.set(0, 1.02, 0);
  torso.castShadow = true;
  group.add(torso);

  const leftArmPivot = new THREE.Group();
  leftArmPivot.position.set(-0.54, 1.26, 0);
  const rightArmPivot = new THREE.Group();
  rightArmPivot.position.set(0.54, 1.26, 0);
  [leftArmPivot, rightArmPivot].forEach((piv) => {
    const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.11, 0.56, 10), matShirt);
    arm.position.y = -0.24;
    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.12, 10, 10), matSkin);
    hand.position.y = -0.54;
    piv.add(arm, hand);
    group.add(piv);
  });

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.46, 14, 12), matSkin);
  head.scale.set(1.08, 0.98, 1.02);
  head.position.set(0, 1.88, 0);
  head.castShadow = true;
  group.add(head);

  [-0.15, 0.15].forEach((ex) => {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.055, 10, 10), matDark);
    eye.position.set(ex, 1.92, 0.43);
    group.add(eye);
  });

  if (hatType === 'hardhat') {
    const helm = new THREE.Mesh(
      new THREE.SphereGeometry(0.46, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.55),
      new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.35 })
    );
    helm.position.set(0, 2.12, 0);
    group.add(helm);
  } else if (hatType === 'cap') {
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.41, 0.43, 0.26, 14), matDark);
    cap.position.set(0, 2.22, 0);
    group.add(cap);
  }

  group.userData = { leftArmPivot, rightArmPivot, head };
  return group;
}
```
