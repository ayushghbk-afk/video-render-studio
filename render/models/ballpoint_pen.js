/**
 * Reusable 3D Ballpoint Pen Assembly (Seven PBR Sub-Assemblies)
 * Exports createBallpointPen(THREE) -> { root, parts, anchors, materials, update }
 *
 * Local pen axis: +Y (top click button) -> -Y (tungsten-carbide ball tip)
 * Total assembled length: ~9.2 units (centered around y = 0)
 */
export function createBallpointPen(THREE) {
  const root = new THREE.Group();
  root.name = "BallpointPen";

  // --- Shared PBR Material Palette (High Contrast Tactile Engineering) ---
  const matGraphite = new THREE.MeshStandardMaterial({
    color: 0x2a3140, roughness: 0.42, metalness: 0.45,
  });
  const matCoral = new THREE.MeshStandardMaterial({
    color: 0xf06d4f, roughness: 0.36, metalness: 0.12,
    emissive: 0x3b1208, emissiveIntensity: 0.25,
  });
  const matChrome = new THREE.MeshStandardMaterial({
    color: 0xe6ecf5, roughness: 0.14, metalness: 0.96,
  });
  const matSpringSteel = new THREE.MeshStandardMaterial({
    color: 0xb9c5d6, roughness: 0.26, metalness: 0.9,
  });
  const matBarrel = new THREE.MeshPhysicalMaterial({
    color: 0x8ea4c4, roughness: 0.14, metalness: 0.05,
    transparent: true, opacity: 0.36, clearcoat: 1.0, clearcoatRoughness: 0.08,
    depthWrite: false, side: THREE.DoubleSide,
  });
  const matGrip = new THREE.MeshStandardMaterial({
    color: 0x1c222e, roughness: 0.84, metalness: 0.06,
  });
  const matTube = new THREE.MeshPhysicalMaterial({
    color: 0xdbe7f5, roughness: 0.18, metalness: 0.0,
    transparent: true, opacity: 0.42, depthWrite: false,
  });
  const matInk = new THREE.MeshPhysicalMaterial({
    color: 0x1557ff, roughness: 0.12, metalness: 0.08,
    emissive: 0x072688, emissiveIntensity: 0.55, clearcoat: 1.0,
  });
  const matFollower = new THREE.MeshStandardMaterial({
    color: 0xf5b841, roughness: 0.38, metalness: 0.05,
    emissive: 0x4a2f00, emissiveIntensity: 0.22,
  });
  const matBrass = new THREE.MeshStandardMaterial({
    color: 0xd9a64c, roughness: 0.24, metalness: 0.92,
  });
  const matTungsten = new THREE.MeshStandardMaterial({
    color: 0xf4f7fc, roughness: 0.08, metalness: 1.0,
  });
  const matCamTeeth = new THREE.MeshStandardMaterial({
    color: 0xdde5f0, roughness: 0.32, metalness: 0.65,
  });
  const matAir = new THREE.MeshBasicMaterial({
    color: 0xffb84d, transparent: true, opacity: 0.92,
  });

  const edgeMat = new THREE.LineBasicMaterial({ color: 0x0c121e, transparent: true, opacity: 0.42 });
  function addEdges(mesh, threshold = 28) {
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, threshold), edgeMat));
    return mesh;
  }

  // --- 01: CLICK BUTTON & THRUST PLUNGER ---
  const plunger = new THREE.Group();
  plunger.name = "01_ClickButtonPlunger";
  const btnCap = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.31, 0.72, 28), matGraphite);
  btnCap.position.y = 0.38;
  btnCap.castShadow = true;
  const btnDome = new THREE.Mesh(new THREE.SphereGeometry(0.28, 28, 16, 0, Math.PI * 2, 0, Math.PI * 0.5), matGraphite);
  btnDome.position.y = 0.74;
  btnDome.scale.set(1, 0.42, 1);
  const btnRing = new THREE.Mesh(new THREE.TorusGeometry(0.305, 0.045, 12, 32), matCoral);
  btnRing.rotation.x = Math.PI / 2;
  btnRing.position.y = 0.2;
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.7, 20), matGraphite);
  stem.position.y = -0.3;
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2;
    const tooth = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.28, 0.11), matCoral);
    tooth.position.set(Math.cos(a) * 0.21, -0.58, Math.sin(a) * 0.21);
    tooth.rotation.y = a;
    tooth.rotation.z = 0.35;
    plunger.add(tooth);
  }
  plunger.add(addEdges(btnCap), btnDome, btnRing, stem);
  plunger.userData.baseY = 3.9;
  plunger.userData.explodeY = 5.05;

  // --- 02: RATCHET CAM MECHANISM ---
  const cam = new THREE.Group();
  cam.name = "02_RatchetCam";
  const camBody = new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.29, 0.92, 24), matCamTeeth);
  camBody.castShadow = true;
  cam.add(addEdges(camBody));
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    const fin = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.55, 0.12), i % 2 === 0 ? matCoral : matChrome);
    fin.position.set(Math.cos(a) * 0.31, 0.14, Math.sin(a) * 0.31);
    fin.rotation.y = -a;
    fin.rotation.x = 0.22;
    cam.add(fin);
  }
  const camCollar = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.04, 10, 28), matCoral);
  camCollar.rotation.x = Math.PI / 2;
  camCollar.position.y = -0.35;
  cam.add(camCollar);
  cam.userData.baseY = 2.75;
  cam.userData.explodeY = 3.4;

  // --- 03: TRANSLUCENT BARREL, CLIP, GRIP & AIR VENT ---
  const barrel = new THREE.Group();
  barrel.name = "03_OuterBarrel";
  const shell = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.44, 5.4, 32, 1, true), matBarrel);
  barrel.add(shell);
  for (let i = 0; i < 3; i++) {
    const a = (i * Math.PI * 2) / 3;
    const rib = new THREE.Mesh(new THREE.BoxGeometry(0.03, 5.38, 0.03), matChrome);
    rib.position.set(Math.cos(a) * 0.46, 0, Math.sin(a) * 0.46);
    barrel.add(rib);
  }
  const ringTop = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.04, 10, 32), matChrome);
  ringTop.rotation.x = Math.PI / 2;
  ringTop.position.y = 2.68;
  const ringBot = new THREE.Mesh(new THREE.TorusGeometry(0.44, 0.045, 10, 32), matChrome);
  ringBot.rotation.x = Math.PI / 2;
  ringBot.position.y = -2.68;
  barrel.add(ringTop, ringBot);
  const clipStem = new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.35, 0.07), matChrome);
  clipStem.position.set(0.58, 1.38, 0);
  clipStem.castShadow = true;
  const clipBridge = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.14, 0.14), matChrome);
  clipBridge.position.set(0.50, 2.48, 0);
  const clipBall = new THREE.Mesh(new THREE.SphereGeometry(0.095, 14, 14), matChrome);
  clipBall.position.set(0.58, 0.2, 0);
  barrel.add(clipStem, clipBridge, clipBall);
  const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.46, 1.65, 32), matGrip);
  grip.position.y = -1.78;
  grip.castShadow = true;
  barrel.add(grip);
  for (let i = 0; i < 6; i++) {
    const gr = new THREE.Mesh(new THREE.TorusGeometry(0.49, 0.022, 8, 32), matGraphite);
    gr.rotation.x = Math.PI / 2;
    gr.position.y = -1.16 - i * 0.24;
    barrel.add(gr);
  }
  // Tiny side air vent hole collar
  const ventCollar = new THREE.Mesh(new THREE.TorusGeometry(0.115, 0.032, 12, 24), matFollower);
  ventCollar.position.set(0, 0.65, 0.475);
  const ventHole = new THREE.Mesh(new THREE.CircleGeometry(0.092, 20), new THREE.MeshBasicMaterial({ color: 0x05070c }));
  ventHole.position.set(0, 0.65, 0.486);
  barrel.add(ventCollar, ventHole);
  barrel.userData.baseY = 0.55;
  barrel.userData.explodeY = 1.15;

  // --- 04: INK RESERVOIR TUBE, COBALT INK & FOLLOWER PLUG ---
  const inkTube = new THREE.Group();
  inkTube.name = "04_InkReservoir";
  const polyTube = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.19, 4.3, 24), matTube);
  const inkCol = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.145, 3.15, 20), matInk);
  inkCol.position.y = -0.5;
  const follower = new THREE.Mesh(new THREE.CylinderGeometry(0.165, 0.165, 0.36, 20), matFollower);
  follower.position.y = 1.24;
  inkTube.add(polyTube, inkCol, follower);
  inkTube.userData.baseY = -0.25;
  inkTube.userData.explodeY = -0.8;

  // --- 05: HELICAL RETURN SPRING ---
  class HelixCurve extends THREE.Curve {
    constructor(r, height, turns) {
      super();
      this.r = r; this.h = height; this.turns = turns;
    }
    getPoint(t) {
      const a = t * Math.PI * 2 * this.turns;
      return new THREE.Vector3(Math.cos(a) * this.r, (t - 0.5) * this.h, Math.sin(a) * this.r);
    }
  }
  const spring = new THREE.Group();
  spring.name = "05_ReturnSpring";
  const springMesh = new THREE.Mesh(
    new THREE.TubeGeometry(new HelixCurve(0.26, 1.55, 8.5), 140, 0.036, 10, false),
    matSpringSteel
  );
  springMesh.castShadow = true;
  spring.add(springMesh);
  spring.userData.baseY = -2.05;
  spring.userData.explodeY = -2.75;

  // --- 06: MACHINED BRASS TIP CONE & SOCKET ---
  const tipCone = new THREE.Group();
  tipCone.name = "06_BrassTipCone";
  const profile = [
    new THREE.Vector2(0.11, -1.05),
    new THREE.Vector2(0.16, -0.78),
    new THREE.Vector2(0.21, -0.45),
    new THREE.Vector2(0.41, 0.25),
    new THREE.Vector2(0.44, 0.42),
    new THREE.Vector2(0.36, 0.42),
    new THREE.Vector2(0.33, 0.24),
    new THREE.Vector2(0.15, -0.52),
    new THREE.Vector2(0.088, -0.98),
  ];
  const brassLathe = new THREE.Mesh(new THREE.LatheGeometry(profile, 36), matBrass);
  brassLathe.castShadow = true;
  const crimpCollar = new THREE.Mesh(new THREE.TorusGeometry(0.118, 0.025, 10, 28), matBrass);
  crimpCollar.rotation.x = Math.PI / 2;
  crimpCollar.position.y = -1.04;
  const inkFilm = new THREE.Mesh(new THREE.TorusGeometry(0.104, 0.026, 12, 24), matInk);
  inkFilm.rotation.x = Math.PI / 2;
  inkFilm.position.y = -1.06;
  tipCone.add(brassLathe, crimpCollar, inkFilm);
  tipCone.userData.baseY = -2.55;
  tipCone.userData.explodeY = -3.92;

  // --- 07: TUNGSTEN CARBIDE MICRO-BALL ---
  const ball = new THREE.Group();
  ball.name = "07_TungstenBall";
  const ballSphere = new THREE.Mesh(new THREE.SphereGeometry(0.135, 32, 32), matTungsten);
  ballSphere.castShadow = true;
  const ballStripe = new THREE.Mesh(
    new THREE.TorusGeometry(0.136, 0.012, 8, 32),
    new THREE.MeshBasicMaterial({ color: 0x1557ff })
  );
  const ballStripe2 = new THREE.Mesh(
    new THREE.TorusGeometry(0.136, 0.01, 8, 32),
    new THREE.MeshBasicMaterial({ color: 0x4b93ff })
  );
  ballStripe2.rotation.y = Math.PI / 2;
  ball.add(ballSphere, ballStripe, ballStripe2);
  ball.userData.baseY = -3.65;
  ball.userData.explodeY = -4.95;

  // --- Animated Airflow Arrows (shown during Air Vent beat) ---
  const airArrows = new THREE.Group();
  airArrows.name = "AirflowArrows";
  const arrowItems = [];
  for (let i = 0; i < 4; i++) {
    const a = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.44, 10), matAir);
    const head = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.22, 12), matAir);
    head.position.y = 0.30;
    a.add(shaft, head);
    airArrows.add(a);
    arrowItems.push(a);
  }
  airArrows.visible = false;

  const parts = [plunger, cam, barrel, inkTube, spring, tipCone, ball];
  parts.forEach((p) => {
    p.position.y = p.userData.baseY;
    root.add(p);
  });
  root.add(airArrows);

  const anchors = [
    { id: "01", name: "CLICK PLUNGER", note: "4 angled thrust teeth", part: plunger, offset: [0.34, 0.42, 0] },
    { id: "02", name: "RATCHET CAM", note: "turns 45° per press", part: cam, offset: [0.38, 0.05, 0] },
    { id: "03", name: "OUTER BARREL", note: "clear shell + air vent", part: barrel, offset: [0.56, 0.65, 0.2] },
    { id: "04", name: "INK RESERVOIR", note: "cobalt ink + oil plug", part: inkTube, offset: [0.24, 0.2, 0] },
    { id: "05", name: "RETURN SPRING", note: "steel coil · 8.5 turns", part: spring, offset: [0.32, 0.0, 0] },
    { id: "06", name: "BRASS SOCKET", note: "machined crimp seat", part: tipCone, offset: [0.42, -0.15, 0] },
    { id: "07", name: "TUNGSTEN BALL", note: "0.7 mm rolling seal", part: ball, offset: [0.2, 0.0, 0] },
  ];

  function update({ explode = 0, clickPress = 0, camAngle = 0, extendTip = 0, ballRoll = 0, showAir = false, airPhase = 0 }) {
    const extOffset = -extendTip * 0.14;
    for (const p of parts) {
      let y = p.userData.baseY + (p.userData.explodeY - p.userData.baseY) * explode;
      if (p === plunger) y -= clickPress * 0.48;
      if (p === cam) y -= clickPress * 0.34 + extendTip * 0.12;
      if (p === inkTube) y += extOffset;
      if (p === spring) {
        const comp = 1.0 - (clickPress * 0.32 + extendTip * 0.12) * (1.0 - explode);
        springMesh.scale.y = Math.max(0.5, comp);
        y += extOffset * 0.3;
      }
      // Keep brass tip cone and tungsten ball seated together cleanly (no floating gap!)
      if (p === tipCone) y += extOffset * 0.45 * (1.0 - explode);
      if (p === ball) y += extOffset * 0.45 * (1.0 - explode);
      p.position.y = y;
    }

    cam.rotation.y = camAngle;
    ball.rotation.x = ballRoll;
    ball.rotation.z = ballRoll * 0.28;
    inkFilm.scale.setScalar(1.0 + Math.sin(ballRoll * 2.0) * 0.06);

    airArrows.visible = showAir;
    if (showAir) {
      arrowItems.forEach((ar, idx) => {
        const phase = (airPhase + idx * 0.25) % 1;
        if (idx < 2) {
          ar.position.set(0, 1.2, 1.65 - phase * 1.22);
          ar.rotation.set(-Math.PI / 2, 0, 0);
        } else {
          ar.position.set(idx === 2 ? -0.35 : 0.35, 2.0 - phase * 1.35, 0.28);
          ar.rotation.set(Math.PI, 0, 0);
        }
      });
    }
  }

  return { root, parts, anchors, materials: { matBarrel, matInk, matBrass, matCoral, matFollower }, update };
}
