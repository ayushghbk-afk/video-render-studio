/**
 * Modular Historical India World Landmarks & Atmospheric Rig
 * Strictly reconciled by design-critic:
 *   - Forward monotonic X corridor [-24, +48]
 *   - Zero-VRAM Mirror Indus Rampart clone at X=+34.0 (exact ΔX=+48.0m seam loop!)
 *   - Peak heights strictly <= 6.68m (clear of caption zone y=295-560px!)
 *   - Max 2,800 particles (1,500 lamps + 650 dust + 650 stars), circular radial sprites!
 *   - Zero EffectComposer / zero MeshPhysicalMaterial clearcoat (fast SwiftShader CI!)
 */
import { clamp01, lerp, smoothstep, smootherstep, pulse, LOOP_OMEGA } from "./india_core.js";

function buildIndusRampart(THREE, brickMat, sealMat, stoneDarkMat) {
  const g = new THREE.Group();
  g.name = "IndusRampart";

  // Main burnt-brick terrace wall (top ~1.85m where hero stands at seam)
  const wall = new THREE.Mesh(new THREE.BoxGeometry(11.6, 2.2, 2.8), brickMat);
  wall.position.set(0, 0.75, -3.4);
  wall.castShadow = true;
  wall.receiveShadow = true;
  g.add(wall);

  // Subtle stepped Great Bath / drainage terrace below wall
  const drain = new THREE.Mesh(new THREE.BoxGeometry(12.4, 0.65, 5.2), stoneDarkMat);
  drain.position.set(0, -0.35, -1.6);
  drain.receiveShadow = true;
  g.add(drain);

  // Merlons along back edge
  for (let i = -5; i <= 5; i++) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.62, 0.38), brickMat);
    m.position.set(i * 1.02, 2.02, -4.55);
    m.castShadow = true;
    g.add(m);
  }

  // Harappan terracotta seal plinth
  const plinth = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.7, 0.75), stoneDarkMat);
  plinth.position.set(1.35, 2.2, -3.2);
  const seal = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.54, 0.14), sealMat);
  seal.position.set(1.35, 2.82, -3.2);
  seal.rotation.y = -0.22;
  g.add(plinth, seal);

  return g;
}

