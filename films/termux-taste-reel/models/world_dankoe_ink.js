// =====================================================================
// MODEL   : world_dankoe_ink
// TYPE    : world (Dan Koe style minimal black & white branching line art)
// LOOK    : pure black ground, crisp white root dot growing into a recursive 8-level
//           binary tree, glowing white/orange crown tips + pulse ring + sparks.
// =====================================================================
export const META = { id: 'world_dankoe_ink', type: 'world' };

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'world_dankoe_ink';
  const rnd = mulberry32(5);

  // Build 8-level recursive tree segments on XY plane (root at y = -2.35)
  const DEPTH = 8;
  const segs = [];
  (function grow(x, y, ang, len, d, parent) {
    const s = { x, y, ang, len, d, parent };
    segs.push(s);
    if (d >= DEPTH - 1) return;
    const ex = x + Math.cos(ang) * len;
    const ey = y + Math.sin(ang) * len;
    for (const side of [-1, 1]) {
      const a = ang + side * (0.28 + rnd() * 0.16) + (rnd() - 0.5) * 0.08;
      grow(ex, ey, a, len * (0.73 + rnd() * 0.05), d + 1, s);
    }
  })(0, -2.35, Math.PI / 2, 1.12, 0, null);

  // Dynamic line geometry for all branches
  const linePos = new Float32Array(segs.length * 2 * 3);
  const lineGeo = new THREE.BufferGeometry();
  lineGeo.setAttribute('position', new THREE.BufferAttribute(linePos, 3));
  const lines = new THREE.LineSegments(lineGeo, new THREE.LineBasicMaterial({ color: 0xf8fafc }));
  group.add(lines);

  // Instanced tip dots
  const dotGeo = new THREE.SphereGeometry(1, 10, 8);
  const tipMesh = new THREE.InstancedMesh(dotGeo, new THREE.MeshBasicMaterial({ color: 0xffffff }), segs.length);
  tipMesh.frustumCulled = false;
  group.add(tipMesh);

  // Single orange accent crown pulse ring at the payoff
  const ringMat = new THREE.MeshBasicMaterial({ color: 0xff5a1f, transparent: true, opacity: 0.0, side: THREE.DoubleSide });
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.95, 1.04, 64), ringMat);
  ring.position.set(0, 1.15, -0.05);
  group.add(ring);

  // Root spark orb
  const rootDot = new THREE.Mesh(new THREE.SphereGeometry(0.11, 16, 12), new THREE.MeshBasicMaterial({ color: 0xffffff }));
  rootDot.position.set(0, -2.35, 0);
  group.add(rootDot);

  // Crown sparks
  const sparks = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6), new THREE.MeshBasicMaterial({ color: 0xff5a1f }), 36);
  sparks.frustumCulled = false;
  group.add(sparks);
  const sparkMeta = Array.from({ length: 36 }, () => ({ a: rnd() * Math.PI * 2, r: 0.6 + rnd() * 1.4, sp: 0.6 + rnd() * 0.8 }));

  const M = new THREE.Object3D();
  function update(t, localT = 0) {
    const STEP = 0.16, GROW = 0.22, T0 = 0.15;
    const tp = T0 + (DEPTH - 1) * STEP + GROW;
    const dt = localT - tp;
    const sway = dt > 0 ? Math.sin(dt * 3.0) * 0.045 * Math.min(1, dt * 3) : 0;

    const endpoints = new Map();
    let tipCount = 0;

    for (let i = 0; i < segs.length; i++) {
      const s = segs[i];
      const k = Math.min(1, Math.max(0, (localT - (T0 + s.d * STEP)) / GROW));
      const base = s.parent ? endpoints.get(s.parent) : [s.x, s.y];
      if (k <= 0 || !base) {
        linePos[i * 6 + 0] = linePos[i * 6 + 3] = 0;
        linePos[i * 6 + 1] = linePos[i * 6 + 4] = -10;
        linePos[i * 6 + 2] = linePos[i * 6 + 5] = 0;
        continue;
      }
      const easeK = 1 - Math.pow(1 - k, 3);
      const a = s.ang + sway * s.d * 0.35;
      const ex = base[0] + Math.cos(a) * s.len * easeK;
      const ey = base[1] + Math.sin(a) * s.len * easeK;
      endpoints.set(s, [ex, ey]);

      linePos[i * 6 + 0] = base[0];
      linePos[i * 6 + 1] = base[1];
      linePos[i * 6 + 2] = 0;
      linePos[i * 6 + 3] = ex;
      linePos[i * 6 + 4] = ey;
      linePos[i * 6 + 5] = 0;

      if (k < 1 || s.d === DEPTH - 1) {
        let rad = Math.max(0.022, 0.085 * Math.pow(0.75, s.d));
        if (dt > 0) rad *= 1.0 + 0.9 * Math.exp(-dt * 4.0) * Math.min(1, dt * 10);
        M.position.set(ex, ey, 0.02);
        M.scale.setScalar(rad);
        M.updateMatrix();
        tipMesh.setMatrixAt(tipCount++, M.matrix);
      }
    }
    lineGeo.attributes.position.needsUpdate = true;
    tipMesh.count = tipCount;
    tipMesh.instanceMatrix.needsUpdate = true;

    rootDot.scale.setScalar(Math.min(1, localT / 0.14));

    if (dt > 0) {
      const p = Math.min(1, dt / 0.9);
      ring.scale.setScalar(0.3 + p * 2.2);
      ringMat.opacity = Math.max(0, 1 - p) * 0.9;
      sparks.visible = true;
      for (let i = 0; i < sparkMeta.length; i++) {
        const sp = sparkMeta[i];
        const r = sp.r * (0.4 + p * sp.sp);
        M.position.set(Math.cos(sp.a) * r, 1.0 + Math.sin(sp.a) * r * 0.8 + p * 0.4, 0.04);
        M.scale.setScalar(0.032 * Math.max(0, 1 - p));
        M.updateMatrix();
        sparks.setMatrixAt(i, M.matrix);
      }
      sparks.instanceMatrix.needsUpdate = true;
    } else {
      ringMat.opacity = 0;
      sparks.visible = false;
    }
  }

  update(0, 1.6);
  return { group, update, META };
}
