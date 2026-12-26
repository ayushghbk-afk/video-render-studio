// =====================================================================
// MODEL   : world_lowpoly_retro
// TYPE    : world (PS1 / 32-bit retro low-poly night train platform)
// LOOK    : vertex-snapped low-poly geometry, 4x4 Bayer ordered dithering,
//           amber streetlamp cone, red-and-cream retro tram gliding in through snow.
// =====================================================================
export const META = { id: 'world_lowpoly_retro', type: 'world' };

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function applyPS1Style(mat, snapX = 108.0, snapY = 192.0) {
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uSnap = { value: [snapX, snapY] };
    shader.vertexShader = 'uniform vec2 uSnap;\n' + shader.vertexShader;
    shader.vertexShader = shader.vertexShader.replace(
      '#include <project_vertex>',
      `
      vec4 mvPosition = vec4( transformed, 1.0 );
      #ifdef USE_INSTANCING
        mvPosition = instanceMatrix * mvPosition;
      #endif
      mvPosition = modelViewMatrix * mvPosition;
      gl_Position = projectionMatrix * mvPosition;
      vec4 ps1 = gl_Position;
      float wSafe = max(abs(ps1.w), 0.0001);
      ps1.xyz = ps1.xyz / wSafe;
      ps1.x = floor(uSnap.x * ps1.x + 0.5) / uSnap.x;
      ps1.y = floor(uSnap.y * ps1.y + 0.5) / uSnap.y;
      ps1.xyz *= wSafe;
      gl_Position = ps1;
      `
    );
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <dithering_fragment>',
      `
      #include <dithering_fragment>
      vec2 fc = mod(floor(gl_FragCoord.xy / 2.0), 4.0);
      int idx = int(fc.x) + int(fc.y) * 4;
      float bayer = 0.0;
      if (idx == 0) bayer = 0.0; else if (idx == 1) bayer = 8.0; else if (idx == 2) bayer = 2.0; else if (idx == 3) bayer = 10.0;
      else if (idx == 4) bayer = 12.0; else if (idx == 5) bayer = 4.0; else if (idx == 6) bayer = 14.0; else if (idx == 7) bayer = 6.0;
      else if (idx == 8) bayer = 3.0; else if (idx == 9) bayer = 11.0; else if (idx == 10) bayer = 1.0; else if (idx == 11) bayer = 9.0;
      else if (idx == 12) bayer = 15.0; else if (idx == 13) bayer = 7.0; else if (idx == 14) bayer = 13.0; else bayer = 5.0;
      float d = (bayer / 16.0 - 0.5) * 0.065;
      gl_FragColor.rgb = floor(clamp(gl_FragColor.rgb + d, 0.0, 1.0) * 18.0 + 0.5) / 18.0;
      `
    );
  };
  return mat;
}

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'world_lowpoly_retro';

  const stage = new THREE.Group();
  stage.rotation.set(0.18, -0.45, 0);
  stage.position.set(0, -0.55, 0);
  group.add(stage);

  const mPlatform = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0x263847, flatShading: true }));
  const mSafety = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0xEAB308, flatShading: true }));
  const mRail = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0x6B7C8D, flatShading: true }));
  const mSleeper = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0x3D2B1F, flatShading: true }));
  const mSnowCap = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0xC8DCE8, flatShading: true }));
  const mTramRed = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0xD1493A, flatShading: true }));
  const mTramCream = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0xEFE6D5, flatShading: true }));
  const mTramWin = new THREE.MeshBasicMaterial({ color: 0xFFE38C });
  const mLampPost = applyPS1Style(new THREE.MeshLambertMaterial({ color: 0x16222B, flatShading: true }));

  // Snow-dusted elevated station platform (back side z = -0.95)
  const plat = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.6, 1.9), mPlatform);
  plat.position.set(0, -0.55, -0.95);
  stage.add(plat);

  const snowDeck = new THREE.Mesh(new THREE.BoxGeometry(5.55, 0.08, 1.65), mSnowCap);
  snowDeck.position.set(0, -0.22, -1.05);
  stage.add(snowDeck);

  const safetyEdge = new THREE.Mesh(new THREE.BoxGeometry(5.62, 0.06, 0.16), mSafety);
  safetyEdge.position.set(0, -0.23, -0.06);
  stage.add(safetyEdge);

  // Waiting shelter awning on platform
  const shelterRoof = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.1, 0.9), mTramRed);
  shelterRoof.position.set(-0.9, 1.15, -1.15);
  shelterRoof.rotation.x = 0.08;
  stage.add(shelterRoof);
  for (const px of [-1.75, -0.05]) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1.4, 0.1), mLampPost);
    post.position.set(px, 0.45, -1.25);
    stage.add(post);
  }
  const bench = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.12, 0.35), mSleeper);
  bench.position.set(-0.9, 0.04, -1.18);
  stage.add(bench);

  // Gravel track bed + wooden sleepers + twin steel rails (z = +0.72)
  const trackBed = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.25, 1.5), applyPS1Style(new THREE.MeshLambertMaterial({ color: 0x15202B, flatShading: true })));
  trackBed.position.set(0, -0.78, 0.72);
  stage.add(trackBed);

  for (let i = -9; i <= 9; i++) {
    const sl = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.07, 1.05), mSleeper);
    sl.position.set(i * 0.34, -0.63, 0.72);
    stage.add(sl);
  }
  for (const rz of [0.35, 1.09]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.07, 0.06), mRail);
    rail.position.set(0, -0.57, rz);
    stage.add(rail);
  }

  // Retro streetlamp casting a warm volumetric light cone
  const lampGroup = new THREE.Group();
  lampGroup.position.set(1.25, -0.2, -0.55);
  stage.add(lampGroup);
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.065, 2.35, 6), mLampPost);
  pole.position.y = 1.15;
  lampGroup.add(pole);
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.06, 0.06), mLampPost);
  arm.position.set(-0.18, 2.28, 0.12);
  lampGroup.add(arm);
  const bulb = new THREE.Mesh(new THREE.OctahedronGeometry(0.14, 0), new THREE.MeshBasicMaterial({ color: 0xFFD166 }));
  bulb.position.set(-0.32, 2.16, 0.18);
  lampGroup.add(bulb);
  const lightCone = new THREE.Mesh(
    new THREE.ConeGeometry(1.15, 2.35, 10, 1, true),
    new THREE.MeshBasicMaterial({ color: 0xFFB74D, transparent: true, opacity: 0.17, side: THREE.DoubleSide, depthWrite: false })
  );
  lightCone.position.set(-0.32, 1.0, 0.18);
  lampGroup.add(lightCone);

  // Retro commuter tram car
  const tram = new THREE.Group();
  tram.position.set(0, -0.54, 0.72);
  stage.add(tram);

  const lowerBody = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.68, 1.08), mTramRed);
  lowerBody.position.y = 0.56;
  tram.add(lowerBody);

  const upperBody = new THREE.Mesh(new THREE.BoxGeometry(3.12, 0.56, 1.04), mTramCream);
  upperBody.position.y = 1.16;
  tram.add(upperBody);

  const roof = new THREE.Mesh(new THREE.BoxGeometry(2.96, 0.14, 0.94), mSnowCap);
  roof.position.y = 1.5;
  tram.add(roof);

  for (let wx = -1.1; wx <= 1.11; wx += 0.55) {
    const win = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.34, 1.07), mTramWin);
    win.position.set(wx, 1.14, 0);
    tram.add(win);
  }
  const frontWin = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.38, 0.76), mTramWin);
  frontWin.position.set(-1.56, 1.14, 0);
  tram.add(frontWin);

  const headlight = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.08, 6), new THREE.MeshBasicMaterial({ color: 0xFFF3B0 }));
  headlight.rotation.z = Math.PI / 2;
  headlight.position.set(-1.61, 0.52, 0);
  tram.add(headlight);

  const beamCone = new THREE.Mesh(
    new THREE.ConeGeometry(0.65, 2.1, 8, 1, true),
    new THREE.MeshBasicMaterial({ color: 0xFFF3B0, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide })
  );
  beamCone.rotation.z = -Math.PI / 2;
  beamCone.position.set(-2.65, 0.45, 0);
  tram.add(beamCone);

  const p1 = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.42, 0.05), mLampPost);
  p1.position.set(0.45, 1.72, 0); p1.rotation.z = 0.55; tram.add(p1);
  const p2 = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.42, 0.05), mLampPost);
  p2.position.set(0.75, 1.72, 0); p2.rotation.z = -0.55; tram.add(p2);

  for (const bx of [-0.95, 0.95]) {
    const bog = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.22, 0.88), mLampPost);
    bog.position.set(bx, 0.16, 0);
    tram.add(bog);
  }

  // Deterministic falling low-poly snow particles
  const rnd = mulberry32(42);
  const snowCount = 96;
  const snowMesh = new THREE.InstancedMesh(
    new THREE.TetrahedronGeometry(0.055, 0),
    new THREE.MeshBasicMaterial({ color: 0xE2F1FA }),
    snowCount
  );
  const snowData = Array.from({ length: snowCount }, () => ({
    x: (rnd() - 0.5) * 6.5,
    y0: rnd() * 4.5,
    z: (rnd() - 0.5) * 4.2,
    sp: 0.85 + rnd() * 0.9,
    sway: rnd() * Math.PI * 2,
  }));
  stage.add(snowMesh);

  const M = new THREE.Object3D();

  function update(t, localT = 1.0) {
    const u = Math.min(1, Math.max(0, localT / 1.45));
    const ease = 1 - Math.pow(1 - u, 3);
    tram.position.x = 2.95 + (-3.2) * ease;
    tram.position.z = 0.72 + Math.sin(t * 26.0) * 0.004 * (1 - u);

    stage.rotation.y = -0.45 + localT * 0.18;
    lightCone.material.opacity = 0.15 + 0.04 * Math.sin(t * 9.0);

    for (let i = 0; i < snowCount; i++) {
      const s = snowData[i];
      const y = 3.1 - ((s.y0 + t * s.sp) % 4.4);
      M.position.set(s.x + Math.sin(t * 2.1 + s.sway) * 0.18, y, s.z);
      M.rotation.set(t + i, t * 1.4, 0);
      M.scale.setScalar(0.85 + 0.25 * Math.sin(i));
      M.updateMatrix();
      snowMesh.setMatrixAt(i, M.matrix);
    }
    snowMesh.instanceMatrix.needsUpdate = true;
  }

  update(0, 1.3);
  return { group, update, META };
}
