// =====================================================================
// MODEL   : world_voxel_cottage
// TYPE    : world (Crisp 16x16 NearestFilter voxel cottage diorama)
// LOOK    : sunny sky aesthetic, tactile pixel-art wood/brick/grass voxels,
//           drop-in bouncy assembly, glowing amber windows & chimney smoke puffs.
// =====================================================================
export const META = { id: 'world_voxel_cottage', type: 'world' };

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makePixelTex(THREE, baseHex, altHex, accentHex, seed, mode = 'noise') {
  const cv = document.createElement('canvas');
  cv.width = 16; cv.height = 16;
  const g = cv.getContext('2d');
  const rnd = mulberry32(seed);
  for (let y = 0; y < 16; y++) {
    for (let x = 0; x < 16; x++) {
      let col = baseHex;
      if (mode === 'brick') {
        const mortar = (y % 4 === 0) || ((x + (Math.floor(y / 4) % 2) * 4) % 8 === 0);
        col = mortar ? altHex : (rnd() > 0.72 ? accentHex : baseHex);
      } else if (mode === 'wood') {
        const plank = y % 4 === 0;
        col = plank ? altHex : ((x + y) % 5 === 0 || rnd() > 0.76 ? accentHex : baseHex);
      } else if (mode === 'grass') {
        col = y < 4 ? baseHex : (y < 6 && (x % 3 === 0 || rnd() > 0.5) ? accentHex : altHex);
      } else if (mode === 'window') {
        const frame = x <= 1 || x >= 14 || y <= 1 || y >= 14 || x === 7 || y === 7;
        col = frame ? altHex : ((x > 3 && x < 12 && y > 3 && y < 12) ? accentHex : baseHex);
      } else {
        const r = rnd();
        col = r > 0.78 ? accentHex : (r < 0.25 ? altHex : baseHex);
      }
      g.fillStyle = col;
      g.fillRect(x, y, 1, 1);
    }
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.magFilter = THREE.NearestFilter;
  tex.minFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'world_voxel_cottage';

  const island = new THREE.Group();
  island.position.set(0, -0.35, 0);
  island.rotation.set(0.24, -0.62, 0);
  group.add(island);

  const mats = {
    grassTop: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#53B83F', '#429B32', '#70D157', 11) }),
    grassSide: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#53B83F', '#7A5132', '#429B32', 12, 'grass') }),
    dirt: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#7A5132', '#613E25', '#8C6240', 13) }),
    stone: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#848C94', '#6D747C', '#9BA3AB', 14) }),
    water: new THREE.MeshLambertMaterial({ color: 0x22B8EE, transparent: true, opacity: 0.85 }),
    oak: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#6D4526', '#52321A', '#855632', 15, 'wood') }),
    wall: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#EDE2CF', '#D5C5AC', '#F8F1E3', 16) }),
    brick: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#BD523E', '#D7CEC2', '#A14030', 17, 'brick') }),
    roof: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#9C3B2B', '#7B2B1E', '#B74937', 18, 'wood') }),
    leaf: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#49AC3F', '#378E2F', '#67CA5B', 19) }),
    blossom: new THREE.MeshLambertMaterial({ map: makePixelTex(THREE, '#F472B6', '#DB2777', '#FBCFE8', 20) }),
    window: new THREE.MeshStandardMaterial({
      map: makePixelTex(THREE, '#FBBF24', '#4A2E1B', '#FEF08A', 21, 'window'),
      emissive: 0xFFA726,
      emissiveIntensity: 1.25,
      roughness: 0.3,
    }),
    lantern: new THREE.MeshStandardMaterial({ color: 0xFFE082, emissive: 0xFFB300, emissiveIntensity: 1.7 }),
  };

  const grassMatArr = [
    mats.grassSide, mats.grassSide,
    mats.grassTop, mats.dirt,
    mats.grassSide, mats.grassSide,
  ];

  const S = 0.42;
  const geo = new THREE.BoxGeometry(S, S, S);
  const blocks = [];

  function addBlock(gx, gy, gz, mat, wave) {
    const m = new THREE.Mesh(geo, mat);
    const ty = gy * S;
    m.position.set(gx * S, ty, gz * S);
    island.add(m);
    blocks.push({ mesh: m, ty, delay: wave * 0.065 });
    return m;
  }

  // Stepped 7x7 base terrain (-3..3, -2..0)
  for (let x = -3; x <= 3; x++) {
    for (let z = -3; z <= 3; z++) {
      if (Math.abs(x) === 3 && Math.abs(z) === 3) continue;
      addBlock(x, -2, z, mats.stone, 0);
      addBlock(x, -1, z, mats.dirt, 1);
      const isPond = (x >= 1 && z >= 1 && !(x === 3 && z === 3));
      addBlock(x, 0, z, isPond ? mats.water : grassMatArr, 2 + (x + 3) * 0.12);
    }
  }

  // Cozy cottage footprint x in [-2..1], z in [-2..0], height y in [1..3]
  for (let y = 1; y <= 3; y++) {
    for (let x = -2; x <= 1; x++) {
      for (let z = -2; z <= 0; z++) {
        const edgeX = x === -2 || x === 1;
        const edgeZ = z === -2 || z === 0;
        if (!edgeX && !edgeZ) continue;
        const isCorner = edgeX && edgeZ;
        let mat = isCorner ? mats.oak : (y === 1 ? mats.brick : mats.wall);
        if (x === -1 && z === 0 && y <= 2) mat = mats.oak; // front door
        if ((x === 0 && z === 0 && y === 2) || (x === 1 && z === -1 && y === 2)) mat = mats.window;
        if (x === -2 && z === -1 && y === 2) mat = mats.window;
        addBlock(x, y, z, mat, 4 + y);
      }
    }
  }

  // Stepped terracotta pitched roof (y = 4..5)
  for (let z = -2; z <= 0; z++) {
    for (let x = -2; x <= 1; x++) addBlock(x, 4, z, mats.roof, 8);
  }
  for (let x = -2; x <= 1; x++) addBlock(x, 5, -1, mats.roof, 9.5);
  for (let x = -2; x <= 1; x++) addBlock(x, 4, 1, mats.roof, 8.8);

  // Brick chimney rising on left rear corner
  for (let y = 4; y <= 6; y++) addBlock(-2, y, -2, mats.brick, 9 + y * 0.6);

  // Miniature voxel tree on right-rear grass corner (2, y, -2)
  addBlock(2, 1, -2, mats.oak, 7);
  addBlock(2, 2, -2, mats.oak, 7.5);
  for (let lx = 1; lx <= 3; lx++) {
    for (let lz = -3; lz <= -1; lz++) {
      if (lx === 3 && lz === -3) continue;
      addBlock(lx, 3, lz, (lx + lz) % 2 === 0 ? mats.blossom : mats.leaf, 10);
    }
  }
  addBlock(2, 4, -2, mats.blossom, 11);

  // Porch warm lantern beside pond
  addBlock(0, 1, 1, mats.lantern, 11.5);

  // Rising voxel smoke cubes above chimney
  const smokeMat = new THREE.MeshBasicMaterial({ color: 0xF8FAFC, transparent: true, opacity: 0.78 });
  const smokes = [];
  for (let i = 0; i < 4; i++) {
    const sm = new THREE.Mesh(new THREE.BoxGeometry(S * 0.56, S * 0.56, S * 0.56), smokeMat.clone());
    island.add(sm);
    smokes.push({ mesh: sm, phase: i * 0.25 });
  }

  function update(t, localT = 1.0) {
    island.rotation.y = -0.62 + localT * 0.26 + Math.sin(t * 0.8) * 0.03;
    for (const b of blocks) {
      const u = Math.min(1, Math.max(0, (localT - b.delay) / 0.26));
      if (u <= 0) {
        b.mesh.visible = false;
        continue;
      }
      b.mesh.visible = true;
      const bounce = u < 1 ? 1 - Math.pow(1 - u, 3) : 1;
      const overshoot = u < 1 ? Math.sin(u * Math.PI) * 0.14 : 0;
      b.mesh.position.y = b.ty + (1 - bounce) * 2.2;
      const sy = 1 + overshoot * 0.22;
      const sxz = 1 - overshoot * 0.1;
      b.mesh.scale.set(u < 0.12 ? u * 8 : sxz, u < 0.12 ? u * 8 : sy, u < 0.12 ? u * 8 : sxz);
    }

    mats.window.emissiveIntensity = 1.15 + 0.35 * Math.sin(t * 4.5);

    smokes.forEach((sk, i) => {
      const p = (t * 0.65 + sk.phase) % 1;
      const show = localT > 0.75 ? Math.min(1, (localT - 0.75) * 4) : 0;
      sk.mesh.visible = show > 0.01;
      sk.mesh.position.set(
        -2 * S + Math.sin(t * 2.4 + i) * 0.08,
        (6.7 + p * 3.1) * S,
        -2 * S + p * 0.22
      );
      const sc = (0.45 + p * 0.75) * show;
      sk.mesh.scale.setScalar(sc);
      sk.mesh.rotation.set(t + i, t * 0.7, 0);
      sk.mesh.material.opacity = (1 - p) * 0.72 * show;
    });
  }

  update(0, 1.5);
  return { group, update, META };
}