export function buildWorld(THREE, texPack, rng) {
  const group = new THREE.Group();
  group.name = "IndiaWorld";

  const stoneMat = new THREE.MeshStandardMaterial({ color: 0x262f4a, roughness: 0.85, metalness: 0.08 });
  const stoneDarkMat = new THREE.MeshStandardMaterial({ color: 0x181f33, roughness: 0.92, metalness: 0.04 });
  const marbleMat = new THREE.MeshStandardMaterial({ color: 0x8b98b8, roughness: 0.42, metalness: 0.12 });
  const sandstoneMat = new THREE.MeshStandardMaterial({ color: 0x9c7250, roughness: 0.46, metalness: 0.08 });
  const goldMat = new THREE.MeshStandardMaterial({
    color: 0xf5c824, roughness: 0.28, metalness: 0.88, emissive: 0xa66e0a, emissiveIntensity: 0.45,
  });
  const brickMat = new THREE.MeshStandardMaterial({
    map: texPack.brickAlbedo, bumpMap: texPack.brickBump, bumpScale: 0.14, roughness: 0.9, metalness: 0.0,
  });
  const sealMat = new THREE.MeshStandardMaterial({
    map: texPack.sealAlbedo, roughness: 0.82, emissive: 0x3b1b0a, emissiveIntensity: 0.3,
  });
  const woodDarkMat = new THREE.MeshStandardMaterial({ color: 0x201918, roughness: 0.88, metalness: 0.06 });
  const sailDarkMat = new THREE.MeshStandardMaterial({ color: 0x7a8599, roughness: 0.84, side: THREE.DoubleSide });
  const crimsonMat = new THREE.MeshStandardMaterial({
    color: 0xc81e1e, roughness: 0.68, emissive: 0x5c0909, emissiveIntensity: 0.32, side: THREE.DoubleSide,
  });

  // --- SKY DOME (attached to camera X for zero parallax drift!) ---
  const skyUniforms = {
    uZenith: { value: new THREE.Color(0x070b1e) },
    uHorizon: { value: new THREE.Color(0x1b2852) },
  };
  const skyDome = new THREE.Mesh(
    new THREE.SphereGeometry(120, 24, 14),
    new THREE.ShaderMaterial({
      uniforms: skyUniforms,
      side: THREE.BackSide,
      depthWrite: false,
      vertexShader: `
        varying vec3 vDir;
        void main() {
          vDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: `
        uniform vec3 uZenith, uHorizon;
        varying vec3 vDir;
        void main() {
          float h = clamp(vDir.y * 1.65 + 0.12, 0.0, 1.0);
          gl_FragColor = vec4(mix(uHorizon, uZenith, smoothstep(0.0, 1.0, h)), 1.0);
        }`,
    })
  );
  group.add(skyDome);

  // --- CELESTIAL (Moon & Dawn Sun — clamped safely BELOW caption band y>=610px!) ---
  const celestial = new THREE.Group();
  const moonMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(3.6, 3.6),
    new THREE.MeshBasicMaterial({ map: texPack.crescentMoon, transparent: true, depthWrite: false, fog: false })
  );
  moonMesh.position.set(2.8, 5.2, -32.0);
  const dawnHalo = new THREE.Mesh(
    new THREE.PlaneGeometry(24, 14),
    new THREE.MeshBasicMaterial({
      map: texPack.haloGlow, color: 0xffb347, transparent: true, opacity: 0.0,
      blending: THREE.AdditiveBlending, depthWrite: false, fog: false,
    })
  );
  dawnHalo.position.set(0, 1.2, -36.0);
  celestial.add(moonMesh, dawnHalo);
  group.add(celestial);

  // --- GROUND & 4-TILE PERIODIC RIVER SHADER (exact wrap every 12m over 48m!) ---
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(140, 64),
    new THREE.MeshStandardMaterial({ color: 0x0b1020, roughness: 0.94, metalness: 0.04 })
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(10, -0.42, -16);
  ground.receiveShadow = true;
  group.add(ground);

  const riverUniforms = {
    uTime: { value: 0 },
    uDry: { value: 0 },
  };
  const river = new THREE.Mesh(
    new THREE.PlaneGeometry(120, 14, 48, 6),
    new THREE.ShaderMaterial({
      uniforms: riverUniforms,
      transparent: true,
      depthWrite: false,
      vertexShader: `
        uniform float uTime, uDry;
        varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          float w = sin(6.283185 * (wp.x / 12.0) + uTime * 2.0) * 0.045 * (1.0 - uDry);
          wp.y += w;
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }`,
      fragmentShader: `
        uniform float uTime, uDry;
        varying vec3 vWorldPos;
        void main() {
          float tx = fract(vWorldPos.x / 12.0);
          float rip = 0.5 + 0.5 * sin(tx * 12.56637 + uTime * 2.0 + vWorldPos.z * 1.4);
          vec3 col = mix(vec3(0.03, 0.06, 0.16), vec3(0.18, 0.24, 0.36), rip * 0.35);
          float alpha = mix(0.88, 0.08, uDry);
          gl_FragColor = vec4(col, alpha);
        }`,
    })
  );
  river.rotation.x = -Math.PI / 2;
  river.position.set(10, -0.18, -9.5);
  group.add(river);

  // --- LAYERED MOUNTAIN RIDGES (unlit silhouette ribbons) ---
  const ridgeMat = new THREE.MeshBasicMaterial({ color: 0x0f172b });
  for (let i = 0; i < 16; i++) {
    const r = new THREE.Mesh(new THREE.ConeGeometry(14 + (i % 3) * 4, 6.2 + (i % 2) * 2.2, 5), ridgeMat);
    r.position.set(-28 + i * 7.5, 2.2, -30 - (i % 2) * 4);
    r.scale.set(1.5, 1.0, 0.55);
    group.add(r);
  }

  // --- ACT I: INDUS RAMPART (X = -14.0) + ZERO-VRAM MIRROR CLONE (X = +34.0, ΔX = +48.0!) ---
  const indusA = buildIndusRampart(THREE, brickMat, sealMat, stoneDarkMat);
  indusA.position.set(-14.0, 0, 0);
  const indusMirror = indusA.clone(true);
  indusMirror.position.set(34.0, 0, 0);
  group.add(indusA, indusMirror);

  // --- ACT II: KALINGA SPEARS / BANNERS + ASHOKA PILLAR & EXACT 24-SPOKE DHARMA WHEEL (X = -7.5) ---
  const ashokaSet = new THREE.Group();
  ashokaSet.position.set(-7.5, 0, -6.0);
  const pillar = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.44, 4.1, 16), sandstoneMat);
  pillar.position.y = 2.05;
  pillar.castShadow = true;
  const capital = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.34, 0.42, 16), sandstoneMat);
  capital.position.y = 4.28;
  const wheel = new THREE.Group();
  wheel.position.set(0, 5.25, 0);
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.88, 0.065, 10, 48), goldMat);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.12, 16), goldMat);
  hub.rotation.x = Math.PI / 2;
  wheel.add(rim, hub);
  // EXACT 24 spokes (per Ashoka Chakra & design-critic dignity guardrail!)
  for (let i = 0; i < 24; i++) {
    const sp = new THREE.Mesh(new THREE.BoxGeometry(0.032, 1.72, 0.032), goldMat);
    sp.rotation.z = (i * Math.PI) / 12;
    wheel.add(sp);
  }
  const banners = [];
  for (let i = -2; i <= 2; i++) {
    if (i === 0) continue;
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 2.8, 6), woodDarkMat);
    pole.position.set(i * 1.4, 1.4, -0.8);
    const flag = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 1.25), crimsonMat);
    flag.position.set(i * 1.4 + 0.31, 2.15, -0.8);
    ashokaSet.add(pole, flag);
    banners.push({ pole, flag });
  }
  ashokaSet.add(pillar, capital, wheel);
  group.add(ashokaSet);

  // --- ACT III: GOLDEN "0" + BRASS ARMILLARY RINGS + DHOW (X = -1.0) ---
  const zeroSet = new THREE.Group();
  zeroSet.position.set(-1.0, 3.6, -8.0);
  const zeroRing = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.14, 14, 48), goldMat);
  zeroRing.scale.set(0.76, 1.08, 1.0);
  const arm1 = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.04, 8, 48), sandstoneMat);
  const arm2 = new THREE.Mesh(new THREE.TorusGeometry(2.45, 0.035, 8, 48), marbleMat);
  arm2.rotation.x = 0.65;
  const zeroHalo = new THREE.Mesh(
    new THREE.PlaneGeometry(6.8, 6.8),
    new THREE.MeshBasicMaterial({
      map: texPack.haloGlow, color: 0xffd268, transparent: true, opacity: 0.55,
      blending: THREE.AdditiveBlending, depthWrite: false,
    })
  );
  zeroHalo.position.z = -0.35;
  zeroSet.add(zeroRing, arm1, arm2, zeroHalo);
  group.add(zeroSet);

  // Graceful lateen spice dhow silhouette
  const dhow = new THREE.Group();
  dhow.position.set(0.8, -0.05, -6.5);
  const dHull = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.55, 0.9), woodDarkMat);
  const dMast = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.06, 3.2, 6), woodDarkMat);
  dMast.position.y = 1.65;
  const dSail = new THREE.Mesh(new THREE.ConeGeometry(1.35, 2.5, 3), sailDarkMat);
  dSail.position.set(0.35, 2.1, 0);
  dSail.rotation.z = -0.22;
  dhow.add(dHull, dMast, dSail);
  group.add(dhow);

  // --- ACT IV: DRAVIDIAN GRANITE GOPURAM + MUGHAL MARBLE DOME (X = +5.5, Y_top <= 6.2m!) ---
  const archSet = new THREE.Group();
  archSet.position.set(5.5, 0, -7.5);
  // Left: stepped Chola/Dravidian granite gopuram
  for (let i = 0; i < 5; i++) {
    const w = 2.6 - i * 0.42;
    const tier = new THREE.Mesh(new THREE.BoxGeometry(w, 0.88, 1.8 - i * 0.25), stoneMat);
    tier.position.set(-2.2, 0.44 + i * 0.88, 0);
    tier.castShadow = true;
    archSet.add(tier);
  }
  const kalasa = new THREE.Mesh(new THREE.ConeGeometry(0.26, 0.65, 8), goldMat);
  kalasa.position.set(-2.2, 4.72, 0);
  archSet.add(kalasa);
  // Right: balanced Mughal marble bulbous dome + twin minarets
  const plinthM = new THREE.Mesh(new THREE.BoxGeometry(3.8, 1.8, 2.4), marbleMat);
  plinthM.position.set(2.0, 0.9, 0);
  const domeM = new THREE.Mesh(new THREE.SphereGeometry(1.42, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.62), marbleMat);
  domeM.position.set(2.0, 1.75, 0);
  const finialM = new THREE.Mesh(new THREE.ConeGeometry(0.12, 0.62, 8), goldMat);
  finialM.position.set(2.0, 3.35, 0);
  for (const dx of [-1.75, 1.75]) {
    const min = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.19, 3.8, 10), marbleMat);
    min.position.set(2.0 + dx, 1.9, 0.65);
    archSet.add(min);
  }
  archSet.add(plinthM, domeM, finialM);
  group.add(archSet);

  // --- ACT V: COLONIAL FRIGATES & IRON CANNONS (X = +11.5, dignified hardware silhouette only!) ---
  const shipSet = new THREE.Group();
  shipSet.position.set(11.5, 0, -6.2);
  for (let i = 0; i < 2; i++) {
    const f = new THREE.Group();
    const hull = new THREE.Mesh(new THREE.BoxGeometry(4.2, 1.15, 1.3), woodDarkMat);
    hull.position.y = 0.4;
    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 4.9, 6), woodDarkMat);
    mast.position.set(0, 2.9, 0);
    const sail = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 2.5), sailDarkMat);
    sail.position.set(0, 3.45, 0.15);
    const cannon = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 1.1, 8), stoneDarkMat);
    cannon.rotation.z = Math.PI / 2;
    cannon.position.set(-2.1, 0.72, 0.62);
    f.add(hull, mast, sail, cannon);
    f.position.set(i * 3.8 - 1.4, 0, -i * 2.2);
    shipSet.add(f);
  }
  // Cannon muzzle flash halo
  const cannonFlash = new THREE.Mesh(
    new THREE.PlaneGeometry(2.4, 2.4),
    new THREE.MeshBasicMaterial({
      map: texPack.haloGlow, color: 0xffa040, transparent: true, opacity: 0.0,
      blending: THREE.AdditiveBlending, depthWrite: false,
    })
  );
  cannonFlash.position.set(-1.3, 0.85, 0.9);
  shipSet.add(cannonFlash);
  group.add(shipSet);

  // --- ACT VI: COLOSSAL ABSTRACT MONOLITH STORM SHADOW (X = +20.0, Z = -12.0) ---
  const shadowSet = new THREE.Group();
  shadowSet.position.set(20.0, -10.0, -12.0);
  const cloudMat = new THREE.MeshBasicMaterial({
    map: texPack.cloudBank, transparent: true, opacity: 0.0, depthWrite: false, fog: false,
  });
  const clouds = [];
  for (let i = 0; i < 6; i++) {
    const cq = new THREE.Mesh(new THREE.PlaneGeometry(11.5, 6.2), cloudMat);
    cq.position.set((i - 2.5) * 3.4, 4.2 + (i % 2) * 1.6, -1.2 - i * 0.25);
    shadowSet.add(cq);
    clouds.push(cq);
  }
  const monolithMat = new THREE.MeshBasicMaterial({ color: 0x070a14, fog: false });
  const mBody = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 8.2), monolithMat);
  mBody.position.set(0, 4.1, 0);
  const mHead = new THREE.Mesh(new THREE.CircleGeometry(1.15, 24), monolithMat);
  mHead.position.set(0, 9.1, 0);
  const mStaff = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 11.2), monolithMat);
  mStaff.position.set(2.3, 5.4, 0.1);
  const mScarf = new THREE.Mesh(new THREE.PlaneGeometry(6.8, 0.85), monolithMat);
  mScarf.position.set(3.4, 7.6, 0.1);
  mScarf.rotation.z = 0.08;
  shadowSet.add(mBody, mHead, mStaff, mScarf);
  group.add(shadowSet);

  // --- ACT VII: MARS ORBITER ARC & ORB (X = +22.0, clamped safely below caption band!) ---
  const marsSet = new THREE.Group();
  marsSet.position.set(22.0, 0, -8.0);
  const marsOrb = new THREE.Mesh(
    new THREE.SphereGeometry(0.46, 20, 16),
    new THREE.MeshStandardMaterial({ color: 0xe06a3b, roughness: 0.72, emissive: 0x6e2408, emissiveIntensity: 0.45 })
  );
  marsOrb.position.set(2.6, 4.9, -4.0);
  const arcPts = [
    new THREE.Vector3(-2.4, 0.4, 0.0),
    new THREE.Vector3(-1.2, 2.5, -1.5),
    new THREE.Vector3(0.6, 4.1, -2.8),
    new THREE.Vector3(2.6, 4.9, -4.0),
  ];
  const arcCurve = new THREE.CatmullRomCurve3(arcPts);
  const arcGeo = new THREE.TubeGeometry(arcCurve, 48, 0.055, 6, false);
  const arcUniforms = { uProg: { value: 0.0 }, uFade: { value: 1.0 } };
  const arcMesh = new THREE.Mesh(
    arcGeo,
    new THREE.ShaderMaterial({
      uniforms: arcUniforms,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      vertexShader: `
        varying vec2 vUv;
        void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `
        uniform float uProg, uFade;
        varying vec2 vUv;
        void main() {
          float vis = step(vUv.x, uProg);
          float tail = smoothstep(max(0.0, uProg - 0.8), uProg, vUv.x);
          float head = exp(-22.0 * max(0.0, uProg - vUv.x));
          gl_FragColor = vec4(vec3(1.0, 0.82, 0.36), vis * uFade * (0.4 * tail + 0.9 * head));
        }`,
    })
  );
  const orbiter = new THREE.Mesh(
    new THREE.SphereGeometry(0.14, 10, 10),
    new THREE.MeshBasicMaterial({ color: 0xfff5d0 })
  );
  marsSet.add(marsOrb, arcMesh, orbiter);
  group.add(marsSet);

  // --- PARTICLES (2,800 TOTAL — capped per design-critic, radial circular alpha sprite!) ---
  function makePoints(count, sizePx, colorHex, xSpan, yMin, yMax, zMin, zMax) {
    const pos = new Float32Array(count * 3);
    const phase = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      pos[i * 3] = -24 + rng() * xSpan;
      pos[i * 3 + 1] = yMin + rng() * (yMax - yMin);
      pos[i * 3 + 2] = zMin + rng() * (zMax - zMin);
      phase[i] = Math.floor(rng() * 6) + 1;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("aPhase", new THREE.BufferAttribute(phase, 1));
    const uni = {
      uTime: { value: 0 },
      uOpacity: { value: 0.92 },
      uSize: { value: sizePx },
      uColor: { value: new THREE.Color(colorHex) },
      uTex: { value: texPack.radialSprite },
    };
    const mat = new THREE.ShaderMaterial({
      uniforms: uni,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      vertexShader: `
        attribute float aPhase;
        uniform float uTime, uSize;
        varying float vAlpha;
        void main() {
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          gl_PointSize = clamp(uSize * (18.0 / max(1.0, -mv.z)), 2.0, uSize);
          vAlpha = 0.72 + 0.28 * sin(uTime * aPhase);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        uniform sampler2D uTex;
        uniform vec3 uColor;
        uniform float uOpacity;
        varying float vAlpha;
        void main() {
          vec4 c = texture2D(uTex, gl_PointCoord);
          if (c.a < 0.02) discard;
          gl_FragColor = vec4(uColor * c.rgb, c.a * uOpacity * vAlpha);
        }`,
    });
    return { pts: new THREE.Points(geo, mat), uni };
  }

  const lamps = makePoints(1500, 18.0, 0xffaa33, 72.0, -0.1, 0.35, -18.0, -1.5);
  const dust = makePoints(650, 12.0, 0xcad6f0, 72.0, 0.2, 10.5, -14.0, 6.0);
  const stars = makePoints(650, 6.0, 0xe8efff, 96.0, 5.5, 22.0, -34.0, -24.0);
  group.add(lamps.pts, dust.pts, stars.pts);

  return {
    group,
    skyDome,
    celestial,
    skyUniforms,
    riverUniforms,
    dawnHalo,
    moonMesh,
    ashokaSet,
    wheel,
    banners,
    zeroSet,
    zeroRing,
    arm1,
    arm2,
    dhow,
    archSet,
    shipSet,
    cannonFlash,
    shadowSet,
    cloudMat,
    marsSet,
    arcUniforms,
    arcCurve,
    orbiter,
    lamps,
    dust,
    stars,
  };
}

