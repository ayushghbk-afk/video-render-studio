// =====================================================================
// MODEL   : prop_phone_exploded
// TYPE    : prop (exploded 3D Android phone running Termux MCP)
// LOOK    : dark matte studio frame, chamfered glass, glowing Termux OLED screen,
//           emerald/amber SoC logic board, Li-Po battery, matte back + thin leader lines.
// USE     : const P = build(THREE); scene.add(P.group); P.update(t, { explode: 0..1 })
// =====================================================================
export const META = { id: 'prop_phone_exploded', type: 'prop', layers: 6 };

function rrShape(w, l, r) {
  const s = new THREE.Shape();
  const x = -w / 2, y = -l / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0);
  s.lineTo(x + w, y + l - r); s.absarc(x + w - r, y + l - r, r, 0, Math.PI / 2);
  s.lineTo(x + r, y + l); s.absarc(x + r, y + l - r, r, Math.PI / 2, Math.PI);
  s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5);
  return s;
}

let THREE;

function makeSlab(w, l, r, depth, mat, bevel = 0.025) {
  const g = new THREE.ExtrudeGeometry(rrShape(w, l, r), {
    depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel * 0.8, bevelSegments: 3, curveSegments: 20,
  });
  g.center();
  return new THREE.Mesh(g, mat);
}

function makeScreenTex() {
  const cv = document.createElement('canvas');
  cv.width = 512; cv.height = 1024;
  const g = cv.getContext('2d');
  g.fillStyle = '#080d17';
  g.fillRect(0, 0, 512, 1024);

  // Top status bar
  g.fillStyle = '#101829';
  g.fillRect(0, 0, 512, 74);
  g.fillStyle = '#22d3ee';
  g.font = 'bold 26px monospace';
  g.fillText('TERMUX · aarch64', 32, 46);

  // Glowing terminal card
  g.strokeStyle = '#26d6a6';
  g.lineWidth = 4;
  g.strokeRect(26, 104, 460, 500);
  g.fillStyle = '#0b1424';
  g.fillRect(28, 106, 456, 496);

  const lines = [
    ['$ mcp status', '#22d3ee'],
    ['server: termux-rust-mcp', '#e2e8f0'],
    ['tools:  45 (33 + 12 x_*)', '#26d6a6'],
    ['skills: 92 validated', '#fbbf24'],
    ['agents: 15 studio', '#a78bfa'],
    ['', '#fff'],
    ['> x_skill-router', '#ff6b4a'],
    ['> x_youtube-mcp', '#26d6a6'],
    ['> x_aca  > x_browser', '#22d3ee'],
    ['> x_reverse-ide :6767', '#fbbf24'],
    ['> job_start threejs', '#a78bfa'],
    ['STATUS: LIVE ON PHONE', '#26d6a6'],
  ];
  g.font = 'bold 25px monospace';
  lines.forEach(([txt, col], idx) => {
    g.fillStyle = col;
    g.fillText(txt, 46, 152 + idx * 38);
  });

  // Mini render waveform footer
  g.fillStyle = '#131f35';
  g.fillRect(26, 636, 460, 340);
  g.fillStyle = '#ff5a1f';
  g.font = 'bold 34px sans-serif';
  g.fillText('PURE CODE CINEMA', 48, 696);
  g.fillStyle = '#94a3b8';
  g.font = 'bold 22px monospace';
  g.fillText('1080x1920 @ 30fps · MP4', 48, 738);

  for (let i = 0; i < 24; i++) {
    const h = 36 + Math.round(70 * Math.abs(Math.sin(i * 0.65)));
    g.fillStyle = i % 3 === 0 ? '#ff5a1f' : (i % 2 === 0 ? '#22d3ee' : '#26d6a6');
    g.fillRect(48 + i * 17, 920 - h, 11, h);
  }

  const tx = new THREE.CanvasTexture(cv);
  tx.colorSpace = THREE.SRGBColorSpace;
  return tx;
}

