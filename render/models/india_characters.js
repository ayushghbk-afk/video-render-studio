/**
 * Reusable VITANVERSE-style Characters Module:
 *   - Hero: faceless porcelain-white capsule stick figure + flowing saffron-gold cloth scarf (#F5C824)
 *   - Allied Crowd: 120 lightweight InstancedMesh silhouettes (unarmed surge + lanterns)
 * Zero Nova, zero cartoon faces, ZERO cumulative vertex mutations!
 * Designed by threejs-architect & patched by design-critic (exact X layout, dignity guardrails).
 */
import { clamp01, lerp, smoothstep, pulse, LOOP_OMEGA } from "./india_core.js";

function createStickFigure(THREE, bodyMat, scarfMat, scale = 1.0) {
  const root = new THREE.Group();
  root.name = "HeroStickFigure";

  const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.76, 4, 8), bodyMat);
  torso.position.y = 1.16;
  torso.castShadow = true;

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.22, 16, 14), bodyMat);
  head.position.y = 1.92;
  head.castShadow = true;

  function makeLimb(len, r = 0.062) {
    const p = new THREE.Group();
    const m = new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 4, 6), bodyMat);
    m.position.y = -len * 0.5;
    m.castShadow = true;
    p.add(m);
    return p;
  }

  const lArm = makeLimb(0.58); lArm.position.set(-0.20, 1.50, 0);
  const rArm = makeLimb(0.58); rArm.position.set(0.20, 1.50, 0);
  const lLeg = makeLimb(0.72); lLeg.position.set(-0.12, 0.80, 0);
  const rLeg = makeLimb(0.72); rLeg.position.set(0.12, 0.80, 0);

  // Flowing saffron-gold scarf ribbon (24x2 segs, basePos stored ONCE!)
  const scarfGeo = new THREE.PlaneGeometry(2.35, 0.22, 24, 2);
  const sp = scarfGeo.attributes.position;
  const heroBaseScarf = new Float32Array(sp.count * 3);
  for (let i = 0; i < sp.count; i++) {
    heroBaseScarf[i * 3] = sp.getX(i);
    heroBaseScarf[i * 3 + 1] = sp.getY(i);
    heroBaseScarf[i * 3 + 2] = sp.getZ(i);
  }
  const scarf = new THREE.Mesh(scarfGeo, scarfMat);
  scarf.position.set(1.18, 1.66, 0.08);

  // Simple bamboo staff (Salt March 32.3-45.6s)
  const staff = new THREE.Mesh(
    new THREE.CylinderGeometry(0.028, 0.032, 2.35, 8),
    new THREE.MeshStandardMaterial({ color: 0xb08a58, roughness: 0.86 })
  );
  staff.position.set(0.08, -0.35, 0.06);
  staff.visible = false;
  rArm.add(staff);

  // Luminous white salt crystal / lamp held gently
  const saltOrb = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.12, 1),
    new THREE.MeshBasicMaterial({ color: 0xf8f6f0 })
  );
  saltOrb.position.set(0, -0.62, 0.08);
  saltOrb.visible = false;
  lArm.add(saltOrb);

  // Simple dropped bronze sword prop (Kalinga 10.5-15.5s)
  const sword = new THREE.Mesh(
    new THREE.BoxGeometry(0.07, 1.25, 0.03),
    new THREE.MeshStandardMaterial({ color: 0xc29854, roughness: 0.36, metalness: 0.86 })
  );
  sword.visible = false;

  root.add(torso, head, lArm, rArm, lLeg, rLeg, scarf);
  root.scale.setScalar(scale);
  return { root, torso, head, lArm, rArm, lLeg, rLeg, scarf, scarfGeo, heroBaseScarf, staff, saltOrb, sword };
}

export function buildCharacters(THREE, rng) {
  const group = new THREE.Group();
  group.name = "Characters";

  const heroMat = new THREE.MeshStandardMaterial({
    color: 0xf5f6fa, roughness: 0.55, metalness: 0.04,
    emissive: 0x263046, emissiveIntensity: 0.25,
  });
  const scarfMat = new THREE.MeshStandardMaterial({
    color: 0xf5c824, roughness: 0.62, metalness: 0.04,
    emissive: 0xc87d00, emissiveIntensity: 0.44, side: THREE.DoubleSide,
  });
  const allyMat = new THREE.MeshLambertMaterial({
    color: 0xb9c3da, emissive: 0x1c2538, emissiveIntensity: 0.32,
  });

  const hero = createStickFigure(THREE, heroMat, scarfMat, 1.0);
  group.add(hero.root);
  group.add(hero.sword);

  // Lightweight InstancedMesh crowd (120 dignified silhouettes along Salt March & Surge 32.3-40.5s)
  const CROWD_N = 120;
  const bodyGeo = new THREE.CapsuleGeometry(0.13, 0.92, 3, 6);
  const headGeo = new THREE.SphereGeometry(0.19, 8, 6);
  const lanternGeo = new THREE.SphereGeometry(0.08, 6, 6);
  const lanternMat = new THREE.MeshBasicMaterial({ color: 0xffb84d });

  const crowdBodies = new THREE.InstancedMesh(bodyGeo, allyMat, CROWD_N);
  const crowdHeads = new THREE.InstancedMesh(headGeo, allyMat, CROWD_N);
  const crowdLanterns = new THREE.InstancedMesh(lanternGeo, lanternMat, CROWD_N);
  crowdBodies.castShadow = false;
  crowdHeads.castShadow = false;
  crowdLanterns.castShadow = false;

  const crowdData = [];
  for (let i = 0; i < CROWD_N; i++) {
    const row = Math.floor(i / 20);
    const col = i % 20;
    const xBase = 11.4 + col * 0.68 + (rng() - 0.5) * 0.24;
    const zBase = -3.8 - row * 1.15 + (rng() - 0.5) * 0.22;
    crowdData.push({
      xBase,
      zBase,
      phase: Math.floor(rng() * 12) + 1,
      scale: 0.88 + rng() * 0.16,
      hasLantern: i % 3 === 0,
    });
  }

  group.add(crowdBodies, crowdHeads, crowdLanterns);

  return { group, hero, crowdBodies, crowdHeads, crowdLanterns, crowdData };
}

