(() => {
  let stage, mesh;
  window.StudioArtwork = {
    async mount(context) {
      const {THREE, mountThreeStage} = await import('../src/authored_three.mjs');
      stage = mountThreeStage(context);
      stage.scene.background = new THREE.Color('#182127');
      mesh = new THREE.Mesh(new THREE.TorusGeometry(1.25, .28, 18, 64),
        new THREE.MeshStandardMaterial({color:'#e59b72',roughness:.38,metalness:.16}));
      stage.scene.add(mesh, new THREE.HemisphereLight('#f6edd1','#253d59',2));
      const key = new THREE.DirectionalLight('#fff0da',3);
      key.position.set(2,4,4);
      stage.scene.add(key);
      stage.camera.position.set(0,0,7.5);
    },
    paint({frame}) {
      mesh.rotation.set(.21 + frame * .013, .25 + frame * .022, -.22);
      return stage.render();
    }
  };
})();
