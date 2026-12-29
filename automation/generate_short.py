#!/usr/bin/env python3
"""
Multi-slot 3D YouTube Shorts generator for video-render-studio.
Generates a visually distinct Three.js scene, synthesized stereo audio,
Pillow HUD overlay, synced English SRT captions, and YouTube metadata.json
for one of 5 automation slots: trends, gaming, science, horror, story.
"""

import argparse
import base64
import functools
import http.server
import io
import json
import math
import os
import re
import socketserver
import subprocess
import sys
import threading
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
SLOTS_PATH = ROOT / "slots.json"


def hex_to_rgb(h: str, default=(0, 245, 212)):
    h = (h or "").strip().lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except ValueError:
            pass
    return default


def hex_to_int(h: str, default=0x00F5D4) -> int:
    r, g, b = hex_to_rgb(h)
    return (r << 16) | (g << 8) | b


def load_font(size: int):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def clean_text(s: str, max_len: int = 44) -> str:
    s = re.sub(r"[^\x20-\x7E]", "", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def format_views(v) -> str:
    try:
        n = int(v)
    except Exception:
        return ""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M views"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K views"
    return f"{n} views"


def srt_time(sec: float) -> str:
    sec = max(0.0, sec)
    ms = int(round((sec - int(sec)) * 1000))
    total = int(sec)
    if ms == 1000:
        total += 1
        ms = 0
    s = total % 60
    m = (total // 60) % 60
    h = total // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(segments) -> str:
    lines = []
    for idx, (t0, t1, text) in enumerate(segments, 1):
        lines.append(str(idx))
        lines.append(f"{srt_time(t0)} --> {srt_time(t1)}")
        lines.append(text.strip())
        lines.append("")
    return "\n".join(lines).strip() + "\n"


ALLOWED_MODES = {
    "trends": ["countdown"],
    "gaming": ["highway", "crystals", "corridor", "tunnel", "arena"],
    "science": ["wave", "layers", "matrix", "turbine", "orbit"],
    "horror": ["doors", "hall", "stairs"],
    "story": ["cosmos", "monolith"],
}


def valid_hex(h: str, fallback: str) -> str:
    s = str(h or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s
    return fallback


def pick_topic(slot_cfg: dict, topic_id: str, payload: dict) -> dict:
    slot_id = slot_cfg["id"]
    topics = slot_cfg.get("topics") or []
    allowed = ALLOWED_MODES.get(slot_id, ["countdown"])

    # Prefer live AI-invented topic when provided by the autonomous Worker brain
    ai = payload.get("aiTopic")
    if isinstance(ai, dict) and ai.get("label"):
        pal_raw = ai.get("palette") if isinstance(ai.get("palette"), list) else []
        def_acc = slot_cfg.get("accent", "#00f5d4")
        def_bg = slot_cfg.get("bg", "#060913")
        palette = [
            valid_hex(pal_raw[0] if len(pal_raw) > 0 else "", def_acc),
            valid_hex(pal_raw[1] if len(pal_raw) > 1 else "", "#38bdf8"),
            valid_hex(pal_raw[2] if len(pal_raw) > 2 else "", def_bg),
        ]
        mode = ai.get("mode") if ai.get("mode") in allowed else allowed[0]
        if slot_id == "trends":
            items = payload.get("trends") or ai.get("items") or []
            if items:
                return {
                    "id": str(ai.get("id") or topic_id or "ai-viral-recap")[:48],
                    "label": clean_text(ai.get("label"), 70),
                    "hook": clean_text(ai.get("hook") or "TOP 6 VIRAL NOW", 28),
                    "badge": clean_text(ai.get("badge") or "LIVE TRENDING // IN + US", 30),
                    "palette": palette,
                    "mode": "countdown",
                    "items": items[:6],
                    "tags": [clean_text(t, 24).replace(" ", "") for t in (ai.get("tags") or []) if t][:12] or ["trending", "viral", "youtube", "shorts"],
                    "customTitle": str(ai.get("title") or "").strip()[:100],
                    "customDescIntro": str(ai.get("descIntro") or "").strip()[:280],
                    "customComment": str(ai.get("comment") or "").strip()[:260],
                }
        else:
            beats = [clean_text(b, 32) for b in (ai.get("beats") or []) if str(b).strip()][:4]
            if len(beats) < 3:
                beats = [clean_text(ai.get("hook") or ai.get("label"), 28), clean_text(ai.get("label"), 28), "WAIT FOR THE END"]
            return {
                "id": re.sub(r"[^a-zA-Z0-9_-]", "-", str(ai.get("id") or topic_id or f"ai-{slot_id}"))[:48],
                "label": clean_text(ai.get("label"), 72),
                "hook": clean_text(ai.get("hook") or beats[0], 28),
                "badge": clean_text(ai.get("badge") or slot_cfg["label"].upper(), 28),
                "beats": beats,
                "palette": palette,
                "mode": mode,
                "tags": [clean_text(t, 24).replace(" ", "").lower() for t in (ai.get("tags") or []) if t][:12] or [slot_id, "shorts", "3d"],
                "customTitle": str(ai.get("title") or "").strip()[:100],
                "customDescIntro": str(ai.get("descIntro") or "").strip()[:280],
                "customComment": str(ai.get("comment") or "").strip()[:260],
            }

    if topic_id:
        for t in topics:
            if t.get("id") == topic_id:
                return dict(t)
    if slot_id == "trends":
        items = payload.get("trends") or []
        if not items:
            items = [
                {"title": "AI Agents Build Full Apps In Minutes", "views": 2400000, "region": "GLOBAL"},
                {"title": "Unreal Engine 6 Lighting Demo", "views": 1900000, "region": "US"},
                {"title": "Next-Gen Handheld Console Leaks", "views": 1500000, "region": "IN"},
                {"title": "Autonomous Humanoid Robot Sprint", "views": 1200000, "region": "US"},
                {"title": "Record-Breaking Solar Cell Efficiency", "views": 940000, "region": "IN"},
                {"title": "Deep Sea Glowing Creature Discovery", "views": 880000, "region": "GLOBAL"},
            ]
        return {
            "id": payload.get("topicId") or "live-viral-recap",
            "label": payload.get("label") or "Top 6 VIRAL Trends on YouTube Right Now",
            "hook": "TOP 6 VIRAL NOW",
            "badge": "LIVE TRENDING // IN + US",
            "palette": ["#00f5d4", "#ff2a85", "#060913"],
            "mode": "countdown",
            "items": items[:6],
            "tags": ["trending", "viral", "youtube", "top6", "shorts", "news", "3d"],
        }
    return dict(topics[0])


def build_html(width: int, height: int, dur: float, style: str, topic: dict) -> str:
    pal = topic.get("palette") or ["#00f5d4", "#38bdf8", "#060913"]
    c1 = hex_to_int(pal[0], 0x00F5D4)
    c2 = hex_to_int(pal[1], 0x38BDF8)
    cbg = hex_to_int(pal[2], 0x060913)
    mode = topic.get("mode", "countdown")
    cfg = json.dumps({
        "W": width,
        "H": height,
        "DUR": dur,
        "style": style,
        "mode": mode,
        "c1": c1,
        "c2": c2,
        "cbg": cbg,
    })

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  html, body {{ margin: 0; padding: 0; overflow: hidden; background: {pal[2]}; width: {width}px; height: {height}px; }}
  canvas {{ display: block; width: {width}px; height: {height}px; }}
</style>
</head>
<body>
<script type="importmap">
{{ "imports": {{ "three": "https://cdn.jsdelivr.net/npm/three@0.172.0/build/three.module.js" }} }}
</script>
<script type="module">
import * as THREE from 'three';

const CFG = {cfg};
const W = CFG.W, H = CFG.H, DUR = CFG.DUR;
const renderer = new THREE.WebGLRenderer({{ antialias: true, preserveDrawingBuffer: true }});
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.18;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(CFG.cbg);
scene.fog = new THREE.FogExp2(CFG.cbg, CFG.style === 'horror' ? 0.13 : 0.032);
const cam = new THREE.PerspectiveCamera(CFG.style === 'gaming' ? 62 : 48, W / H, 0.1, 120);

const m1 = new THREE.MeshStandardMaterial({{ color: CFG.c1, emissive: CFG.c1, emissiveIntensity: 0.75, roughness: 0.25, metalness: 0.6 }});
const m2 = new THREE.MeshStandardMaterial({{ color: CFG.c2, emissive: CFG.c2, emissiveIntensity: 0.55, roughness: 0.3, metalness: 0.5 }});
const darkMat = new THREE.MeshStandardMaterial({{ color: 0x101624, roughness: 0.65, metalness: 0.35 }});
const edgeMat = new THREE.LineBasicMaterial({{ color: CFG.c1, transparent: true, opacity: 0.55 }});

function withEdge(mesh) {{
  mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, 24), edgeMat));
  return mesh;
}}