export function updateCharacters(rig, THREE, scratch, t, heroTargetX) {
  const { hero, crowdBodies, crowdHeads, crowdLanterns, crowdData } = rig;

  // Hero sits cleanly on the terrace/causeway following the monotonic forward X path
  const isWalking = t >= 32.3 && t <= 40.0;
  const walkAmt = isWalking ? Math.sin(LOOP_OMEGA * 28 * t) : 0;
  const marchLift = isWalking ? Math.abs(Math.sin(LOOP_OMEGA * 28 * t)) * 0.08 : 0;
  const heroY = (t < 4.0 || t > 50.0) ? 1.85 : 0.0; // Perched atop Indus / Mirror Indus parapet at seam!

  hero.root.position.set(heroTargetX, heroY + marchLift, -3.2);
  hero.lLeg.rotation.x = walkAmt * 0.42;
  hero.rLeg.rotation.x = -walkAmt * 0.42;
  hero.lArm.rotation.x = -walkAmt * 0.35;
  hero.rArm.rotation.x = walkAmt * 0.28;

  // Salt March props
  const saltMode = t >= 32.1 && t <= 45.8;
  hero.staff.visible = saltMode;
  hero.saltOrb.visible = t >= 32.3 && t <= 36.6;
  const raiseSalt = pulse(32.8, 34.0, 35.8, 36.6, t);
  hero.lArm.rotation.z = lerp(0.14, 2.35, raiseSalt);
  hero.rArm.rotation.z = saltMode ? -0.32 : -0.14;

  // Kalinga dropped bronze sword (10.5 - 15.6s)
  const showSword = t >= 10.5 && t <= 16.0;
  hero.sword.visible = showSword;
  if (showSword) {
    const dropU = smoothstep(14.3, 14.75, t);
    hero.sword.position.set(heroTargetX + 0.55, lerp(1.65, 0.12, dropU), -2.7);
    hero.sword.rotation.set(lerp(0.1, Math.PI * 0.5, dropU), 0.2, lerp(0.2, 0.9, dropU));
  }

  // Exact integer-harmonic flowing saffron scarf (ZERO cumulative mutation!)
  const stormBoost = pulse(39.0, 41.2, 46.2, 49.0, t);
  const wind = 1.0 + stormBoost * 1.1;
  const sp = hero.scarfGeo.attributes.position;
  const base = hero.heroBaseScarf;
  for (let i = 0; i < sp.count; i++) {
    const bx = base[i * 3];
    const by = base[i * 3 + 1];
    const bz = base[i * 3 + 2];
    const u = clamp01((bx + 1.175) / 2.35);
    const waveY = (0.20 * wind) * Math.pow(u, 1.2) * Math.sin(LOOP_OMEGA * 27 * t - u * 4.8)
                + 0.06 * u * Math.cos(LOOP_OMEGA * 54 * t - u * 8.2);
    const waveZ = (0.14 * wind) * Math.pow(u, 1.3) * Math.cos(LOOP_OMEGA * 27 * t - u * 3.8);
    sp.setXYZ(i, bx, by + waveY - 0.14 * u * u, bz + waveZ);
  }
  sp.needsUpdate = true;
  hero.scarfGeo.computeVertexNormals();

  // Crowd surge visibility & InstancedMesh matrix updates (zero allocations!)
  const crowdVis = pulse(32.0, 33.4, 46.2, 48.2, t);
  const showCrowd = crowdVis > 0.02;
  crowdBodies.visible = crowdHeads.visible = crowdLanterns.visible = showCrowd;
  if (showCrowd) {
    const shiftX = (t - 32.0) * 0.42 * crowdVis;
    const { m4, v1, v2, q } = scratch;
    q.identity();
    for (let i = 0; i < crowdData.length; i++) {
      const c = crowdData[i];
      const bob = Math.abs(Math.sin(LOOP_OMEGA * 24 * t + c.phase)) * 0.07;
      const cx = c.xBase + shiftX * 0.35;
      const cy = bob;
      const cz = c.zBase;
      v1.set(cx, cy + 0.9, cz);
      v2.set(c.scale, c.scale, c.scale);
      m4.compose(v1, q, v2);
      crowdBodies.setMatrixAt(i, m4);

      v1.set(cx, cy + 1.66 * c.scale, cz);
      m4.compose(v1, q, v2);
      crowdHeads.setMatrixAt(i, m4);

      if (c.hasLantern) {
        v1.set(cx + 0.25, cy + 1.32 * c.scale, cz + 0.18);
        v2.set(1, 1, 1);
      } else {
        v1.set(0, -50, 0);
        v2.set(0.001, 0.001, 0.001);
      }
      m4.compose(v1, q, v2);
      crowdLanterns.setMatrixAt(i, m4);
    }
    crowdBodies.instanceMatrix.needsUpdate = true;
    crowdHeads.instanceMatrix.needsUpdate = true;
    crowdLanterns.instanceMatrix.needsUpdate = true;
  }
}