export function build(ThreeLib) {
  THREE = ThreeLib;
  const group = new THREE.Group();
  group.name = 'prop_phone_exploded';

  const W = 2.6, L = 5.3, R = 0.42;
  const layers = [];
  const addLayer = (zBase, zMax, mesh) => {
    group.add(mesh);
    layers.push({ mesh, zBase, zMax });
    return mesh;
  };

  // 1. Cover glass
  const glass = makeSlab(W, L, R, 0.04, new THREE.MeshPhysicalMaterial({
    color: 0xdbeafe, roughness: 0.06, metalness: 0.05, transparent: true, opacity: 0.24, clearcoat: 1.0,
  }), 0.015);
  addLayer(0.24, 1.85, glass);

  // 2. OLED display with live Termux screen
  const oledGroup = new THREE.Group();
  oledGroup.add(makeSlab(W - 0.14, L - 0.14, R * 0.85, 0.04, new THREE.MeshStandardMaterial({ color: 0x0b1220, roughness: 0.4 }), 0.01));
  const scr = new THREE.Mesh(
    new THREE.PlaneGeometry(W - 0.24, L - 0.24),
    new THREE.MeshBasicMaterial({ map: makeScreenTex(), toneMapped: false })
  );
  scr.position.z = 0.032;
  oledGroup.add(scr);
  addLayer(0.14, 1.15, oledGroup);

  // 3. Titanium chassis rail
  const frameMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.88, roughness: 0.24 });
  const frame = makeSlab(W + 0.04, L + 0.04, R + 0.02, 0.16, frameMat, 0.02);
  addLayer(0.0, 0.45, frame);

  // 4. PCB Logic Board + Glowing SoC
  const pcbGroup = new THREE.Group();
  pcbGroup.add(makeSlab(W - 0.26, L - 0.36, R * 0.7, 0.05, new THREE.MeshStandardMaterial({ color: 0x0c4a3e, roughness: 0.55, metalness: 0.25 }), 0.01));
  const soc = new THREE.Mesh(
    new THREE.BoxGeometry(0.75, 0.75, 0.09),
    new THREE.MeshStandardMaterial({ color: 0xff5a1f, emissive: 0xff5a1f, emissiveIntensity: 1.35, roughness: 0.2, metalness: 0.6 })
  );
  soc.position.set(-0.22, 0.9, 0.04);
  pcbGroup.add(soc);
  const ram = new THREE.Mesh(
    new THREE.BoxGeometry(0.45, 0.95, 0.07),
    new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x06b6d4, emissiveIntensity: 0.8, roughness: 0.3 })
  );
  ram.position.set(0.55, 0.8, 0.04);
  pcbGroup.add(ram);
  addLayer(-0.08, -0.25, pcbGroup);

  // 5. Battery Pack
  const batGroup = new THREE.Group();
  batGroup.add(makeSlab(W - 0.52, L * 0.52, 0.12, 0.12, new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.45, metalness: 0.35 }), 0.015));
  const batStrip = new THREE.Mesh(
    new THREE.PlaneGeometry(1.4, 0.34),
    new THREE.MeshBasicMaterial({ color: 0xfbbf24, toneMapped: false })
  );
  batStrip.position.set(0, -0.2, 0.078);
  batGroup.add(batStrip);
  batGroup.position.y = -0.82;
  addLayer(-0.12, -0.95, batGroup);

  // 6. Matte Back Glass + Camera Bump
  const backGroup = new THREE.Group();
  backGroup.add(makeSlab(W, L, R, 0.06, new THREE.MeshPhysicalMaterial({ color: 0x1a1e28, roughness: 0.35, metalness: 0.4, clearcoat: 0.7 }), 0.02));
  const camBump = makeSlab(0.95, 1.05, 0.18, 0.1, new THREE.MeshStandardMaterial({ color: 0x0f131b, metalness: 0.8, roughness: 0.2 }), 0.015);
  camBump.position.set(-0.55, 1.75, -0.07);
  backGroup.add(camBump);
  addLayer(-0.22, -1.65, backGroup);

  // Thin glowing leader rails connecting exploded stack
  const railMat = new THREE.MeshBasicMaterial({ color: 0x22d3ee, transparent: true, opacity: 0.45 });
  const rails = [];
  for (const [rx, ry] of [[-1.12, 2.25], [1.12, 2.25], [-1.12, -2.25], [1.12, -2.25]]) {
    const r = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 3.6, 8), railMat);
    r.rotation.x = Math.PI / 2;
    r.position.set(rx, ry, 0.05);
    group.add(r);
    rails.push(r);
  }

  function update(t, { explode = 0.85, pulse = 0 } = {}) {
    for (const l of layers) {
      l.mesh.position.z = l.zBase + (l.zMax - l.zBase) * explode;
    }
    rails.forEach((r) => {
      r.scale.y = Math.max(0.05, explode);
      r.material.opacity = 0.15 + 0.45 * explode;
    });
    soc.material.emissiveIntensity = 1.1 + 0.65 * Math.sin(t * 5.0) + pulse * 0.8;
  }

  update(0, { explode: 0.85 });
  return { group, update, META };
}
