// =====================================================================
// MODEL   : world_pipeline_qa
// TYPE    : world (4-shard GitHub Actions cloud render + QA telemetry ring)
// LOOK    : crisp studio cobalt/emerald telemetry cards, 4 parallel CI shards
//           converging into a glowing 1080x1920 MP4 core, live waveform + 92/92 PASS.
// =====================================================================
export const META = { id: 'world_pipeline_qa', type: 'world' };

function makeCardTex(THREE, title, subtitle, barColor, progress = 1.0, badge = 'PASS') {
  const cv = document.createElement('canvas');
  cv.width = 512; cv.height = 256;
  const g = cv.getContext('2d');

  g.fillStyle = '#0B1324';
  g.fillRect(0, 0, 512, 256);
  g.strokeStyle = barColor;
  g.lineWidth = 6;
  g.strokeRect(4, 4, 504, 248);

  g.fillStyle = '#F8FAFC';
  g.font = 'bold 34px "JetBrains Mono", monospace';
  g.fillText(title, 26, 62);

  g.fillStyle = barColor;
  g.fillRect(366, 26, 118, 42);
  g.fillStyle = '#040812';
  g.font = 'bold 24px "JetBrains Mono", monospace';
  g.fillText(badge, 384, 55);

  g.fillStyle = '#94A3B8';
  g.font = '24px "JetBrains Mono", monospace';
  g.fillText(subtitle, 26, 116);

  g.fillStyle = '#1E293B';
  g.fillRect(26, 156, 460, 32);
  g.fillStyle = barColor;
  g.fillRect(26, 156, Math.max(12, Math.floor(460 * progress)), 32);

  g.fillStyle = '#CBD5E1';
  g.font = '20px "JetBrains Mono", monospace';
  g.fillText('1080x1920 · 30fps · H264 yuv420p', 26, 224);

  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function build(THREE) {
  const group = new THREE.Group();
  group.name = 'world_pipeline_qa';

  // --- CLOUD SHARDS GROUP (Shot 10: Draft on phone -> 4 GitHub Actions shards -> MP4) ---
  const cloudGroup = new THREE.Group();
  group.add(cloudGroup);

  const phoneSlab = new THREE.Mesh(
    new THREE.BoxGeometry(0.84, 1.38, 0.09),
    new THREE.MeshStandardMaterial({ color: 0x1E293B, metalness: 0.78, roughness: 0.22 })
  );
  phoneSlab.position.set(0, -1.08, 0.3);
  phoneSlab.rotation.set(-0.24, 0.22, 0);
  cloudGroup.add(phoneSlab);

  const phoneFace = new THREE.Mesh(
    new THREE.PlaneGeometry(0.76, 1.28),
    new THREE.MeshBasicMaterial({ map: makeCardTex(THREE, 'DRAFT', '360x640 LAVAPIPE', '#22D3EE', 1.0, 'LOCAL') })
  );
  phoneFace.position.set(0, 0, 0.052);
  phoneSlab.add(phoneFace);

  const mp4Core = new THREE.Group();
  mp4Core.position.set(0, 0.02, 0);
  group.add(mp4Core);

  const prism = new THREE.Mesh(
    new THREE.BoxGeometry(0.96, 1.18, 0.20),
    new THREE.MeshStandardMaterial({ color: 0x0F172A, metalness: 0.75, roughness: 0.2 })
  );
  mp4Core.add(prism);

  const mp4Tex = makeCardTex(THREE, 'MP4 CORE', '770 FRAMES · +FASTSTART', '#26D6A6', 1.0, '1080P');
  const prismFace = new THREE.Mesh(
    new THREE.PlaneGeometry(0.88, 1.08),
    new THREE.MeshBasicMaterial({ map: mp4Tex })
  );
  prismFace.position.z = 0.105;
  mp4Core.add(prismFace);

  const rimFrame = new THREE.Mesh(
    new THREE.TorusGeometry(0.78, 0.022, 12, 64),
    new THREE.MeshBasicMaterial({ color: 0x26D6A6 })
  );
  mp4Core.add(rimFrame);

  const shardSpecs = [
    ['SHARD 00', 'FRAMES 000..192', '#38BDF8', -0.92, 0.92],
    ['SHARD 01', 'FRAMES 193..385', '#8B83FF', -0.32, 1.24],
    ['SHARD 02', 'FRAMES 386..577', '#F59E0B', 0.32, 1.24],
    ['SHARD 03', 'FRAMES 578..770', '#26D6A6', 0.92, 0.92],
  ];

  const shards = [];
  const beams = [];

  for (let i = 0; i < shardSpecs.length; i++) {
    const [t1, t2, col, sx, sy] = shardSpecs[i];
    const tex = makeCardTex(THREE, t1, t2, col, 0.88, 'RUN');
    const card = new THREE.Mesh(
      new THREE.PlaneGeometry(0.92, 0.46),
      new THREE.MeshBasicMaterial({ map: tex, side: THREE.DoubleSide })
    );
    card.position.set(sx, sy, -0.1);
    cloudGroup.add(card);
    shards.push({ card, sx, sy, i });

    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0, -0.82, 0.25),
      new THREE.Vector3(sx * 0.65, 0.28, 0.12),
      new THREE.Vector3(sx, sy - 0.12, -0.05),
      new THREE.Vector3(0, 0.08, 0.05),
    ]);
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(curve, 32, 0.013, 6, false),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.45 })
    );
    cloudGroup.add(tube);

    for (let k = 0; k < 2; k++) {
      const b = new THREE.Mesh(
        new THREE.SphereGeometry(0.05, 8, 8),
        new THREE.MeshBasicMaterial({ color: col })
      );
      cloudGroup.add(b);
      beams.push({ mesh: b, curve, offset: k * 0.5 + i * 0.18 });
    }
  }

  // --- QA GATE GROUP (Shot 11: 92/92 QA PASS ring + waveform + 3 verified cards) ---
  const qaGroup = new THREE.Group();
  group.add(qaGroup);

  const qaRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.06, 0.04, 16, 72),
    new THREE.MeshBasicMaterial({ color: 0x26D6A6 })
  );
  qaRing.position.set(0, 0.02, -0.08);
  qaGroup.add(qaRing);

  const wavePts = [];
  for (let i = 0; i <= 36; i++) {
    const x = -1.3 + (i / 36) * 2.6;
    const y = -0.82 + Math.sin(i * 0.55) * 0.12 + Math.cos(i * 1.1) * 0.06;
    wavePts.push(new THREE.Vector3(x, y, 0.22));
  }
  const waveCurve = new THREE.CatmullRomCurve3(wavePts);
  const waveTube = new THREE.Mesh(
    new THREE.TubeGeometry(waveCurve, 48, 0.024, 8, false),
    new THREE.MeshBasicMaterial({ color: 0x22D3EE })
  );
  qaGroup.add(waveTube);

  const qaSpecs = [
    ['AUDIO LUFS', '-14.0 LUFS · -1.7 dBTP', '#26D6A6', -0.68, 1.02],
    ['FFPROBE QA', '0 BLACK · 0 FREEZE', '#38BDF8', 0.68, 1.02],
    ['LOOP DHASH', '92 / 92 TESTS PASS', '#A78BFA', 0, -1.26],
  ];
  const qaBadges = qaSpecs.map(([h, s, c, x, y], idx) => {
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1.18, 0.56),
      new THREE.MeshBasicMaterial({ map: makeCardTex(THREE, h, s, c, 1.0, 'OK'), side: THREE.DoubleSide })
    );
    mesh.position.set(x, y, 0.22);
    qaGroup.add(mesh);
    return { mesh, x, y, idx };
  });

  function update(t, localT = 1.0, { phase = 'cloud' } = {}) {
    const isCloud = phase === 'cloud';
    cloudGroup.visible = isCloud;
    qaGroup.visible = !isCloud;

    mp4Core.rotation.y = Math.sin(t * 1.3) * 0.22;
    rimFrame.rotation.z = t * 0.9;

    if (isCloud) {
      phoneSlab.position.y = -1.08 + Math.sin(t * 2.5) * 0.04;
      shards.forEach(({ card, sx, sy, i }) => {
        const u = Math.min(1, Math.max(0, (localT - i * 0.14) / 0.35));
        const ease = 1 - Math.pow(1 - u, 3);
        card.scale.setScalar(Math.max(0.001, ease * 0.88));
        card.position.set(sx, sy + (1 - ease) * 0.45 + Math.sin(t * 2.2 + i) * 0.04, -0.1);
        card.lookAt(0, 0.02, 5.5);
      });
      for (const bm of beams) {
        const u = (bm.offset + t * 0.85) % 1;
        bm.curve.getPointAt(u, bm.mesh.position);
      }
      mp4Core.scale.setScalar(0.84 + 0.05 * Math.sin(t * 4.5));
    } else {
      mp4Core.scale.setScalar(0.92 + 0.04 * Math.sin(t * 6.0));
      const sweep = Math.min(1, Math.max(0.05, localT / 0.75));
      qaRing.scale.setScalar(0.68 + 0.32 * sweep);
      qaRing.rotation.z = -t * 1.1;
      qaBadges.forEach((b) => {
        const u = Math.min(1, Math.max(0, (localT - b.idx * 0.18) / 0.28));
        const c1 = 1.70158, c3 = c1 + 1;
        const pop = u <= 0 ? 0.001 : 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
        b.mesh.scale.setScalar(Math.max(0.001, pop));
        b.mesh.position.set(b.x, b.y + Math.sin(t * 2.4 + b.idx) * 0.03, 0.22);
      });
      waveTube.scale.x = Math.min(1, Math.max(0.05, localT / 0.65));
    }
  }

  update(0, 1.0, { phase: 'cloud' });
  return { group, update, META };
}