// Shared dynamic lights
const keyLight = new THREE.DirectionalLight(0xffffff, CFG.style === 'horror' ? 0.4 : 2.0);
keyLight.position.set(6, 12, 10);
scene.add(keyLight);
const rimA = new THREE.PointLight(CFG.c1, CFG.style === 'horror' ? 14 : 30, 35, 1.4);
rimA.position.set(-4, 4, 4);
scene.add(rimA);
const rimB = new THREE.PointLight(CFG.c2, CFG.style === 'horror' ? 4 : 24, 35, 1.4);
rimB.position.set(4, 2, -4);
scene.add(rimB);
scene.add(new THREE.HemisphereLight(CFG.c1, CFG.cbg, CFG.style === 'horror' ? 0.25 : 0.85));

// Star/dust particle field
const pCount = CFG.style === 'horror' ? 180 : 420;
const pPos = new Float32Array(pCount * 3);
for (let i = 0; i < pCount; i++) {{
  pPos[i * 3] = (Math.sin(i * 12.9898) * 43758.5453 % 1) * 18 - 9;
  pPos[i * 3 + 1] = Math.abs(Math.sin(i * 78.233) * 43758.5453 % 1) * 16 - 2;
  pPos[i * 3 + 2] = (Math.sin(i * 39.425) * 43758.5453 % 1) * 40 - 25;
}}
const pGeo = new THREE.BufferGeometry();
pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
const particles = new THREE.Points(pGeo, new THREE.PointsMaterial({{ color: CFG.c1, size: 0.08, transparent: true, opacity: 0.7 }}));
scene.add(particles);

const items = [];
let hero = new THREE.Group();
scene.add(hero);
let flash = null;
let entity = null;
let eyeL = null, eyeR = null, mouth = null;

