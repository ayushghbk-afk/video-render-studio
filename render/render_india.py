#!/usr/bin/env python3
"""
Deterministic 1080x1920 @ 30fps Renderer — History of India (54.000s, 1,620 frames)
Strictly implements the 4-agent Master Reconciliation Spec:
  - story-director: 15-card deadpan poetic italic-serif narrative
  - hud-audio-director: EB Garamond Italic 2x supersampled HUD, luminance scrim,
    120 BPM 27-bar D-Phrygian/Bhairav synth + 11 diegetic SFX cues, -14.0 LUFS master
  - design-critic: strict PNG shards -> yuv420p TV-range BT.709 encode, seam check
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
import time
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
DUR = 54.0
NUM_FRAMES = 1620
SR = 48000

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "india_short.html"
HTML_PATH = SCRIPT_DIR / HTML_NAME
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()
CONTACT_JPG = Path(os.environ.get("CONTACT_SHEET", "contact_sheet.jpg")).resolve()
DEFAULT_FRAMES = Path(os.environ.get("FRAMES_DIR", "frames")).resolve()

# Reconciled 15-Card Script (story-director + design-critic)
CAPTIONS = [
    (0.3,  3.7,  "Five thousand years.",      "One unbroken flame.",      "hook"),
    (4.2,  7.8,  "Before kings wore crowns,",  "they laid baked brick.",   "drop"),
    (8.1,  10.2, "Then came bronze,",         "and restless empires.",    "std"),
    (10.5, 14.2, "At Kalinga, he won.",       "Then dropped the sword.",  "std"),
    (14.5, 17.6, "Mercy, carved in stone,",   "outlived every blade.",    "std"),
    (17.9, 21.1, "They wrote down zero.",     "And measured the skies.",  "std"),
    (21.4, 24.4, "Monsoons carried spice,",   "gold, and scripture.",     "std"),
    (24.7, 27.8, "Granite rose in prayer.",   "Marble caught the moon.",  "std"),
    (28.1, 29.9, "Merchants came to trade.",  "They stayed with cannons.","drop"),
    (30.2, 32.0, "Iron locked the coast.",    "Not the spirit.",          "std"),
    (32.3, 36.2, "No crown. No rifle.",       "Just one pinch of salt.",  "std"),
    (36.5, 39.8, "An empire had guns.",       "He just kept walking.",    "std"),
    (40.1, 45.6, "One small shadow",          "outgrew every throne.",    "climax"),
    (45.9, 49.6, "Midnight broke to gold.",   "Then they aimed for Mars.","dawn"),
    (50.2, 53.5, "Five thousand years.",      "Still burning.",           "climax"),
]

SHEET_FRAMES = (45, 180, 480, 600, 780, 867, 1020, 1290, 1440)

FONT_CANDIDATES = [
    ("/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Italic.otf", 1.00),
    ("/usr/share/fonts/opentype/ebgaramond/EBGaramond-Italic.otf", 1.00),
    ("/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Italic.ttf", 1.00),
    ("/usr/share/fonts/truetype/ebgaramond/EBGaramond08-Italic.ttf", 0.97),
    ("/usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf", 0.90),
    ("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf", 0.88),
    ("/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf", 0.88),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", 0.86),
]


def load_italic_font(base_px):
    for path, scale in FONT_CANDIDATES:
        if os.path.isfile(path):
            return ImageFont.truetype(path, max(12, int(round(base_px * scale * 2))))
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{file}", "serif:slant=italic:weight=regular"],
            text=True, stderr=subprocess.DEVNULL
        ).strip()
        if out and os.path.isfile(out):
            return ImageFont.truetype(out, max(12, int(round(base_px * 0.88 * 2))))
    except Exception:
        pass
    return ImageFont.load_default()


def pre_render_caption_cards():
    """2x supersampled multi-pass soft drop-shadow caption cards (rendered ONCE at init!)."""
    f_hook = load_italic_font(74)
    f_std = load_italic_font(62)
    f_clim = load_italic_font(66)
    cards = {}
    for idx, (s, e, l1, l2, tier) in enumerate(CAPTIONS):
        font = f_hook if tier == "hook" else (f_clim if tier in ("climax", "dawn") else f_std)
        cw, ch = W * 2, 560 * 2  # Supersampled upper-third strip
        ink = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        d = ImageDraw.Draw(ink)
        lh = 152 if tier == "hook" else 138
        cy = ch // 2 - lh // 2
        d.text((cw // 2, cy), l1, font=font, fill=(248, 246, 240, 255), anchor="mm")
        d.text((cw // 2, cy + lh), l2, font=font, fill=(248, 246, 240, 255), anchor="mm")

        # Multi-pass cool obsidian soft drop shadow
        alpha_mask = ink.split()[3]
        comp = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        for blur_r, dy, op in ((34, 6, 0.44), (14, 8, 0.50), (4, 4, 0.58)):
            sh = Image.new("RGBA", (cw, ch), (8, 9, 12, 255))
            a = alpha_mask.filter(ImageFilter.GaussianBlur(radius=blur_r)).point(lambda p, o=op: int(p * o))
            sh.putalpha(a)
            layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            layer.paste(sh, (0, dy))
            comp = Image.alpha_composite(comp, layer)
        if tier == "dawn":
            gl = Image.new("RGBA", (cw, ch), (255, 244, 214, 255))
            gl.putalpha(alpha_mask.filter(ImageFilter.GaussianBlur(radius=42)).point(lambda p: int(p * 0.22)))
            comp = Image.alpha_composite(comp, gl)
        comp = Image.alpha_composite(comp, ink)
        cards[idx] = comp.resize((W, 560), Image.Resampling.LANCZOS)
    return cards


def composite_hud(im, t, cards, ema_state):
    """Upper-third safe-zone caption (y=295..560), 2px hairline at y=264, luminance-adaptive scrim."""
    active_idx = None
    active = None
    for idx, c in enumerate(CAPTIONS):
        if c[0] <= t <= c[1]:
            active_idx, active = idx, c
            break

    # Luminance-adaptive upper sky scrim (only activates when bright clouds/dawn sit behind text)
    crop = np.asarray(im.crop((100, 270, 980, 560)), dtype=np.float32)
    l_raw = float(np.mean(0.2126 * crop[..., 0] + 0.7152 * crop[..., 1] + 0.0722 * crop[..., 2]) / 255.0)
    ema = 0.15 * l_raw + 0.85 * ema_state[0]
    ema_state[0] = ema
    a_peak = 0.0 if ema <= 0.24 else min(0.42, 0.42 * (ema - 0.24) / 0.36)

    rgba = im.convert("RGBA")
    if a_peak > 0.01 and active is not None:
        ys = np.arange(620, dtype=np.float32)
        prof = np.where(ys <= 280, 0.85, np.where(ys <= 460, 0.85 + 0.15 * (ys - 280) / 180.0,
                        0.5 * (1.0 + np.cos(np.pi * (ys - 460.0) / 160.0))))
        alpha_col = (np.clip(prof * a_peak, 0, 1) * 255).astype(np.uint8)
        scrim_arr = np.zeros((620, W, 4), dtype=np.uint8)
        scrim_arr[..., 0] = 8
        scrim_arr[..., 1] = 10
        scrim_arr[..., 2] = 16
        scrim_arr[..., 3] = alpha_col[:, None]
        rgba.alpha_composite(Image.fromarray(scrim_arr, mode="RGBA"), (0, 0))

    # Minimal 2px top ivory hairline progress bar at y=264 (hud-audio-director spec)
    d = ImageDraw.Draw(rgba, "RGBA")
    d.line([(120, 264), (960, 264)], fill=(248, 246, 240, 34), width=1)
    fill_x = 120 + int(round(840.0 * max(0.0, min(1.0, t / DUR))))
    d.line([(120, 264), (fill_x, 264)], fill=(248, 246, 240, 108), width=2)

    if active is not None:
        s, e, _, _, tier = active
        d_in = 0.20 if tier == "drop" else (0.52 if tier == "dawn" else 0.36)
        d_out = 0.42 if tier == "drop" else 0.28
        u_in = max(0.0, min(1.0, (t - s) / d_in))
        u_out = max(0.0, min(1.0, (e - t) / d_out))
        alpha = min(1.0 - (1.0 - u_in) ** 3, u_out ** 2)
        if alpha > 0.015:
            dy_in = (6.0 if tier == "drop" else 18.0) * (1.0 - u_in) ** 3
            dy_drift = -4.0 * max(0.0, min(1.0, (t - s) / max(0.1, e - s)))
            dy_out = -9.0 * (1.0 - u_out) ** 2
            y_top = int(round(148 + dy_in + dy_drift + dy_out))
            card = cards[active_idx]
            if alpha < 0.995:
                ca = card.split()[3].point(lambda p, a=alpha: int(p * a))
                card = card.copy()
                card.putalpha(ca)
            rgba.alpha_composite(card, (0, y_top))

    return rgba.convert("RGB")


# ---------- PURE-NUMPY 48kHz D-PHRYGIAN/BHAIRAV SOUNDTRACK + 11 DIEGETIC SFX ----------
def synth_india_audio(raw_wav):
    total_dur = 56.0  # 2.0s natural tail folded seamlessly onto t=0!
    n = int(SR * total_dur)
    n_loop = int(SR * DUR)  # Exact 2,592,000 samples
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(1947)
    BEAT = 0.5  # 120 BPM exact!

    NOTE = {
        "B0": 30.87, "D1": 36.71, "Eb1": 38.89, "A1": 55.00, "Bb1": 58.27,
        "D2": 73.42, "A2": 110.00, "D3": 146.83, "Eb3": 155.56, "F#3": 185.00,
        "G3": 196.00, "A3": 220.00, "Bb3": 233.08, "C#3": 138.59,
        "D4": 293.66, "Eb4": 311.13, "F#4": 369.99, "G4": 392.00, "A4": 440.00,
        "Bb4": 466.16, "D5": 587.33, "A5": 880.00, "D6": 1174.66, "F#6": 1479.98,
    }

    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)

    def add_mono(s0, sig, amp=1.0, pan=0.0):
        s0 = max(0, int(s0))
        ln = min(len(sig), n - s0)
        if ln <= 0:
            return
        pl = math.sqrt(0.5 * (1.0 - pan))
        pr = math.sqrt(0.5 * (1.0 + pan))
        L[s0:s0 + ln] += sig[:ln] * amp * pl
        R[s0:s0 + ln] += sig[:ln] * amp * pr

    def kick(ts, amp=1.0, decay=0.25):
        s0 = int(ts * SR)
        ln = min(int(0.35 * SR), n - s0)
        if ln <= 0:
            return
        dt = np.arange(ln) / SR
        f = 36.71 + 131.0 * np.exp(-dt * 42.0)
        ph = 2.0 * np.pi * np.cumsum(f) / SR
        body = np.sin(ph) * np.exp(-dt / decay)
        clk = rng.standard_normal(ln) * np.exp(-dt * 300.0) * 0.25
        add_mono(s0, np.tanh((body + clk) * 1.55) * 0.72, amp)

    def snare(ts, amp=0.85, pan=0.0):
        s0 = int(ts * SR)
        ln = min(int(0.24 * SR), n - s0)
        if ln <= 0:
            return
        dt = np.arange(ln) / SR
        body = np.sin(2.0 * np.pi * (175.0 - 50.0 * dt) * dt) * np.exp(-dt / 0.08) * 0.42
        wn = rng.standard_normal(ln)
        snap = (wn - np.convolve(wn, np.ones(6) / 6.0, mode="same")) * np.exp(-dt / 0.13) * 0.58
        add_mono(s0, body + snap, amp, pan)

    def hat(ts, amp=0.22, open_h=False, pan=0.25):
        s0 = int(ts * SR)
        ln = min(int((0.20 if open_h else 0.055) * SR), n - s0)
        if ln <= 0:
            return
        dt = np.arange(ln) / SR
        wn = rng.standard_normal(ln)
        hp = np.diff(wn, prepend=0.0)
        add_mono(s0, hp * np.exp(-dt / (0.12 if open_h else 0.032)) * 0.42, amp, pan)

    def pluck(ts, freq, amp=0.24, pan=0.0):
        s0 = int(ts * SR)
        ln = min(int(1.4 * SR), n - s0)
        if ln <= 0:
            return
        dt = np.arange(ln) / SR
        sig = np.zeros(ln)
        for k in (1, 2, 3, 4, 5):
            bend = 1.0 + 0.009 * np.exp(-dt / 0.024)
            sig += (np.sin(2.0 * np.pi * k * freq * bend * dt) / (k ** 1.15)) * np.exp(-dt / (0.95 / (k ** 0.78)))
        env = 1.0 - np.exp(-dt / 0.004)
        add_mono(s0, sig * env, amp, pan)

    # Energy envelope for Reese bass & drone across exact 27 bars
    env = np.full(n, 0.72)
    def set_ramp(t0, t1, v0, v1):
        i0, i1 = int(t0 * SR), int(t1 * SR)
        env[i0:i1] = np.linspace(v0, v1, i1 - i0)
    env[int(0.0 * SR):int(3.9 * SR)] = 0.88
    set_ramp(3.9, 4.15, 0.88, 0.16)
    env[int(4.15 * SR):int(8.0 * SR)] = 0.16
    set_ramp(8.0, 9.98, 0.16, 0.78)
    env[int(10.0 * SR):int(27.98 * SR)] = 0.72
    set_ramp(27.98, 28.05, 0.72, 0.18)
    env[int(28.05 * SR):int(30.0 * SR)] = 0.18
    set_ramp(30.0, 31.96, 0.18, 0.96)
    env[int(31.96 * SR):int(32.0 * SR)] = 0.04
    env[int(32.0 * SR):int(50.0 * SR)] = 0.98
    set_ramp(50.0, 54.0, 0.98, 0.42)
    set_ramp(54.0, 56.0, 0.42, 0.0)

    # Slow root progression (D1 anchored)
    f_root = np.full(n, NOTE["D1"])
    for t0, t1, nm in ((12, 14, "Eb1"), (16, 18, "A1"), (20, 22, "Bb1"), (22, 24, "Eb1"),
                       (24, 26, "A1"), (34, 36, "Bb1"), (36, 38, "Eb1"), (38, 40, "A1"), (42, 43, "Eb1")):
        f_root[int(t0 * SR):int(t1 * SR)] = NOTE[nm]

    ph1 = 2.0 * np.pi * np.cumsum(f_root) / SR
    ph2 = 2.0 * np.pi * np.cumsum(f_root * 2.006) / SR
    ph3 = 2.0 * np.pi * np.cumsum(f_root * 1.994) / SR
    sub = np.sin(ph1) * 0.52
    reese = (np.sin(ph2) + 0.45 * np.sin(2.0 * ph2) + np.sin(ph3) + 0.45 * np.sin(2.0 * ph3)) * 0.16
    tanpura = (np.sin(2.0 * np.pi * NOTE["D2"] * t) * 0.055 + np.sin(2.0 * np.pi * NOTE["A2"] * t) * 0.045)
    bed = np.tanh((sub + reese) * 1.3) * env * 0.62 + tanpura
    L += bed
    R += bed

    # 1947 Warm D-Major dawn bloom pad (44.0 - 49.6s)
    d0, d1 = int(43.8 * SR), int(50.2 * SR)
    dt_d = t[d0:d1] - 43.8
    d_env = np.clip(dt_d / 1.4, 0, 1) * np.clip((6.4 - dt_d) / 1.6, 0, 1)
    pad = np.zeros(len(dt_d))
    for fk in (NOTE["D3"], NOTE["F#3"], NOTE["A3"], NOTE["D4"]):
        pad += np.sin(2.0 * np.pi * fk * t[d0:d1]) * 0.075
    L[d0:d1] += pad * d_env
    R[d0:d1] += pad * d_env

    # Drum grid across 27 bars (120 BPM)
    for bar in range(27):
        bt = bar * 2.0
        if bar in (0, 1):  # Hook
            for s in (0, 6, 8, 14 if bar == 0 else 11):
                kick(bt + s * 0.125, 0.96, 0.28)
            snare(bt + 1.0, 0.85)
            for s in (0, 2, 4, 6, 8, 10, 12):
                hat(bt + s * 0.125, 0.24, open_h=(s == 12), pan=(-0.2 if s % 4 == 0 else 0.25))
        elif bar == 4:  # Build #1 heartbeat
            for off in (0.0, 0.31, 1.0, 1.27):
                kick(bt + off, 0.72, 0.18)
        elif 5 <= bar <= 13:  # Driving half-time pulse (10-28s)
            for s in ((0, 6, 10) if bar % 2 == 1 else (0, 6, 10, 14)):
                kick(bt + s * 0.125, 0.88, 0.21)
            snare(bt + 1.0, 0.80)
            for s in range(0, 16, 2):
                hat(bt + s * 0.125, 0.22, open_h=(s == 6), pan=(-0.25 if s % 4 == 0 else 0.25))
            # Sitar/tanpura motif
            for step, nname in ((0, "D4"), (3, "Eb4"), (4, "F#4"), (8, "A4"), (10, "Bb4"), (12, "G4"), (14, "F#4")):
                pluck(bt + step * 0.125, NOTE[nname], 0.16, pan=0.28 * math.sin(bar + step))
        elif bar == 14:  # Drop #2 metal ticking
            for s in range(0, 16, 2):
                s0 = int((bt + s * 0.125) * SR)
                dt = np.arange(int(0.05 * SR)) / SR
                add_mono(s0, np.sin(2.0 * np.pi * (2780 if s % 4 == 0 else 3120) * dt) * np.exp(-dt * 85), 0.16, (-0.4 if s % 4 == 0 else 0.4))
        elif bar == 15:  # Build #2 snare roll
            for k in range(12):
                ts = bt + (k / 12.0) * 1.94
                snare(ts, 0.25 + 0.55 * (k / 12.0))
        elif 16 <= bar <= 24:  # Max climax (32-50s)
            for s in ((0, 8, 14) if bar == 20 else (0, 3, 6, 8, 14)):
                kick(bt + s * 0.125, 1.02, 0.28)
            if bar != 20:
                snare(bt + 0.5, 0.92)
            snare(bt + 1.5, 0.95)
            for s in range(16):
                hat(bt + s * 0.125, 0.26 if s % 2 == 0 else 0.14, open_h=(s == 6), pan=(-0.3 if s % 2 == 0 else 0.3))
            if bar in (16, 17, 18, 19, 22, 23, 24):
                pluck(bt, NOTE["D4"] if bar % 2 == 0 else NOTE["A4"], 0.22, pan=-0.2)
                pluck(bt + 1.0, NOTE["F#4"] if bar >= 22 else NOTE["Eb4"], 0.22, pan=0.2)
        elif bar == 25:  # Loop tail 1
            kick(bt, 0.65, 0.22)
            snare(bt + 1.0, 0.45)
        elif bar == 26:  # Loop tail 2
            kick(bt, 0.50, 0.25)

    # --- 11 PATCHED DIEGETIC SFX CUES (design-critic exact timestamps!) ---
    # 1. Indus water drain hiss (4.2-7.6s)
    s0, ln = int(4.2 * SR), int(3.4 * SR)
    dt = np.arange(ln) / SR
    wn = rng.standard_normal(ln)
    hiss = np.convolve(wn, np.ones(12) / 12.0, mode="same") * (0.6 + 0.4 * np.sin(2.0 * np.pi * 4.5 * dt))
    add_mono(s0, hiss * np.sin(np.pi * dt / 3.4) ** 0.7, 0.16, 0.0)
    # 2. Distant thunder / rumble <=180Hz (6.0-7.85s)
    s0, ln = int(6.0 * SR), int(1.85 * SR)
    dt = np.arange(ln) / SR
    rum = np.convolve(rng.standard_normal(ln), np.ones(90) / 90.0, mode="same")
    add_mono(s0, rum * np.sin(np.pi * dt / 1.85), 0.75, -0.3)
    # 3. Kalinga war drum (10.5s)
    kick(10.5, 1.15, 0.34)
    # 4. Sword drop clang (14.5s)
    s0, ln = int(14.5 * SR), int(1.1 * SR)
    dt = np.arange(ln) / SR
    cl = sum(np.sin(2.0 * np.pi * f * dt) * np.exp(-dt * (2.5 + i * 0.6)) for i, f in enumerate((412, 698, 1084, 1521, 2190, 2876)))
    add_mono(s0, cl * 0.11, 0.85, 0.22)
    # 5. Golden Wheel chime (16.0s)
    s0, ln = int(16.0 * SR), int(1.8 * SR)
    dt = np.arange(ln) / SR
    ch = sum(np.sin(2.0 * np.pi * f * dt) * np.exp(-dt / 0.78) for f in (NOTE["D5"], NOTE["A5"], NOTE["F#6"]))
    add_mono(s0, ch * 0.09, 0.8)
    # 6. Zero celestial bell (18.2s — patched!)
    s0, ln = int(18.2 * SR), int(2.2 * SR)
    dt = np.arange(ln) / SR
    zb = (np.sin(2.0 * np.pi * 1174.66 * dt) + 0.4 * np.sin(2.0 * np.pi * 1174.66 * 2.756 * dt)) * np.exp(-dt / 1.1)
    add_mono(s0, zb * 0.11, 0.85, 0.12)
    # 7. Colonial ship creak (28.05s) & Cannon boom (28.9s)
    s0, ln = int(28.05 * SR), int(1.6 * SR)
    dt = np.arange(ln) / SR
    cr = np.sin(2.0 * np.pi * (210 + 18 * np.sin(7 * dt)) * dt) * np.sin(np.pi * dt / 1.6) ** 2
    add_mono(s0, cr * 0.12, 0.6, -0.4)
    s0, ln = int(28.9 * SR), int(1.1 * SR)
    dt = np.arange(ln) / SR
    cb = np.sin(2.0 * np.pi * np.cumsum(34 + 85 * np.exp(-dt * 12)) / SR) * np.exp(-dt / 0.34)
    blast = np.convolve(rng.standard_normal(ln), np.ones(40) / 40.0, mode="same") * np.exp(-dt / 0.3)
    add_mono(s0, (cb * 0.6 + blast * 0.8), 0.72, 0.35)
    # 8. Salt March footsteps fade in 32.6s -> 39.75s
    ft = 32.6
    idx_f = 0
    while ft < 39.75:
        s0, ln = int(ft * SR), int(0.08 * SR)
        dt = np.arange(ln) / SR
        fade_f = min(1.0, (ft - 32.6) / 1.4)
        step_s = rng.standard_normal(ln) * np.exp(-dt * 48.0) * 0.11 + np.sin(2.0 * np.pi * 80 * dt) * np.exp(-dt * 55) * 0.12
        add_mono(s0, step_s, fade_f * 0.6, -0.25 if idx_f % 2 == 0 else 0.25)
        ft += BEAT
        idx_f += 1
    # 9. Colossal shadow sub-boom (40.3s — patched!)
    s0, ln = int(40.3 * SR), int(2.2 * SR)
    dt = np.arange(ln) / SR
    sb = np.sin(2.0 * np.pi * np.cumsum(30.87 + 62.0 * np.exp(-dt * 7.5)) / SR) * np.exp(-dt / 0.65)
    add_mono(s0, np.tanh(sb * 2.0) * 0.78, 1.0)
    # 10. Dawn bronze temple bell (45.0s)
    s0, ln = int(45.0 * SR), int(3.4 * SR)
    dt = np.arange(ln) / SR
    tb = sum(np.sin(2.0 * np.pi * 293.66 * r * dt) * np.exp(-dt / (1.6 / (i + 1) ** 0.45)) for i, r in enumerate((1.0, 2.002, 2.758, 3.004)))
    add_mono(s0, tb * 0.10, 0.9, -0.08)
    # 11. Mars rocket ignition whoosh (49.0s)
    s0, ln = int(49.0 * SR), int(2.8 * SR)
    dt = np.arange(ln) / SR
    rw = np.convolve(rng.standard_normal(ln), np.ones(14) / 14.0, mode="same")
    r_env = np.clip(dt / 0.24, 0, 1) * np.exp(-dt / 1.15)
    add_mono(s0, rw * r_env * 0.65, 0.85, 0.08)

    # Fold natural 2.0s reverb tail onto t=0 for exact seamless loop!
    tail_len = n - n_loop
    fade_w = 0.5 * (1.0 + np.cos(np.pi * np.arange(tail_len) / tail_len))
    L[:tail_len] += L[n_loop:] * fade_w
    R[:tail_len] += R[n_loop:] * fade_w
    L, R = L[:n_loop], R[:n_loop]

    # Soft saturation + normalize pre-master
    L = np.tanh(L * 1.35)
    R = np.tanh(R * 1.35)
    pk = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    g = 0.86 / pk
    pcm = np.clip(np.stack([L * g, R * g], axis=1) * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def start_local_server(directory):
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    handler = functools.partial(QuietHandler, directory=str(directory))

    class QuietServer(socketserver.TCPServer):
        allow_reuse_address = True

    httpd = QuietServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def assemble_from_frames(frames_dir):
    missing = [i for i in range(NUM_FRAMES) if not (frames_dir / f"frame_{i:06d}.png").exists()]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} PNG frames (first: {missing[:5]})")

    # Contact sheet across 9 narrative beats (3x3 grid)
    snaps = [Image.open(frames_dir / f"frame_{idx:06d}.png").convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
             for idx in SHEET_FRAMES if idx < NUM_FRAMES]
    sheet = Image.new("RGB", (3 * 360, 3 * 640), (7, 11, 30))
    for i, s in enumerate(snaps):
        sheet.paste(s, ((i % 3) * 360, (i // 3) * 640))
    sheet.save(CONTACT_JPG, quality=92)
    print(f"[CONTACT] Saved {CONTACT_JPG}", flush=True)

    # Synthesize & two-pass master 48kHz stereo audio to -14.0 LUFS
    raw_wav = SCRIPT_DIR / "india_mix_raw.wav"
    print("[AUDIO] Synthesizing 54.000s D-Phrygian/Bhairav soundtrack + 11 SFX...", flush=True)
    synth_india_audio(raw_wav)

    ln_out = subprocess.check_output([
        "ffmpeg", "-hide_banner", "-i", str(raw_wav),
        "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
        "-f", "null", "-",
    ], text=True, stderr=subprocess.STDOUT)
    ln = json.loads(re.search(r"\{\s*\"input_i\".*?\}", ln_out, re.S).group(0))
    af = (
        f"loudnorm=I=-14:TP=-1.0:LRA=11:"
        f"measured_I={ln['input_i']}:measured_TP={ln['input_tp']}:"
        f"measured_LRA={ln['input_lra']}:measured_thresh={ln['input_thresh']}:"
        f"offset={ln['target_offset']}:linear=true"
    )

    # Strict TV-range BT.709 yuv420p encode (NO yuvj420p!) + subtle film grain via ffmpeg
    print(f"[ENCODE] Strict BT.709 yuv420p encode + audio master ({ln['input_i']} -> -14.0 LUFS)...", flush=True)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(FPS), "-i", str(frames_dir / "frame_%06d.png"),
        "-i", str(raw_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", "noise=alls=3:allf=t",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-af", af,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", "54.000", "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(OUT_MP4),
    ], text=True))
    vs = [s for s in probe["streams"] if s["codec_type"] == "video"][0]
    aus = [s for s in probe["streams"] if s["codec_type"] == "audio"][0]
    print(f"[FFPROBE] {vs['width']}x{vs['height']} {vs['codec_name']} {vs.get('pix_fmt')} ({vs.get('color_range')}) + {aus['codec_name']} {aus.get('sample_rate')}Hz {float(probe['format']['duration']):.3f}s", flush=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB)", flush=True)


def render_shard(start_f, end_f, frames_dir):
    from playwright.sync_api import sync_playwright

    frames_dir.mkdir(parents=True, exist_ok=True)
    cards = pre_render_caption_cards()
    ema_state = [0.1]

    httpd, port = start_local_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}"
    t0 = time.time()
    page_errors, console_errors = [], []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
                    "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist", "--force-color-profile=srgb", "--enable-webgl",
                ],
            )
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.on("pageerror", lambda err: (page_errors.append(str(err)), print(f"[PAGEERROR] {err}", flush=True)))
            page.on("console", lambda msg: (console_errors.append(msg.text), print(f"[CONSOLE.ERROR] {msg.text}", flush=True)) if msg.type == "error" else None)
            page.goto(url, wait_until="load", timeout=60000)
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)

            def grab_png(t):
                data_url = page.evaluate(
                    "(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/png'); }",
                    t,
                )
                return Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")

            # Seam check on shard 0: compare t=0.0 vs t=54.0 via exact mirror rampart!
            if start_f == 0:
                a = np.asarray(grab_png(0.0), dtype=np.float32)
                b = np.asarray(grab_png(54.0), dtype=np.float32)
                mse = float(np.mean((a - b) ** 2))
                print(f"[SEAM] MSE(f(0.0), f(54.0)) = {mse:.3f}", flush=True)

            for i in range(start_f, end_f):
                out_file = frames_dir / f"frame_{i:06d}.png"
                if out_file.exists() and out_file.stat().st_size > 2048:
                    continue
                im = grab_png(i / FPS)
                im = composite_hud(im, i / FPS, cards, ema_state)
                tmp = out_file.with_suffix(".tmp")
                im.save(tmp, format="PNG", compress_level=1)
                tmp.replace(out_file)
                if (i - start_f) % 45 == 0 or i == end_f - 1:
                    print(f"[SHARD] frame {i} ({start_f}..{end_f-1}) elapsed={time.time()-t0:.1f}s", flush=True)

            browser.close()
    finally:
        httpd.shutdown()

    if page_errors or console_errors:
        raise RuntimeError(f"Browser errors detected: page={page_errors[:3]} console={console_errors[:3]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-frame", type=int, default=0)
    ap.add_argument("--end-frame", type=int, default=NUM_FRAMES)
    ap.add_argument("--frames-dir", type=str, default=str(DEFAULT_FRAMES))
    ap.add_argument("--assemble", action="store_true")
    args = ap.parse_args()

    frames_dir = Path(args.frames_dir).resolve()
    if args.assemble:
        assemble_from_frames(frames_dir)
    else:
        render_shard(args.start_frame, min(args.end_frame, NUM_FRAMES), frames_dir)
        if args.start_frame == 0 and args.end_frame >= NUM_FRAMES:
            assemble_from_frames(frames_dir)


if __name__ == "__main__":
    main()
