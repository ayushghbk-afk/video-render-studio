#version 300 es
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
