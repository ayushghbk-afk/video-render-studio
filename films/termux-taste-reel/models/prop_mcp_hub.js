// =====================================================================
// MODEL   : prop_mcp_hub
// TYPE    : prop (Termux MCP hub + 6 orbiting plugin nodes + live terminal)
// LOOK    : violet core #8B83FF, emerald plugin spheres #26D6A6, crisp dark terminal
//           showing verified Termux MCP tools and plugins.
// =====================================================================
export const META = { id: 'prop_mcp_hub', type: 'prop' };

const TOOLS_TEXT = [
  ['$ termux-rust-mcp v3.3', '#8B83FF'],
  ['> 45 tools | 13 plugins', '#26D6A6'],
  ['  x_skill-router', '#F4F5FA'],
  ['  x_aca (phone UI)', '#22D3EE'],
  ['  x_youtube-mcp (35)', '#FBBF24'],
  ['  x_reverse-ide (:6767)', '#FF6B4A'],
  ['  x_browser (chromium)', '#A78BFA'],
  ['  exec · job_start', '#26D6A6'],
];

const PLUGINS = ['ACA', 'YT-MCP', 'BROWSER', 'REV-IDE', 'KAGGLE', 'ROUTER'];

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'prop_mcp_hub';

  const V = 0x8B83FF, G = 0x26D6A6;

  // Core sphere + orbit ring + 6 plugin nodes
  const hub = new THREE.Group();
  hub.position.set(0, -1.05, 0.2);
  group.add(hub);

  const core = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.54, 2),
    new THREE.MeshStandardMaterial({ color: V, emissive: V, emissiveIntensity: 1.0, roughness: 0.25, metalness: 0.5 })
  );
  hub.add(core);
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.75, 0.032, 12, 96),
    new THREE.MeshBasicMaterial({ color: V, transparent: true, opacity: 0.7 })
  );
  ring.rotation.x = 0.45;
  hub.add(ring);

  const orbitGrp = new THREE.Group();
  orbitGrp.rotation.x = 0.45;
  hub.add(orbitGrp);

  const nodes = [];
  for (let i = 0; i < PLUGINS.length; i++) {
    const a = (i / PLUGINS.length) * Math.PI * 2;
    const pos = new THREE.Vector3(Math.cos(a) * 1.75, Math.sin(a) * 1.75, 0);
    const orb = new THREE.Mesh(
      new THREE.SphereGeometry(0.20, 20, 16),
      new THREE.MeshStandardMaterial({ color: i % 2 ? 0x22d3ee : G, emissive: i % 2 ? 0x06b6d4 : G, emissiveIntensity: 0.85, roughness: 0.25 })
    );
    orb.position.copy(pos);
    orbitGrp.add(orb);

    const spokeGeo = new THREE.CylinderGeometry(0.022, 0.022, 1.75, 8);
    const spoke = new THREE.Mesh(spokeGeo, new THREE.MeshBasicMaterial({ color: V, transparent: true, opacity: 0.65 }));
    spoke.position.copy(pos).multiplyScalar(0.5);
    spoke.rotation.z = a - Math.PI / 2;
    orbitGrp.add(spoke);

    // Mini pill label sprite
    const cv = document.createElement('canvas'); cv.width = 256; cv.height = 72;
    const g = cv.getContext('2d');
    g.fillStyle = 'rgba(11,16,32,0.92)';
    g.beginPath(); g.roundRect(6, 6, 244, 60, 28); g.fill();
    g.strokeStyle = i % 2 ? '#22d3ee' : '#26d6a6'; g.lineWidth = 5; g.stroke();
    g.fillStyle = '#f4f5fa'; g.font = 'bold 30px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(PLUGINS[i], 128, 37);
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, toneMapped: false }));
    sp.scale.set(1.05, 0.30, 1);
    sp.position.copy(pos).multiplyScalar(1.22);
    orbitGrp.add(sp);

    nodes.push({ orb, sp });
  }

  // Floating Terminal Window above hub
  const cv = document.createElement('canvas'); cv.width = 640; cv.height = 460;
  const ctx = cv.getContext('2d');
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  const term = new THREE.Mesh(
    new THREE.PlaneGeometry(3.45, 2.48),
    new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })
  );
  term.position.set(0, 1.05, -0.2);
  const border = new THREE.Mesh(
    new THREE.PlaneGeometry(3.56, 2.58),
    new THREE.MeshBasicMaterial({ color: 0x8B83FF })
  );
  border.position.set(0, 1.05, -0.22);
  group.add(border, term);

  let lastReveal = -1;
  function drawTerm(revealChars) {
    if (revealChars === lastReveal) return;
    lastReveal = revealChars;
    ctx.fillStyle = '#0b1020'; ctx.fillRect(0, 0, 640, 460);
    ctx.fillStyle = '#192244'; ctx.fillRect(0, 0, 640, 52);
    ['#ff5b5b', '#ffd166', '#26d6a6'].forEach((c, i) => {
      ctx.fillStyle = c; ctx.beginPath(); ctx.arc(30 + i * 32, 26, 10, 0, Math.PI * 2); ctx.fill();
    });
    ctx.fillStyle = '#f4f5fa'; ctx.font = 'bold 24px monospace'; ctx.textBaseline = 'middle';
    ctx.fillText('termux-mcp /plugins', 140, 27);
    ctx.font = 'bold 28px monospace';
    let left = revealChars, y = 96;
    for (const [txt, col] of TOOLS_TEXT) {
      if (left <= 0) break;
      const s = txt.slice(0, left);
      left -= txt.length;
      ctx.fillStyle = col;
      ctx.fillText(s, 28, y);
      y += 45;
    }
    tex.needsUpdate = true;
  }

  function update(t, localT = 0) {
    orbitGrp.rotation.z = t * 0.85;
    core.rotation.y = t * 0.9;
    core.scale.setScalar(1.0 + 0.08 * Math.sin(t * 6.0));
    const reveal = Math.min(260, Math.max(24, Math.floor(localT * 135)));
    drawTerm(reveal);
  }

  update(0, 0.5);
  return { group, update, META };
}
