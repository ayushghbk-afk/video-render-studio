// =====================================================================
// MODEL   : world_subsea_diorama
// TYPE    : world (Architectural sandstone/ocean subsea fiber cutaway)
// LOOK    : tactile warm cream cutaway cliffs splitting apart to reveal
//           layered translucent turquoise ocean strata, arched subsea fiber-optic
//           cable with racing light packets, and suspended telemetry ring.
// =====================================================================
export const META = { id: 'world_subsea_diorama', type: 'world' };

function makeCausticTex(THREE) {
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 256;
  const g = cv.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 256, 256);
  gr.addColorStop(0, '#1497D4');
  gr.addColorStop(1, '#086099');
  g.fillStyle = gr;
  g.fillRect(0, 0, 256, 256);

  g.strokeStyle = 'rgba(165, 243, 252, 0.36)';
  g.lineWidth = 3;
  for (let i = -32; i < 288; i += 32) {
    g.beginPath();
    for (let x = 0; x <= 256; x += 16) {
      const y = i + Math.sin(x * 0.05 + i) * 10;
      if (x === 0) g.moveTo(x, y); else g.lineTo(x, y);
    }
    g.stroke();
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'world_subsea_diorama';

  const rig = new THREE.Group();
  rig.rotation.set(0.32, -0.58, 0);
  rig.position.set(0, -0.35, 0);
  group.add(rig);

  const mStone = new THREE.MeshStandardMaterial({ color: 0xDFD4C0, roughness: 0.78, metalness: 0.04 });
  const mCliff = new THREE.MeshStandardMaterial({ color: 0xC6B79E, roughness: 0.85 });
  const mBasalt = new THREE.MeshStandardMaterial({ color: 0x0B1E33, roughness: 0.65, metalness: 0.16 });

  const leftBank = new THREE.Mesh(new THREE.BoxGeometry(1.15, 1.35, 3.0), mStone);
  leftBank.position.set(-1.58, -0.1, 0);
  rig.add(leftBank);

  const rightBank = new THREE.Mesh(new THREE.BoxGeometry(1.15, 1.35, 3.0), mStone);
  rightBank.position.set(1.58, -0.1, 0);
  rig.add(rightBank);

  const backStepL = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.35, 2.4), mCliff);
  backStepL.position.set(-1.45, 0.72, -0.15);
  rig.add(backStepL);

  const backStepR = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.35, 2.4), mCliff);
  backStepR.position.set(1.45, 0.72, -0.15);
  rig.add(backStepR);

  const seabed = new THREE.Mesh(new THREE.BoxGeometry(2.35, 0.34, 3.0), mBasalt);
  seabed.position.set(0, -0.62, 0);
  rig.add(seabed);

  const causticTex = makeCausticTex(THREE);
  const waterVol = new THREE.Mesh(
    new THREE.BoxGeometry(2.05, 0.88, 2.94),
    new THREE.MeshPhysicalMaterial({
      color: 0x0EA5E9,
      transparent: true,
      opacity: 0.22,
      roughness: 0.14,
      metalness: 0.05,
      transmission: 0.15,
      depthWrite: false,
    })
  );
  waterVol.position.set(0, -0.02, 0);
  rig.add(waterVol);

  const waterTop = new THREE.Mesh(
    new THREE.PlaneGeometry(2.05, 2.94),
    new THREE.MeshStandardMaterial({
      map: causticTex,
      transparent: true,
      opacity: 0.45,
      roughness: 0.18,
      metalness: 0.2,
    })
  );
  waterTop.rotation.x = -Math.PI / 2;
  waterTop.position.set(0, 0.425, 0);
  rig.add(waterTop);

  const pts = [
    new THREE.Vector3(-1.35, 0.65, -0.25),
    new THREE.Vector3(-0.85, 0.15, -0.15),
    new THREE.Vector3(-0.35, -0.38, 0.05),
    new THREE.Vector3(0.0, -0.44, 0.12),
    new THREE.Vector3(0.45, -0.36, 0.02),
    new THREE.Vector3(0.95, 0.18, -0.18),
    new THREE.Vector3(1.38, 0.65, -0.25),
  ];
  const cableCurve = new THREE.CatmullRomCurve3(pts);

  const armorMat = new THREE.MeshStandardMaterial({
    color: 0x0F172A,
    roughness: 0.35,
    metalness: 0.65,
  });
  const cableMesh = new THREE.Mesh(new THREE.TubeGeometry(cableCurve, 64, 0.082, 12, false), armorMat);
  rig.add(cableMesh);

  const coreLine = new THREE.Mesh(
    new THREE.TubeGeometry(cableCurve, 64, 0.044, 8, false),
    new THREE.MeshBasicMaterial({ color: 0x00F5FF })
  );
  rig.add(coreLine);

  const termMat = new THREE.MeshStandardMaterial({ color: 0x1E293B, metalness: 0.7, roughness: 0.25 });
  const glowRingMat = new THREE.MeshStandardMaterial({ color: 0x22D3EE, emissive: 0x22D3EE, emissiveIntensity: 1.4 });
  for (const sx of [-1.35, 1.38]) {
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 0.34, 16), termMat);
    ped.position.set(sx, 0.72, -0.25);
    rig.add(ped);
    const beacon = new THREE.Mesh(new THREE.TorusGeometry(0.19, 0.024, 10, 24), glowRingMat);
    beacon.rotation.x = Math.PI / 2;
    beacon.position.set(sx, 0.88, -0.25);
    rig.add(beacon);
  }

  const gimbal = new THREE.Group();
  gimbal.position.set(0, 1.25, 0);
  rig.add(gimbal);

  const chassis = new THREE.Mesh(
    new THREE.TorusGeometry(0.68, 0.075, 16, 48),
    new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.88, roughness: 0.22 })
  );
  gimbal.add(chassis);

  const innerRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.46, 0.032, 12, 36),
    new THREE.MeshStandardMaterial({ color: 0x22D3EE, emissive: 0x06B6D4, emissiveIntensity: 1.35 })
  );
  gimbal.add(innerRing);

  const opticCore = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.24, 1),
    new THREE.MeshStandardMaterial({ color: 0xF97316, emissive: 0xFB923C, emissiveIntensity: 1.25, metalness: 0.3, roughness: 0.2 })
  );
  gimbal.add(opticCore);

  const pktCount = 16;
  const pktGeo = new THREE.SphereGeometry(0.095, 10, 10);
  const packets = [];
  for (let i = 0; i < pktCount; i++) {
    const isCoral = i % 3 === 0;
    const mat = new THREE.MeshBasicMaterial({ color: isCoral ? 0xFF5722 : 0x00F5FF });
    const mesh = new THREE.Mesh(pktGeo, mat);
    rig.add(mesh);
    packets.push({ mesh, offset: i / pktCount, speed: 0.55 + (i % 3) * 0.14 });
  }

  function update(t, localT = 1.0) {
    const u = Math.min(1, Math.max(0, localT / 0.55));
    const ease = 1 - Math.pow(1 - u, 3);
    const split = (1 - ease) * 0.38;
    leftBank.position.x = -1.58 - split;
    backStepL.position.x = -1.45 - split;
    rightBank.position.x = 1.58 + split;
    backStepR.position.x = 1.45 + split;

    rig.rotation.y = -0.58 + localT * 0.22;
    causticTex.offset.set(t * 0.14, t * 0.09);

    gimbal.position.y = 1.22 + Math.sin(t * 2.6) * 0.08;
    chassis.rotation.y = t * 0.9;
    innerRing.rotation.x = t * 1.6;
    innerRing.rotation.y = -t * 1.2;
    opticCore.rotation.y = -t * 2.1;
    opticCore.scale.setScalar(1 + 0.12 * Math.sin(t * 6.5));

    for (const p of packets) {
      const s = (p.offset + t * p.speed) % 1;
      cableCurve.getPointAt(s, p.mesh.position);
      p.mesh.scale.setScalar(0.85 + 0.35 * Math.sin(t * 12 + p.offset * 10));
    }
  }

  update(0, 1.0);
  return { group, update, META };
}