if (CFG.style === 'trends') {{
  const grid = new THREE.GridHelper(48, 32, CFG.c1, CFG.c2);
  grid.position.y = -2.0;
  scene.add(grid);
  for (let i = 0; i < 6; i++) {{
    const tower = new THREE.Group();
    const h = 1.4 + (5 - i) * 0.55;
    const bar = withEdge(new THREE.Mesh(new THREE.BoxGeometry(1.15, h, 1.15), i % 2 === 0 ? m1 : m2));
    bar.position.y = h / 2 - 2.0;
    tower.add(bar);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.95, 0.05, 10, 32), new THREE.MeshBasicMaterial({{ color: i % 2 === 0 ? CFG.c2 : CFG.c1 }}));
    ring.rotation.x = Math.PI / 2;
    ring.position.y = h - 1.75;
    tower.add(ring);
    const angle = (i / 6) * Math.PI * 2;
    tower.position.set(Math.cos(angle) * 3.6, 0, Math.sin(angle) * 3.6);
    hero.add(tower);
    items.push({{ tower, ring, bar, i }});
  }}
  const core = withEdge(new THREE.Mesh(new THREE.OctahedronGeometry(0.95, 0), new THREE.MeshStandardMaterial({{ color: 0xffffff, emissive: CFG.c1, emissiveIntensity: 1.2, roughness: 0.15, metalness: 0.8 }})));
  core.position.y = 1.5;
  hero.add(core);
  items.push({{ core }});
}} else if (CFG.style === 'gaming') {{
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 120), new THREE.MeshStandardMaterial({{ color: CFG.cbg, roughness: 0.35, metalness: 0.7 }}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -1.6;
  scene.add(floor);
  const grid = new THREE.GridHelper(100, 48, CFG.c1, CFG.c2);
  grid.position.y = -1.58;
  scene.add(grid);
  const count = CFG.mode === 'crystals' ? 28 : 20;
  for (let i = 0; i < count; i++) {{
    let mesh;
    if (CFG.mode === 'tunnel') {{
      mesh = new THREE.Mesh(new THREE.TorusGeometry(4.2, 0.12, 8, i % 2 === 0 ? 6 : 32), i % 2 === 0 ? m1 : m2);
      mesh.position.set(0, 1.2, -i * 3.8);
    }} else if (CFG.mode === 'crystals') {{
      mesh = withEdge(new THREE.Mesh(new THREE.OctahedronGeometry(0.55 + (i % 3) * 0.25, 0), i % 2 === 0 ? m1 : m2));
      const side = i % 2 === 0 ? -1 : 1;
      mesh.position.set(side * (2.2 + (i % 4) * 0.75), -0.4 + (i % 5) * 0.7, -i * 3.0);
    }} else if (CFG.mode === 'corridor') {{
      mesh = new THREE.Mesh(new THREE.BoxGeometry(0.5, 4.6, 2.2), i % 2 === 0 ? m1 : m2);
      mesh.position.set((i % 2 === 0 ? -1 : 1) * 3.2, 0.7, -i * 3.8);
    }} else if (CFG.mode === 'arena') {{
      mesh = withEdge(new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.5, 5.2, 6), i % 2 === 0 ? m1 : m2));
      const side = i % 2 === 0 ? -1 : 1;
      mesh.position.set(side * 3.8, 1.0, -i * 3.6);
    }} else {{
      mesh = withEdge(new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.22, 2.8), i % 2 === 0 ? m1 : m2));
      mesh.position.set((i % 3 - 1) * 2.2, -1.2 + Math.sin(i) * 0.15, -i * 3.8);
    }}
    hero.add(mesh);
    items.push({{ mesh, baseZ: mesh.position.z, i }});
  }}
  const speeder = withEdge(new THREE.Mesh(new THREE.ConeGeometry(0.55, 2.0, 4), new THREE.MeshStandardMaterial({{ color: 0xffffff, emissive: CFG.c2, emissiveIntensity: 0.9, metalness: 0.9, roughness: 0.1 }})));
  speeder.rotation.x = -Math.PI / 2;
  speeder.position.set(0, -0.35, -1.2);
  scene.add(speeder);
  items.push({{ speeder }});
}} else if (CFG.style === 'science') {{
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(36, 36), new THREE.MeshStandardMaterial({{ color: 0x0a1628, roughness: 0.5, metalness: 0.4 }}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -2.4;
  scene.add(floor);
  const layers = CFG.mode === 'matrix' ? 16 : 6;
  for (let i = 0; i < layers; i++) {{
    let obj;
    if (CFG.mode === 'turbine') {{
      obj = new THREE.Group();
      const ring = new THREE.Mesh(new THREE.TorusGeometry(1.75 - i * 0.14, 0.08, 12, 32), i % 2 === 0 ? m1 : m2);
      obj.add(ring);
      for (let b = 0; b < 8; b++) {{
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.25, 0.06), darkMat);
        const a = (b / 8) * Math.PI * 2;
        blade.position.set(Math.cos(a) * 0.72, Math.sin(a) * 0.72, 0);
        blade.rotation.z = a + 0.35;
        obj.add(blade);
      }}
      obj.position.z = (i - layers / 2) * 0.7;
    }} else if (CFG.mode === 'orbit') {{
      obj = new THREE.Mesh(new THREE.TorusGeometry(1.2 + i * 0.36, 0.045, 10, 48), i % 2 === 0 ? m1 : m2);
      obj.rotation.x = Math.PI / 2 + i * 0.32;
      obj.rotation.y = i * 0.48;
      const node = new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), i % 2 === 0 ? m2 : m1);
      node.position.x = 1.2 + i * 0.36;
      obj.add(node);
    }} else if (CFG.mode === 'wave') {{
      obj = withEdge(new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.05, 0.28, 24), i % 2 === 0 ? m1 : m2));
      obj.position.y = (i - layers / 2) * 0.55;
    }} else if (CFG.mode === 'matrix') {{
      const row = Math.floor(i / 4), col = i % 4;
      obj = withEdge(new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.28, 0.68), (row + col) % 2 === 0 ? m1 : m2));
      obj.position.set((col - 1.5) * 0.95, 0, (row - 1.5) * 0.95);
    }} else {{
      obj = withEdge(new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.22, 1.75), i % 2 === 0 ? m1 : m2));
      obj.position.y = (i - layers / 2) * 0.42;
    }}
    hero.add(obj);
    items.push({{ obj, i, baseY: obj.position.y, baseZ: obj.position.z }});
  }}
  const core = new THREE.Mesh(new THREE.IcosahedronGeometry(0.58, 1), new THREE.MeshStandardMaterial({{ color: 0xffffff, emissive: CFG.c1, emissiveIntensity: 1.4, roughness: 0.1 }}));
  hero.add(core);
  items.push({{ core }});
}} else if (CFG.style === 'horror') {{
  flash = new THREE.SpotLight(0xeef6ff, 34, 24, Math.PI / 5, 0.48);
  flash.position.set(0.18, 1.2, 4.0);
  scene.add(flash);
  scene.add(flash.target);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(24, 34), new THREE.MeshStandardMaterial({{ color: 0x161414, roughness: 0.9 }}));
  floor.rotation.x = -Math.PI / 2;
  scene.add(floor);
  // Corridor/doorway geometry
  const leftW = new THREE.Mesh(new THREE.BoxGeometry(0.4, 6, 20), new THREE.MeshStandardMaterial({{ color: 0x14151a, roughness: 0.95 }}));
  leftW.position.set(-2.5, 3, -5);
  const rightW = leftW.clone();
  rightW.position.x = 2.5;
  scene.add(leftW, rightW);
  for (let i = 0; i < 6; i++) {{
    const beam = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.25, 0.28), new THREE.MeshStandardMaterial({{ color: 0x1d1c22, roughness: 0.85 }}));
    beam.position.set(0, 4.8, -i * 3.0);
    scene.add(beam);
  }}
  if (CFG.mode === 'doors') {{
    const dL = new THREE.Mesh(new THREE.BoxGeometry(1.5, 4.2, 0.18), new THREE.MeshStandardMaterial({{ color: 0x222026, roughness: 0.7 }}));
    dL.position.set(-0.95, 2.1, -4.0);
    const dR = dL.clone();
    dR.position.x = 0.95;
    scene.add(dL, dR);
    items.push({{ dL, dR }});
  }} else if (CFG.mode === 'stairs') {{
    for (let s = 0; s < 10; s++) {{
      const step = new THREE.Mesh(new THREE.BoxGeometry(4.4, 0.35, 0.75), new THREE.MeshStandardMaterial({{ color: 0x1c191a, roughness: 0.9 }}));
      step.position.set(0, 0.2 + s * 0.35, -1.5 - s * 0.85);
      scene.add(step);
    }}
  }}
  // Lurking entity
  entity = new THREE.Group();
  entity.position.set(0, 1.85, -7.2);
  const pale = new THREE.MeshStandardMaterial({{ color: 0xc2c6c0, roughness: 0.85 }});
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.46, 18, 16), pale);
  head.scale.set(0.88, 1.12, 0.78);
  entity.add(head);
  const eyeMat = new THREE.MeshBasicMaterial({{ color: CFG.c1 }});
  eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.068, 10, 10), eyeMat);
  eyeL.position.set(-0.15, 0.08, 0.36);
  eyeR = eyeL.clone();
  eyeR.position.x = 0.15;
  entity.add(eyeL, eyeR);
  mouth = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.08, 0.05), new THREE.MeshBasicMaterial({{ color: 0x010101 }}));
  mouth.position.set(0, -0.15, 0.36);
  entity.add(mouth);
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.52, 2.2, 12), new THREE.MeshStandardMaterial({{ color: 0x08080c, roughness: 0.95 }}));
  body.position.y = -1.45;
  entity.add(body);
  scene.add(entity);
}} else {{
  // Story / history / philosophy
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({{ color: 0x0e0c18, roughness: 0.45, metalness: 0.5 }}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -2.2;
  scene.add(floor);
  if (CFG.mode === 'cosmos') {{
    const sun = new THREE.Mesh(new THREE.SphereGeometry(1.05, 32, 32), new THREE.MeshStandardMaterial({{ color: CFG.c1, emissive: CFG.c1, emissiveIntensity: 1.5, roughness: 0.2 }}));
    hero.add(sun);
    for (let i = 0; i < 5; i++) {{
      const orbit = new THREE.Mesh(new THREE.TorusGeometry(1.8 + i * 0.65, 0.028, 10, 64), new THREE.MeshBasicMaterial({{ color: i % 2 === 0 ? CFG.c1 : CFG.c2, transparent: true, opacity: 0.7 }}));
      orbit.rotation.x = Math.PI / 2 + i * 0.22;
      const planet = new THREE.Mesh(new THREE.SphereGeometry(0.16 + (i % 3) * 0.08, 18, 18), i % 2 === 0 ? m2 : m1);
      planet.position.x = 1.8 + i * 0.65;
      orbit.add(planet);
      hero.add(orbit);
      items.push({{ orbit, i }});
    }}
  }} else {{
    const mono = withEdge(new THREE.Mesh(new THREE.BoxGeometry(1.35, 3.8, 0.45), new THREE.MeshStandardMaterial({{ color: 0x161422, emissive: CFG.c1, emissiveIntensity: 0.22, roughness: 0.2, metalness: 0.85 }})));
    mono.position.y = 0.2;
    hero.add(mono);
    for (let i = 0; i < 4; i++) {{
      const halo = new THREE.Mesh(new THREE.TorusGeometry(1.5 + i * 0.45, 0.038, 10, 56), i % 2 === 0 ? m1 : m2);
      halo.position.y = 0.3;
      hero.add(halo);
      items.push({{ halo, i }});
    }}
  }}
}}

window.renderAt = function(t) {{
  const p = Math.min(1, Math.max(0, t / DUR));
  particles.rotation.y = t * 0.06;

  if (CFG.style === 'trends') {{
    const a = p * Math.PI * 2.2 + 0.4;
    cam.position.set(Math.sin(a) * 8.6, 2.8 + Math.sin(t * 0.9) * 0.6, Math.cos(a) * 8.6);
    cam.lookAt(0, 0.35, 0);
    items.forEach((it) => {{
      if (it.core) {{ it.core.rotation.y = t * 1.4; it.core.rotation.x = t * 0.9; it.core.position.y = 1.6 + Math.sin(t * 2.2) * 0.25; }}
      if (it.ring) {{ it.ring.rotation.z = t * (0.9 + it.i * 0.15); const s = 1 + Math.sin(t * 3 + it.i) * 0.08; it.ring.scale.set(s, s, s); }}
    }});
  }} else if (CFG.style === 'gaming') {{
    const speed = 15.0;
    cam.position.set(Math.sin(t * 2.1) * 0.65, 0.85 + Math.sin(t * 4.2) * 0.12, 3.6);
    cam.lookAt(Math.sin(t * 1.6) * 0.45, 0.2, -16);
    cam.rotation.z = Math.sin(t * 2.1) * -0.055;
    items.forEach((it) => {{
      if (it.speeder) {{
        it.speeder.position.x = Math.sin(t * 2.3) * 0.55;
        it.speeder.position.y = -0.35 + Math.sin(t * 5.0) * 0.08;
        it.speeder.rotation.z = Math.cos(t * 2.3) * -0.22;
      }} else if (it.mesh) {{
        const span = CFG.mode === 'crystals' ? 84 : 76;
        let z = ((it.baseZ + t * speed) % span);
        if (z > 6) z -= span;
        it.mesh.position.z = z;
        if (CFG.mode === 'crystals' || CFG.mode === 'tunnel') it.mesh.rotation.z = t * 0.7 + it.i * 0.2;
      }}
    }});
    rimA.intensity = 28 + Math.sin(t * 12) * 10;
  }} else if (CFG.style === 'science') {{
    const a = t * 0.65 + 0.45;
    cam.position.set(Math.sin(a) * 6.8, 1.85 + Math.sin(t * 0.8) * 0.7, Math.cos(a) * 6.8);
    cam.lookAt(0, 0, 0);
    const explode = Math.sin(p * Math.PI) * 1.15;
    items.forEach((it) => {{
      if (it.core) {{ it.core.rotation.y = t * 1.8; it.core.scale.setScalar(1 + Math.sin(t * 4) * 0.08); }}
      else if (CFG.mode === 'turbine') {{ it.obj.rotation.z = t * (it.i % 2 === 0 ? 3.2 : -2.6); it.obj.position.z = it.baseZ * (1 + explode * 0.8); }}
      else if (CFG.mode === 'orbit') {{ it.obj.rotation.z = t * (0.8 + it.i * 0.25); it.obj.rotation.y = t * 0.4 + it.i * 0.45; }}
      else if (CFG.mode === 'matrix') {{ it.obj.position.y = Math.sin(t * 3.0 + it.i * 0.6) * 0.45; }}
      else {{ it.obj.position.y = it.baseY * (1 + explode * 0.9); it.obj.rotation.y = t * 0.35; }}
    }});
  }} else if (CFG.style === 'horror') {{
    const scareAt = DUR * 0.74;
    if (t < scareAt) {{
      const hp = t / scareAt;
      cam.position.set(Math.sin(t * 1.4) * 0.08, 1.65 + Math.sin(t * 3.1) * 0.04, 4.2 - hp * 2.2);
      cam.lookAt(Math.sin(t * 0.8) * 0.15, 1.75, -5.0);
      flash.position.set(cam.position.x + 0.14, cam.position.y - 0.1, cam.position.z);
      flash.target.position.set(Math.sin(t * 0.9) * 0.4, 1.65, -5.5);
      flash.intensity = (t > scareAt * 0.45 && Math.sin(t * 34) > 0.74) ? 2 : 34;
      eyeL.visible = eyeR.visible = t > scareAt * 0.52;
      entity.position.z = -7.2 + hp * 2.1;
      rimA.intensity = t > scareAt * 0.65 ? 24 : 5;
      if (items[0] && items[0].dL) {{
        const gap = Math.max(0, (hp - 0.25) * 1.05);
        items[0].dL.position.x = -0.95 - gap;
        items[0].dR.position.x = 0.95 + gap;
      }}
    }} else {{
      const jt = Math.min(1, (t - scareAt) / 0.18);
      const sx = Math.sin(t * 110) * 0.16, sy = Math.cos(t * 95) * 0.14;
      cam.position.set(sx, 1.72 + sy, 2.0);
      cam.lookAt(0, 1.75, -1.0);
      entity.position.set(sx * 0.25, 1.82 + sy * 0.25, -4.5 + jt * 5.65);
      eyeL.scale.setScalar(2.3);
      eyeR.scale.setScalar(2.3);
      eyeL.material.color.setHex(0xffffff);
      mouth.scale.set(1.6, 4.4, 1);
      rimA.intensity = 65;
      flash.intensity = 45;
    }}
  }} else {{
    const a = t * 0.42 + 0.35;
    cam.position.set(Math.sin(a) * 7.2, 1.35 + Math.sin(t * 0.6) * 0.55, Math.cos(a) * 7.2);
    cam.lookAt(0, 0.25, 0);
    items.forEach((it) => {{
      if (it.orbit) {{ it.orbit.rotation.z = t * (0.45 + it.i * 0.18); it.orbit.rotation.y = t * 0.22; }}
      if (it.halo) {{ it.halo.rotation.x = t * (0.35 + it.i * 0.12); it.halo.rotation.y = t * 0.28 + it.i; }}
    }});
  }}
  renderer.render(scene, cam);
}};

window.renderAt(0);
window.__READY__ = true;
</script>
</body>
</html>
"""


def synth_audio(path: Path, dur: float, style: str, seed: int = 42):
    sr = 48000
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    rng = np.random.default_rng(seed)

    if style == "horror":
        scare_t = dur * 0.74
        drone = np.sin(2 * np.pi * 36 * t) * 0.24 + np.sin(2 * np.pi * 55 * t) * 0.14
        hb = np.exp(-((t * 1.65) % 1.0) * 18.0) * np.sin(2 * np.pi * 50 * t) * 0.28 * (t < scare_t)
        m = t >= scare_t
        dt = np.maximum(0.0, t - scare_t)
        shriek = (
            np.sin(2 * np.pi * 392 * dt) * 0.34
            + np.sin(2 * np.pi * 415 * dt) * 0.34
            + np.sin(2 * np.pi * 830 * dt) * 0.22
            + rng.standard_normal(n) * 0.28
        ) * np.exp(-dt * 1.3) * m
        sub = np.sin(2 * np.pi * (92 * np.exp(-dt * 6) + 28) * dt) * np.exp(-dt * 2.0) * 0.65 * m
        left = drone + hb + shriek + sub
        right = drone * 0.95 + hb + shriek * 0.92 + sub
    elif style == "gaming":
        bpm = 132.0
        beat = (t * bpm / 60.0) % 1.0
        kick = np.exp(-beat * 14.0) * np.sin(2 * np.pi * (140 * np.exp(-beat * 18) + 46) * beat) * 0.52
        notes = np.array([110.0, 110.0, 130.81, 146.83, 110.0, 164.81, 146.83, 130.81])
        idx = (np.floor(t * bpm / 30.0).astype(int)) % len(notes)
        bass = np.tanh(np.sin(2 * np.pi * notes[idx] * t) * 2.2) * 0.22
        hat = rng.standard_normal(n) * np.exp(-((t * bpm / 15.0) % 1.0) * 32.0) * 0.08
        left = kick + bass + hat
        right = kick + bass * 0.96 - hat * 0.8
    elif style == "science":
        chord_hz = [220.0, 261.63, 329.63, 392.0, 440.0]
        step = (np.floor(t * 2.5).astype(int)) % len(chord_hz)
        env = np.exp(-((t * 2.5) % 1.0) * 4.5)
        arp = np.sin(2 * np.pi * np.array(chord_hz)[step] * t) * env * 0.22
        pad = np.sin(2 * np.pi * 110.0 * t) * 0.14 + np.sin(2 * np.pi * 164.81 * t) * 0.10
        sweep = np.sin(2 * np.pi * (200 + 350 * (t / dur)) * t) * 0.04
        left = arp + pad + sweep
        right = arp * 0.9 + pad + sweep * 1.1
    elif style == "trends":
        bpm = 124.0
        beat = (t * bpm / 60.0) % 1.0
        kick = np.exp(-beat * 12.0) * np.sin(2 * np.pi * (120 * np.exp(-beat * 16) + 48) * beat) * 0.42
        arp_hz = np.array([261.63, 329.63, 392.0, 523.25, 392.0, 440.0])
        idx = (np.floor(t * 3.0).astype(int)) % len(arp_hz)
        synth = np.sin(2 * np.pi * arp_hz[idx] * t) * np.exp(-((t * 3.0) % 1.0) * 5.0) * 0.20
        left = kick + synth
        right = kick + synth * 0.92
    else:
        pad = (
            np.sin(2 * np.pi * 130.81 * t) * 0.15
            + np.sin(2 * np.pi * 196.0 * t) * 0.11
            + np.sin(2 * np.pi * 246.94 * t) * 0.08
        ) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.2 * t))
        bell_t = (t * 0.5) % 1.0
        bell_hz = np.array([523.25, 659.25, 587.33, 783.99])[(np.floor(t * 0.5).astype(int)) % 4]
        bell = np.sin(2 * np.pi * bell_hz * t) * np.exp(-bell_t * 3.2) * 0.16
        left = pad + bell
        right = pad * 0.96 + bell * 0.85

    fade = np.minimum(1.0, np.minimum(t / 0.15, (dur - t) / 0.3))
    left = np.clip(left * fade, -0.95, 0.95)
    right = np.clip(right * fade, -0.95, 0.95)
    pcm = (np.stack([left, right], axis=1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def serve_dir(d: Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d))

    class ReuseServer(socketserver.TCPServer):
        allow_reuse_address = True

    httpd = ReuseServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def build_metadata(slot_cfg: dict, topic: dict, dur: float, job_id: str):
    slot_id = slot_cfg["id"]
    accent_rgb = hex_to_rgb((topic.get("palette") or [slot_cfg.get("accent")])[0])
    persona = slot_cfg.get("personality") or {}
    persona_name = persona.get("name") or slot_cfg["label"]
    desc_intro = topic.get("customDescIntro") or persona.get("descIntro") or f"{topic['label']} — rendered in 3D!"
    title_tpl = persona.get("titleTemplate") or "{topic} #shorts"
    comment = topic.get("customComment") or persona.get("comment") or "What should we animate next? 👇"
    custom_title = str(topic.get("customTitle") or "").strip()

    if slot_id == "trends":
        items = topic.get("items") or []
        per = dur / max(1, len(items))
        caps = []
        srt_segs = []
        desc_lines = [
            desc_intro,
            f"Host Persona: {persona_name}",
            "",
            "Top 6 Trending Topics on YouTube Right Now:",
        ]
        for idx, it in enumerate(items):
            t0 = idx * per
            t1 = (idx + 1) * per
            rank = len(items) - idx
            short_t = clean_text(it.get("title", f"Trend #{rank}"), 32)
            vtxt = format_views(it.get("views"))
            badge = f"#{rank} TRENDING" + (f" // {vtxt}" if vtxt else "")
            caps.append((t0, t1, badge, short_t.upper(), accent_rgb))
            srt_segs.append((t0, t1, f"Number {rank}: {clean_text(it.get('title', ''), 70)} {vtxt}".strip()))
            desc_lines.append(f"{int(t0)//60}:{int(t0)%60:02d} #{rank} - {clean_text(it.get('title', ''), 80)} ({vtxt})")
        desc_lines += ["", "#shorts #viral #trending #top6 #youtube #3d"]
        title = (custom_title if custom_title else title_tpl.format(topic="Top 6 VIRAL Things on YouTube"))[:100]
        if "#shorts" not in title.lower():
            title = (title[:90].rstrip() + " #shorts")[:100]
    else:
        beats = topic.get("beats") or [topic.get("hook", ""), topic.get("label", ""), "SUBSCRIBE FOR MORE"]
        per = dur / len(beats)
        caps = []
        srt_segs = []
        desc_lines = [
            desc_intro,
            f"Host Persona: {persona_name}",
            "",
            "Timeline:",
        ]
        for idx, beat in enumerate(beats):
            t0 = idx * per
            t1 = (idx + 1) * per
            badge = topic.get("badge") or slot_cfg["label"].upper()
            caps.append((t0, t1, badge, clean_text(beat, 30).upper(), accent_rgb))
            srt_segs.append((t0, t1, f"{topic['label']} — {beat}" if idx == 0 else beat))
            desc_lines.append(f"{int(t0)//60}:{int(t0)%60:02d} {beat}")
        tag_line = " ".join(f"#{tg}" for tg in (topic.get("tags") or [])[:8])
        desc_lines += ["", tag_line]
        if custom_title:
            title = custom_title[:100]
            if "#shorts" not in title.lower():
                title = (title[:90].rstrip() + " #shorts")[:100]
        else:
            overhead = len(title_tpl.replace("{topic}", ""))
            max_topic_len = max(20, 98 - overhead)
            base_topic = clean_text(topic["label"], max_topic_len)
            title = title_tpl.format(topic=base_topic)[:100]

    tags = list(dict.fromkeys(["shorts", "3d", "threejs", slot_id] + list(topic.get("tags") or [])))[:15]
    meta = {
        "jobId": job_id,
        "slot": slot_id,
        "personality": persona_name,
        "voice": persona.get("voice", ""),
        "topicId": topic["id"],
        "topicLabel": topic["label"],
        "title": title[:100],
        "description": "\n".join(desc_lines),
        "tags": tags,
        "categoryId": str(slot_cfg.get("categoryId", "24")),
        "privacyStatus": "public",
        "madeForKids": False,
        "comment": comment,
    }
    return caps, build_srt(srt_segs), meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", required=True)
    ap.add_argument("--job-id", default="")
    ap.add_argument("--topic-id", default="")
    ap.add_argument("--payload-json", default="{}")
    ap.add_argument("--out-dir", default="out")
    args = ap.parse_args()

    cfg = json.loads(SLOTS_PATH.read_text())
    slot_cfg = next((s for s in cfg["slots"] if s["id"] == args.slot), None)
    if not slot_cfg:
        raise SystemExit(f"Unknown slot: {args.slot}")

    payload = json.loads(args.payload_json or "{}")
    width = int(os.environ.get("RENDER_W", cfg["defaults"]["width"]))
    height = int(os.environ.get("RENDER_H", cfg["defaults"]["height"]))
    fps = int(os.environ.get("RENDER_FPS", cfg["defaults"]["fps"]))
    dur = float(os.environ.get("RENDER_DUR", slot_cfg.get("duration", 12)))
    n_frames = int(round(fps * dur))
    job_id = args.job_id or f"{args.slot}-manual"

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = out_dir / "_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    topic = pick_topic(slot_cfg, args.topic_id, payload)
    caps, srt_text, meta = build_metadata(slot_cfg, topic, dur, job_id)

    html_path = work_dir / "scene.html"
    html_path.write_text(build_html(width, height, dur, slot_cfg["style"], topic), encoding="utf-8")

    audio_path = work_dir / "audio.wav"
    synth_audio(audio_path, dur, slot_cfg["style"], seed=abs(hash(topic["id"])) % 10000)

    silent_mp4 = work_dir / "silent.mp4"
    final_mp4 = out_dir / "video.mp4"

    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (out_dir / "captions.srt").write_text(srt_text, encoding="utf-8")

    f_badge = load_font(max(18, int(width * 0.033)))
    f_title = load_font(max(28, int(width * 0.056)))
    f_small = load_font(max(16, int(width * 0.028)))

    enc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", str(silent_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    # Prebuild subtle bottom gradient scrim
    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    scrim_y0 = int(height * 0.62)
    scrim_span = max(1.0, float(height - scrim_y0))
    for y in range(scrim_y0, height):
        ratio = max(0.0, min(1.0, (y - scrim_y0) / scrim_span))
        alpha = int(195 * (ratio ** 1.4))
        sd.line([(0, y), (width, y)], fill=(4, 6, 12, alpha))

    persona = slot_cfg.get("personality") or {}
    persona_top = persona.get("topTag") or slot_cfg["label"].upper()
    seed_tag = f"{(abs(hash(topic['id'])) % 89) + 10}"

    scare_t = dur * 0.74
    httpd, port = serve_dir(work_dir)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-web-security",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--enable-webgl",
                ],
            )
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            page.goto(f"http://127.0.0.1:{port}/scene.html", wait_until="load", timeout=60000)
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)
            for i in range(n_frames):
                t = i / fps
                data_url = page.evaluate(
                    "(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/jpeg', 0.90); }",
                    t,
                )
                im = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGBA")
                if slot_cfg["style"] == "horror" and abs(t - scare_t) < 0.16:
                    flash_amt = (1.0 - abs(t - scare_t) / 0.16) * 0.68
                    im = Image.blend(im, Image.new("RGBA", (width, height), (255, 220, 210, 255)), flash_amt)
                im = Image.alpha_composite(im, scrim)
                d = ImageDraw.Draw(im, "RGBA")

                seg = next((c for c in caps if c[0] <= t < c[1]), caps[-1])
                _, _, badge, headline, acc = seg

                # Top recording/slot tag
                pill_x, pill_y = 28, 34
                d.ellipse([pill_x, pill_y, pill_x + 16, pill_y + 16], fill=(*acc, 255 if int(t * 2) % 2 == 0 else 120))
                if slot_cfg["style"] == "horror":
                    top_txt = f"REC  03:13:{min(59, int(t)):02d} // TAPE #{seed_tag}"
                else:
                    top_txt = persona_top.format(seed=seed_tag)
                d.text((pill_x + 28, pill_y + 8), top_txt, font=f_small, fill=(240, 244, 255, 225), anchor="lm")

                # Bottom pill badge + wrapped headline
                by = int(height * 0.72)
                bw = d.textlength(badge, font=f_badge)
                d.rounded_rectangle([(width - bw - 36) / 2, by - 22, (width + bw + 36) / 2, by + 22], radius=11, fill=(*acc, 240))
                d.text((width / 2, by), badge, font=f_badge, fill=(8, 10, 16, 255), anchor="mm")

                # Wrap headline cleanly into max 2 lines
                words = headline.split()
                lines = []
                cur = ""
                for w in words:
                    cand = (cur + " " + w).strip()
                    if d.textlength(cand, font=f_title) <= width - 72:
                        cur = cand
                    else:
                        if cur:
                            lines.append(cur)
                        cur = w
                if cur:
                    lines.append(cur)
                lines = lines[:2]
                ty = int(height * 0.79)
                for li, ln in enumerate(lines):
                    d.text((width / 2, ty + li * int(width * 0.072)), ln, font=f_title, fill=(255, 255, 255, 255), anchor="mm")

                # Bottom progress bar
                bar_y = height - 28
                d.rectangle([28, bar_y, width - 28, bar_y + 7], fill=(255, 255, 255, 55))
                prog_x = 28 + int((width - 56) * (i / max(1, n_frames - 1)))
                d.rectangle([28, bar_y, prog_x, bar_y + 7], fill=(*acc, 255))

                enc.stdin.write(im.convert("RGB").tobytes())
            browser.close()
    finally:
        httpd.shutdown()
        enc.stdin.close()
        enc.wait()

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(silent_mp4), "-i", str(audio_path),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    print(json.dumps({"ok": True, "jobId": job_id, "slot": args.slot, "topicId": topic["id"], "title": meta["title"], "video": str(final_mp4)}))


if __name__ == "__main__":
    main()
