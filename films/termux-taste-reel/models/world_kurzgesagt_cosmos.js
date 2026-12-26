// =====================================================================
// MODEL   : world_kurzgesagt_cosmos
// TYPE    : world (Kurzgesagt-style flat-vector space showcase)
// LOOK    : deep navy-violet void #0D0930, twinkling 4-point star sparkles,
//           cel-lit vibrant planets (Saturn + rings, Earth, Jupiter, Moon), glow halos.
// =====================================================================
export const META = { id: 'world_kurzgesagt_cosmos', type: 'world' };

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeCelPlanetTex(cLight, cDark, stripes = null) {
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 512;
  const g = cv.getContext('2d');
  g.save();
  g.beginPath(); g.arc(256, 256, 240, 0, Math.PI * 2); g.clip();
  g.fillStyle = cLight; g.fillRect(0, 0, 512, 512);
  if (stripes) {
    stripes.forEach(([y, h, col]) => {
      g.fillStyle = col; g.fillRect(0, y, 512, h);
    });
  }
  // Crisp flat cel shadow crescent on the left
  g.fillStyle = cDark;
  g.beginPath(); g.arc(190, 256, 248, 0, Math.PI * 2); g.fill();
  g.fillStyle = cLight;
  g.beginPath(); g.arc(305, 246, 224, 0, Math.PI * 2); g.fill();
  g.restore();

  const tx = new THREE.CanvasTexture(cv);
  tx.colorSpace = THREE.SRGBColorSpace;
  return tx;
}

let THREE;

