/**
 * Core deterministic helpers, procedural CanvasTexture pack & scratch pools
 * Designed by threejs-architect & patched by design-critic (zero Date.now/Math.random in renderAt)
 */
export const DURATION = 54.0;
export const FPS = 30;
export const TOTAL_FRAMES = 1620;
export const TWO_PI = Math.PI * 2;
export const LOOP_OMEGA = TWO_PI / DURATION; // Integer harmonic base

export function createRng(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const clamp01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
export const lerp = (a, b, u) => a + (b - a) * u;

export function smoothstep(e0, e1, x) {
  const t = clamp01((x - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
}

export function smootherstep(e0, e1, x) {
  const t = clamp01((x - e0) / (e1 - e0));
  return t * t * t * (t * (t * 6 - 15) + 10);
}

export function pulse(a, b, c, d, x) {
  return smoothstep(a, b, x) * (1 - smoothstep(c, d, x));
}

export function createScratch(THREE) {
  return {
    m4: new THREE.Matrix4(),
    v1: new THREE.Vector3(),
    v2: new THREE.Vector3(),
    v3: new THREE.Vector3(),
    v4: new THREE.Vector3(),
    q: new THREE.Quaternion(),
    e: new THREE.Euler(),
    c1: new THREE.Color(),
    c2: new THREE.Color(),
  };
}

function makeCanvas(w, h) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  return c;
}

export function createTexturePack(THREE, rng) {
  // 1. Harappan burnt-brick albedo + bump (512x256, RepeatWrapping)
  const bAC = makeCanvas(512, 256);
  const bAX = bAC.getContext("2d");
  const bBC = makeCanvas(512, 256);
  const bBX = bBC.getContext("2d");
  bAX.fillStyle = "#1c2236";
  bAX.fillRect(0, 0, 512, 256);
  bBX.fillStyle = "#202020";
  bBX.fillRect(0, 0, 512, 256);

  const rows = 8, cols = 8;
  const bw = 512 / cols, bh = 256 / rows;
  for (let r = 0; r < rows; r++) {
    const off = (r % 2) * (bw * 0.5);
    for (let c = -1; c <= cols; c++) {
      const shade = Math.floor(rng() * 26);
      const red = 62 + shade;
      const grn = 48 + Math.floor(shade * 0.72);
      const blu = 58 + Math.floor(shade * 0.55);
      bAX.fillStyle = `rgb(${red},${grn},${blu})`;
      bAX.fillRect(c * bw + off + 2, r * bh + 2, bw - 4, bh - 4);
      const bump = 165 + Math.floor(rng() * 70);
      bBX.fillStyle = `rgb(${bump},${bump},${bump})`;
      bBX.fillRect(c * bw + off + 2, r * bh + 2, bw - 4, bh - 4);
    }
  }
  const brickAlbedo = new THREE.CanvasTexture(bAC);
  brickAlbedo.colorSpace = THREE.SRGBColorSpace;
  brickAlbedo.wrapS = brickAlbedo.wrapT = THREE.RepeatWrapping;
  brickAlbedo.repeat.set(4, 1.5);
  const brickBump = new THREE.CanvasTexture(bBC);
  brickBump.wrapS = brickBump.wrapT = THREE.RepeatWrapping;
  brickBump.repeat.set(4, 1.5);

  // 2. Harappan terracotta seal albedo (256x256)
  const sC = makeCanvas(256, 256);
  const sX = sC.getContext("2d");
  sX.fillStyle = "#9c5c3e";
  sX.fillRect(0, 0, 256, 256);
  sX.strokeStyle = "#4d2718";
  sX.lineWidth = 10;
  sX.strokeRect(14, 14, 228, 228);
  // Stylized geometric glyphs row
  sX.fillStyle = "#e8be8c";
  for (let i = 0; i < 5; i++) {
    sX.fillRect(38 + i * 38, 42, 18, 28);
  }
  // Minimalist bull silhouette
  sX.fillStyle = "#e8be8c";
  sX.beginPath();
  sX.ellipse(128, 152, 56, 30, 0, 0, TWO_PI);
  sX.fill();
  sX.fillRect(88, 174, 12, 34);
  sX.fillRect(156, 174, 12, 34);
  sX.beginPath();
  sX.arc(182, 132, 18, 0, TWO_PI);
  sX.fill();
  const sealAlbedo = new THREE.CanvasTexture(sC);
  sealAlbedo.colorSpace = THREE.SRGBColorSpace;

  // 3. Cached 128x128 radial circular sprite (shared by lamps & dust — ZERO square pixels!)
  const lC = makeCanvas(128, 128);
  const lX = lC.getContext("2d");
  const lG = lX.createRadialGradient(64, 64, 2, 64, 64, 62);
  lG.addColorStop(0.0, "rgba(255, 249, 219, 1.0)");
  lG.addColorStop(0.24, "rgba(255, 175, 52, 0.92)");
  lG.addColorStop(0.58, "rgba(255, 110, 12, 0.28)");
  lG.addColorStop(1.0, "rgba(255, 80, 0, 0.0)");
  lX.fillStyle = lG;
  lX.fillRect(0, 0, 128, 128);
  const radialSprite = new THREE.CanvasTexture(lC);
  radialSprite.colorSpace = THREE.SRGBColorSpace;

  // 4. Cached 256x256 haloGlow sprite (used for max 8 additive halos)
  const hC = makeCanvas(256, 256);
  const hX = hC.getContext("2d");
  const hG = hX.createRadialGradient(128, 128, 6, 128, 128, 124);
  hG.addColorStop(0.0, "rgba(255, 232, 168, 0.95)");
  hG.addColorStop(0.32, "rgba(255, 162, 52, 0.42)");
  hG.addColorStop(0.7, "rgba(210, 90, 24, 0.12)");
  hG.addColorStop(1.0, "rgba(0, 0, 0, 0.0)");
  hX.fillStyle = hG;
  hX.fillRect(0, 0, 256, 256);
  const haloGlow = new THREE.CanvasTexture(hC);
  haloGlow.colorSpace = THREE.SRGBColorSpace;

  // 5. Crisp Crescent Moon cutout (256x256)
  const mC = makeCanvas(256, 256);
  const mX = mC.getContext("2d");
  mX.clearRect(0, 0, 256, 256);
  mX.fillStyle = "#eef2ff";
  mX.beginPath();
  mX.arc(128, 128, 96, 0, TWO_PI);
  mX.fill();
  mX.globalCompositeOperation = "destination-out";
  mX.beginPath();
  mX.arc(90, 106, 82, 0, TWO_PI);
  mX.fill();
  mX.globalCompositeOperation = "source-over";
  const crescentMoon = new THREE.CanvasTexture(mC);
  crescentMoon.colorSpace = THREE.SRGBColorSpace;

  // 6. Backlit storm cloud bank (512x256, overlapping radial puffs)
  const cC = makeCanvas(512, 256);
  const cX = cC.getContext("2d");
  cX.clearRect(0, 0, 512, 256);
  for (let i = 0; i < 24; i++) {
    const cx = 64 + rng() * 384;
    const cy = 96 + rng() * 110;
    const rad = 46 + rng() * 72;
    const g = cX.createRadialGradient(cx, cy + rad * 0.2, 6, cx, cy, rad);
    g.addColorStop(0.0, i % 3 === 0 ? "rgba(255, 212, 118, 0.72)" : "rgba(205, 92, 28, 0.56)");
    g.addColorStop(0.55, "rgba(38, 30, 54, 0.72)");
    g.addColorStop(1.0, "rgba(18, 18, 34, 0.0)");
    cX.fillStyle = g;
    cX.beginPath();
    cX.arc(cx, cy, rad, 0, TWO_PI);
    cX.fill();
  }
  const cloudBank = new THREE.CanvasTexture(cC);
  cloudBank.colorSpace = THREE.SRGBColorSpace;

  return {
    brickAlbedo,
    brickBump,
    sealAlbedo,
    radialSprite,
    haloGlow,
    crescentMoon,
    cloudBank,
  };
}

export function disposeTexturePack(pack) {
  Object.values(pack).forEach((t) => t && t.dispose && t.dispose());
}
