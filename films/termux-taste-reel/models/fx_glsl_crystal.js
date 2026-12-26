// =====================================================================
// MODEL   : fx_glsl_crystal
// TYPE    : fx (GLSL3 iridescent displaced morph crystal + orbital FFT ring)
// LOOK    : pure deep obsidian ground, liquid thin-film cyan/coral shader crystal
//           driven by trigonometric surface displacement + 32 radial FFT bars.
// =====================================================================
export const META = { id: 'fx_glsl_crystal', type: 'fx' };

const CRYSTAL_FRAG_BODY = `
precision highp float;

in vec2 vUv;
in vec3 vNormalW;
in vec3 vViewPos;
out vec4 fragColor;

uniform float uTime;
uniform float uPulse;

vec3 palette(float t) {
  vec3 a = vec3(0.45, 0.42, 0.62);
  vec3 b = vec3(0.45, 0.42, 0.38);
  vec3 c = vec3(1.0, 1.0, 1.0);
  vec3 d = vec3(0.02, 0.28, 0.52);
  return a + b * cos(6.28318 * (c * t + d));
}

void main() {
  vec3 N = normalize(vNormalW);
  vec3 V = normalize(-vViewPos);
  float fresnel = pow(1.0 - max(dot(N, V), 0.0), 2.4);
  float bands = sin(vUv.y * 18.0 - uTime * 4.5 + sin(vUv.x * 12.0 + uTime * 2.2) * 1.4);
  float core = 0.5 + 0.5 * bands;
  vec3 irid = palette(fresnel * 0.85 + core * 0.35 + uTime * 0.14);
  vec3 accent = mix(vec3(0.05, 0.92, 0.84), vec3(1.0, 0.36, 0.14), smoothstep(-0.3, 0.8, bands));
  vec3 col = mix(vec3(0.06, 0.09, 0.16), irid, 0.55 + 0.35 * fresnel);
  col += accent * (0.28 + 0.55 * fresnel) * (0.85 + 0.35 * uPulse);
  fragColor = vec4(col, 1.0);
}
`;

const CRYSTAL_VERT_BODY = `
precision highp float;

out vec2 vUv;
out vec3 vNormalW;
out vec3 vViewPos;

uniform float uTime;
uniform float uPulse;

float waveDisp(vec3 p, float t) {
  float w1 = sin(p.x * 3.8 + t * 3.1) * cos(p.y * 3.5 - t * 2.7) * sin(p.z * 3.6 + t * 2.3);
  float w2 = sin(p.y * 6.4 - t * 4.2 + p.x * 2.1) * 0.38;
  return (w1 + w2) * (0.14 + 0.09 * uPulse);
}

void main() {
  vUv = uv;
  float eps = 0.02;
  vec3 p0 = position + normal * waveDisp(position, uTime);
  vec3 px = position + vec3(eps, 0.0, 0.0);
  vec3 py = position + vec3(0.0, eps, 0.0);
  vec3 pz = position + vec3(0.0, 0.0, eps);

  float d0 = waveDisp(position, uTime);
  vec3 grad = vec3(
    waveDisp(px, uTime) - d0,
    waveDisp(py, uTime) - d0,
    waveDisp(pz, uTime) - d0
  ) / eps;
  vec3 dispNorm = normalize(normal - grad * 0.48);

  vNormalW = normalize(normalMatrix * dispNorm);
  vec4 mv = modelViewMatrix * vec4(p0, 1.0);
  vViewPos = mv.xyz;
  gl_Position = projectionMatrix * mv;
}
`;

export function build(THREE, { fragSrc = null } = {}) {
  const group = new THREE.Group();
  group.name = 'fx_glsl_crystal';

  const fragClean = fragSrc
    ? fragSrc.replace(/^\s*#version\s+300\s+es\s*\n/, '')
    : CRYSTAL_FRAG_BODY;

  const crystalMat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    uniforms: {
      uTime: { value: 0 },
      uPulse: { value: 0.5 },
    },
    vertexShader: CRYSTAL_VERT_BODY,
    fragmentShader: fragClean,
  });

  const crystalGeo = new THREE.IcosahedronGeometry(1.12, 5);
  const crystal = new THREE.Mesh(crystalGeo, crystalMat);
  crystal.position.set(0, 0.05, 0);
  group.add(crystal);

  const ring1 = new THREE.Mesh(
    new THREE.TorusGeometry(1.56, 0.022, 12, 96),
    new THREE.MeshBasicMaterial({ color: 0x22D3EE, transparent: true, opacity: 0.85 })
  );
  ring1.rotation.set(1.15, 0.28, 0);
  group.add(ring1);

  const ring2 = new THREE.Mesh(
    new THREE.TorusGeometry(1.78, 0.018, 12, 96),
    new THREE.MeshBasicMaterial({ color: 0xFF6B4A, transparent: true, opacity: 0.72 })
  );
  ring2.rotation.set(-0.92, 0.55, 0.4);
  group.add(ring2);

  const barGroup = new THREE.Group();
  barGroup.rotation.set(0.38, 0, -0.18);
  group.add(barGroup);

  const barCount = 32;
  const bars = [];
  const barGeo = new THREE.BoxGeometry(0.065, 1.0, 0.065);
  for (let i = 0; i < barCount; i++) {
    const a = (i / barCount) * Math.PI * 2;
    const isWarm = i % 4 === 0;
    const m = new THREE.Mesh(
      barGeo,
      new THREE.MeshBasicMaterial({ color: isWarm ? 0xFF6B4A : 0x26D6A6, transparent: true, opacity: 0.9 })
    );
    m.position.set(Math.cos(a) * 1.98, 0, Math.sin(a) * 1.98);
    m.lookAt(0, 0, 0);
    barGroup.add(m);
    bars.push({ mesh: m, a, i });
  }

  function update(t, localT = 1.0) {
    const pulse = 0.5 + 0.5 * Math.sin(localT * 6.2);
    crystalMat.uniforms.uTime.value = t * 1.15;
    crystalMat.uniforms.uPulse.value = pulse;

    crystal.rotation.y = t * 0.55;
    crystal.rotation.x = Math.sin(t * 0.8) * 0.25;

    ring1.rotation.z = t * 1.1;
    ring2.rotation.z = -t * 0.85;
    barGroup.rotation.y = t * 0.42;

    for (const b of bars) {
      const h = 0.18 + Math.abs(Math.sin(t * 6.5 + b.i * 0.42) * Math.cos(t * 3.1 - b.i * 0.21)) * 0.92;
      b.mesh.scale.y = h;
    }
  }

  update(0, 0.8);
  return { group, update, META };
}