export function build(ThreeLib) {
  THREE = ThreeLib;
  const group = new THREE.Group();
  group.name = 'world_kurzgesagt_cosmos';
  const rnd = mulberry32(11);

  // Soft purple cosmos haze disc
  const haze = new THREE.Mesh(
    new THREE.CircleGeometry(5.5, 48),
    new THREE.MeshBasicMaterial({ color: 0x3a1f86, transparent: true, opacity: 0.28, depthWrite: false })
  );
  haze.position.z = -4.5;
  group.add(haze);

  // Twinkling star field
  const starGrp = new THREE.Group();
  const stars = [];
  for (let i = 0; i < 65; i++) {
    const s = new THREE.Mesh(
      new THREE.CircleGeometry(0.03 + rnd() * 0.05, 10),
      new THREE.MeshBasicMaterial({ color: i % 3 ? 0xd9d2ff : 0xffc93b, transparent: true, opacity: 0.8 })
    );
    s.position.set((rnd() - 0.5) * 8.5, (rnd() - 0.5) * 11, -3.5 + rnd() * 1.5);
    starGrp.add(s);
    stars.push({ s, ph: rnd() * Math.PI * 2 });
  }
  group.add(starGrp);

  // Dotted scale axis
  const pts = [new THREE.Vector3(0, -2.5, -0.5), new THREE.Vector3(0, 2.3, -0.5)];
  const axis = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x8d7dff, transparent: true, opacity: 0.45 }));
  group.add(axis);

  const makeDisc = (r, cL, cD, haloHex, stripes = null) => {
    const g = new THREE.Group();
    const glow = new THREE.Mesh(
      new THREE.CircleGeometry(r * 1.24, 36),
      new THREE.MeshBasicMaterial({ color: haloHex, transparent: true, opacity: 0.24, depthWrite: false })
    );
    glow.position.z = -0.02;
    const disc = new THREE.Mesh(
      new THREE.CircleGeometry(r, 40),
      new THREE.MeshBasicMaterial({ map: makeCelPlanetTex(cL, cD, stripes), transparent: true, toneMapped: false })
    );
    g.add(glow, disc);
    return g;
  };

  // Hero Saturn with flat-vector tilted ring
  const saturn = makeDisc(0.92, '#f7dfa6', '#b88332', 0xe9b44c, [[150, 32, '#e3b871'], [260, 40, '#f8ecc8']]);
  const sRing = new THREE.Mesh(
    new THREE.RingGeometry(1.18, 1.58, 48),
    new THREE.MeshBasicMaterial({ color: 0xffe49c, side: THREE.DoubleSide, transparent: true, opacity: 0.85, toneMapped: false })
  );
  sRing.rotation.set(1.22, 0.25, -0.2);
  saturn.add(sRing);
  saturn.position.set(0.15, 0.25, 0.4);
  group.add(saturn);

  const jupiter = makeDisc(1.12, '#f7cf9b', '#a85a38', 0xf08a4b, [[110, 42, '#e39b67'], [210, 56, '#c97c58'], [310, 34, '#f8e6c4']]);
  jupiter.position.set(-1.15, -1.35, -0.1);
  group.add(jupiter);

  const earth = makeDisc(0.56, '#3b9eff', '#184b96', 0x2f8cff, [[140, 80, '#3cf2a0'], [290, 60, '#3cf2a0']]);
  earth.position.set(-0.95, 1.75, 0.3);
  group.add(earth);

  const neptune = makeDisc(0.62, '#6d93ff', '#2a3d99', 0x4a6bff);
  neptune.position.set(1.2, -1.65, 0.2);
  group.add(neptune);

  // Bright pink/gold Kurzgesagt badge pill
  const bcv = document.createElement('canvas'); bcv.width = 420; bcv.height = 100;
  const bg = bcv.getContext('2d');
  bg.fillStyle = '#ff3d6e'; bg.beginPath(); bg.roundRect(4, 4, 412, 92, 24); bg.fill();
  bg.fillStyle = '#ffc93b'; bg.beginPath(); bg.arc(54, 50, 26, 0, Math.PI * 2); bg.fill();
  bg.fillStyle = '#2a1250'; bg.font = 'bold 34px sans-serif'; bg.textAlign = 'center'; bg.textBaseline = 'middle';
  bg.fillText('✓', 54, 52);
  bg.fillStyle = '#ffffff'; bg.font = 'bold 34px sans-serif'; bg.textAlign = 'left';
  bg.fillText('FLAT VECTOR', 98, 52);
  const badge = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(bcv), transparent: true, toneMapped: false }));
  badge.scale.set(2.35, 0.56, 1);
  badge.position.set(0.55, 1.55, 0.8);
  group.add(badge);

  const items = [
    { obj: earth, delay: 0.05, bx: -0.95, by: 1.75 },
    { obj: saturn, delay: 0.22, bx: 0.15, by: 0.25 },
    { obj: jupiter, delay: 0.38, bx: -1.15, by: -1.35 },
    { obj: neptune, delay: 0.52, bx: 1.2, by: -1.65 },
  ];

  function update(t, localT = 0) {
    stars.forEach((st) => {
      st.s.material.opacity = 0.35 + 0.6 * (0.5 + 0.5 * Math.sin(t * 4.0 + st.ph));
    });
    items.forEach(({ obj, delay, bx, by }, idx) => {
      const u = Math.min(1, Math.max(0, (localT - delay) / 0.34));
      const c1 = 1.70158, c3 = c1 + 1;
      const e = u <= 0 ? 0 : 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
      obj.scale.setScalar(Math.max(0.001, e));
      obj.position.set(bx + (1 - Math.min(1, u * 1.4)) * (idx % 2 ? 1.5 : -1.5), by + Math.sin(t * 1.8 + idx) * 0.08, obj.position.z);
    });
    const bu = Math.min(1, Math.max(0, (localT - 0.65) / 0.28));
    const be = bu <= 0 ? 0 : 1 + 2.70158 * Math.pow(bu - 1, 3) + 1.70158 * Math.pow(bu - 1, 2);
    badge.scale.set(2.35 * be, 0.56 * be, 1);
    badge.visible = false;
  }

  update(0, 1.0);
  return { group, update, META };
}