export function updateWorld(rig, t, camX) {
  const omegaT = LOOP_OMEGA * t;
  rig.skyDome.position.x = camX;
  rig.celestial.position.x = camX;
  rig.riverUniforms.uTime.value = omegaT;
  rig.lamps.uni.uTime.value = omegaT;
  rig.dust.uni.uTime.value = omegaT;
  rig.stars.uni.uTime.value = omegaT;

  // River dries gently during Indus Drop #1 (4.2-7.8s), returns cleanly
  rig.riverUniforms.uDry.value = pulse(4.2, 5.8, 7.6, 10.2, t);

  // Subtle lamp dimming on drops (#1: 4-8s, #2: 28-30s)
  const drop1 = pulse(4.0, 4.8, 7.8, 9.2, t);
  const drop2 = pulse(27.8, 28.4, 29.8, 30.8, t);
  rig.lamps.uni.uOpacity.value = 0.92 * (1 - 0.55 * drop1) * (1 - 0.65 * drop2);

  // Sky color script transitions (exact indigo midnight returning identically at t=54!)
  const dawnW = pulse(44.8, 46.6, 49.4, 52.8, t);
  const stormW = pulse(39.8, 41.2, 45.4, 47.4, t);
  rig.skyUniforms.uZenith.value.setRGB(
    lerp(0.027, 0.06, stormW) + dawnW * 0.03,
    lerp(0.043, 0.05, stormW) + dawnW * 0.04,
    lerp(0.118, 0.14, stormW) + dawnW * 0.03
  );
  rig.skyUniforms.uHorizon.value.setRGB(
    lerp(0.106, 0.55, stormW) + dawnW * 0.35,
    lerp(0.157, 0.24, stormW) + dawnW * 0.25,
    lerp(0.322, 0.16, stormW) + dawnW * 0.04
  );

  // Moon stays clamped clear of upper-third captions; dawn glow sits low
  rig.dawnHalo.material.opacity = dawnW * 0.92;
  rig.moonMesh.material.opacity = 1.0 - stormW * 0.85;

  // Act II: Ashoka wheel spin & crimson banners lower after 14.5s
  rig.wheel.rotation.z = omegaT * 6;
  const surrender = smoothstep(14.3, 15.6, t) * (1 - smoothstep(20.0, 22.0, t));
  rig.banners.forEach((b) => {
    b.pole.rotation.z = -surrender * 0.72;
    b.flag.rotation.z = -surrender * 0.72;
  });

  // Act III: Floating golden "0" & armillary rotation + gentle dhow glide
  rig.zeroRing.rotation.y = Math.sin(omegaT * 4) * 0.35;
  rig.arm1.rotation.z = omegaT * 3;
  rig.arm2.rotation.y = -omegaT * 4;
  rig.dhow.position.x = 0.8 + Math.sin(omegaT * 2) * 1.1;

  // Act V: Cannon flash pulse at 28.9s
  rig.cannonFlash.material.opacity = pulse(28.85, 28.9, 29.02, 29.22, t);

  // Act VI: Colossal abstract storm shadow rises behind clouds (40.1-45.6s)
  const shRise = smootherstep(40.0, 41.6, t) * (1 - smootherstep(45.2, 47.0, t));
  rig.shadowSet.position.y = lerp(-12.0, -3.2, shRise);
  rig.cloudMat.opacity = shRise * 0.88;

  // Act VII: Mars orbiter trajectory arc (46.0-51.8s)
  const arcU = clamp01((t - 45.9) / 4.2);
  rig.arcUniforms.uProg.value = arcU;
  rig.arcUniforms.uFade.value = 1.0 - smoothstep(50.2, 52.8, t);
  rig.orbiter.visible = t >= 45.9 && t <= 51.8;
  if (rig.orbiter.visible) {
    rig.arcCurve.getPointAt(arcU, rig.orbiter.position);
  }
}
