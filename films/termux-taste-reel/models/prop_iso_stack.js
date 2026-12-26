// =====================================================================
// MODEL   : prop_iso_stack
// TYPE    : prop (Isometric 2.5D stack of 14 studio departments + 15 agent orbs)
// LOOK    : crisp bright architectural minimalism; cobalt, coral, teal, gold slabs
//           snapping cleanly into an isometric tower with 15 orbiting agent dots.
// =====================================================================
export const META = { id: 'prop_iso_stack', type: 'prop', slabs: 14, agents: 15 };

const DEPTS = [
  ['STORYTELLING · 7', '#2563EB'],
  ['SCREENWRITING · 6', '#0D9488'],
  ['STORYBOARDING · 3', '#F59E0B'],
  ['ART DIRECTION · 10', '#FF5A1F'],
  ['THREE.JS · 15', '#1D4ED8'],
  ['ANIMATION · 14', '#10B981'],
  ['LIGHTING · 4', '#F97316'],
  ['VFX & GLSL · 4', '#7C3AED'],
  ['SOUND DESIGN · 6', '#EC4899'],
  ['QA & CI · 19', '#0F172A'],
];

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'prop_iso_stack';

  const tower = new THREE.Group();
  tower.rotation.set(0.42, -0.78, 0);
  group.add(tower);

  const slabs = [];
  DEPTS.forEach(([label, hex], i) => {
    const sg = new THREE.Group();
    const w = 2.6 - i * 0.08;
    const h = 0.24;
    const d = 2.6 - i * 0.08;
    const m = new THREE.Mesh(
      new THREE.BoxGeometry(w, h, d),
      new THREE.MeshStandardMaterial({ color: hex, roughness: 0.35, metalness: 0.1 })
    );
    m.castShadow = true; m.receiveShadow = true;
    sg.add(m);

    // Subtle crisp dark edge outline
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(m.geometry, 25),
      new THREE.LineBasicMaterial({ color: 0x0f172a, transparent: true, opacity: 0.35 })
    );
    sg.add(edges);

    // Front face label
    const cv = document.createElement('canvas'); cv.width = 384; cv.height = 64;
    const g = cv.getContext('2d');
    g.fillStyle = hex; g.fillRect(0, 0, 384, 64);
    g.fillStyle = '#ffffff'; g.font = 'bold 30px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(label, 192, 34);
    const lbl = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.92, h * 0.85), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(cv), toneMapped: false }));
    lbl.position.z = d / 2 + 0.01;
    sg.add(lbl);

    const targetY = -1.6 + i * 0.34;
    sg.position.y = targetY;
    tower.add(sg);
    slabs.push({ sg, targetY, i });
  });

  // 15 specialist agent spheres orbiting the stack
  const agents = [];
  for (let i = 0; i < 15; i++) {
    const a = (i / 15) * Math.PI * 2;
    const orb = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 16, 12),
      new THREE.MeshStandardMaterial({
        color: i % 3 === 0 ? 0xff5a1f : (i % 3 === 1 ? 0x2563eb : 0x10b981),
        roughness: 0.2, metalness: 0.3,
      })
    );
    group.add(orb);
    agents.push({ orb, a, yOff: -1.4 + (i / 14) * 3.0, rad: 2.35 + (i % 2) * 0.25 });
  }

  function update(t, localT = 0) {
    slabs.forEach(({ sg, targetY, i }) => {
      const start = i * 0.09;
      const u = Math.min(1, Math.max(0, (localT - start) / 0.28));
      const ease = 1 - Math.pow(1 - u, 3);
      const pop = u > 0 ? 1 + 0.14 * Math.sin(u * Math.PI) : 0.001;
      sg.visible = u > 0;
      sg.position.y = targetY + (1 - ease) * 1.4;
      sg.scale.setScalar(pop * ease);
    });
    tower.rotation.y = -0.78 + localT * 0.32;
    agents.forEach((ag, i) => {
      const ang = ag.a + t * 1.6;
      ag.orb.position.set(Math.cos(ang) * ag.rad, ag.yOff + Math.sin(t * 2.5 + i) * 0.12, Math.sin(ang) * ag.rad);
    });
  }

  update(0, 1.0);
  return { group, update, META };
}
