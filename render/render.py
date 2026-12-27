#!/usr/bin/env python3
"""
Deterministic 1080x1920 @ 30fps Three.js Renderer — How a Ballpoint Pen Works
Supports:
  --snap 1.0,8.5,14.2,23.0,29.5   (renders quick QA stills only)
  full render                     (1080 frames -> H.264/AAC MP4 + ffprobe check + contact_sheet.jpg)
"""
import argparse
import base64
import functools
import http.server
import io
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path


def ensure_deps():
    missing = []
    for mod, pkg in (("numpy", "numpy"), ("PIL", "pillow"), ("playwright", "playwright")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"[SETUP] Installing {missing}...", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *missing], check=True)
    if os.environ.get("SKIP_PW_INSTALL") != "1":
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
        subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)


ensure_deps()

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

W, H = 1080, 1920
FPS = 30
DUR = 36.0
NUM_FRAMES = int(FPS * DUR)

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "ballpoint_pen.html"
HTML_PATH = SCRIPT_DIR / HTML_NAME
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()
CONTACT_JPG = Path(os.environ.get("CONTACT_SHEET", "contact_sheet.jpg")).resolve()

# Shorts 9:16 safe-zone chapter cards
CHAPTERS = [
    (0.0,  5.0,  "EVERYDAY ENGINEERING",      "How a Ballpoint Pen Works", "7 parts. One rolling sphere. Zero spills."),
    (5.0,  12.0, "01 · EXPLODED VIEW",        "Inside the Barrel",         "Click plunger, ratchet cam, spring, ink & ball."),
    (12.0, 19.0, "02 · RATCHET CAM",          "Why It Locks on a Click",   "Angled teeth spin the inner cam 45° per press."),
    (19.0, 27.0, "03 · THE ROLLING SEAL",     "Ink Flows Only When Rolling","Tungsten-carbide ball seals ink from air."),
    (27.0, 32.0, "04 · AIR PRESSURE",         "The Tiny Hole Saves It",    "Air enters the side vent so gravity wins."),
    (32.0, 36.0, "SIMPLE PERFECTION",         "A Century-Old Masterpiece", "Brass, steel, spring & pure physics."),
]

# Mechanical SFX timestamps
CLICK_TIMES = (1.15, 13.35, 16.35, 34.10)
WHOOSH_TIMES = (4.95, 11.35, 19.0, 27.2, 32.0)


def find_font(size, bold=True):
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def start_local_server(directory):
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    handler = functools.partial(QuietHandler, directory=str(directory))

    class QuietServer(socketserver.TCPServer):
        allow_reuse_address = True

    httpd = QuietServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def synth_audio_mix(wav_path):
    """Pure-math 48kHz stereo track: warm minimal pad + crisp synced pen clicks, whooshes & writing scratch."""
    sr = 48000
    n = int(sr * DUR)
    t = np.linspace(0.0, DUR, n, endpoint=False, dtype=np.float64)
    rng = np.random.default_rng(7)

    # 1. Warm minimalist engineering ambient bed (D major 9 -> B min 9 -> G maj 7 -> A sus4)
    chords = [
        (0.0,  9.5,  [146.83, 220.00, 277.18, 329.63]),
        (9.0,  18.5, [123.47, 185.00, 220.00, 293.66]),
        (18.0, 27.5, [196.00, 246.94, 293.66, 369.99]),
        (27.0, 36.0, [110.00, 164.81, 220.00, 293.66]),
    ]
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    for start, end, freqs in chords:
        env = np.clip((t - (start - 0.8)) / 1.8, 0.0, 1.0) * np.clip(((end + 0.8) - t) / 1.8, 0.0, 1.0)
        env = env * env * (3.0 - 2.0 * env)
        for idx, f in enumerate(freqs):
            det = 1.0 + (idx - 1.5) * 0.0014
            pulse = 0.78 + 0.22 * np.sin(2.0 * np.pi * (0.25 * (idx + 1)) * t)
            sig = (np.sin(2.0 * np.pi * f * det * t) * 0.65 + np.sin(2.0 * np.pi * f * 2.0 * t) * 0.14) * pulse
            pan = 0.28 + 0.44 * (idx / max(1, len(freqs) - 1))
            left += env * sig * (1.0 - pan) * 0.14
            right += env * sig * pan * 0.14

    # 2. Crisp mechanical double-transient PEN CLICK-CLACK SFX
    for ct in CLICK_TIMES:
        for offset, freq, decay, amp in ((0.0, 2100.0, 95.0, 0.75), (0.09, 3200.0, 130.0, 0.52)):
            s0 = int((ct + offset) * sr)
            ln = int(0.08 * sr)
            if s0 >= n:
                continue
            ln = min(ln, n - s0)
            dt = np.arange(ln) / sr
            click_tone = np.sin(2.0 * np.pi * freq * dt) * np.exp(-dt * decay)
            snap = rng.standard_normal(ln) * np.exp(-dt * 240.0) * 0.65
            sfx = (click_tone * 0.55 + snap * 0.45) * amp
            left[s0:s0 + ln] += sfx
            right[s0:s0 + ln] += sfx

    # 3. Soft filtered air whooshes on explode/transitions
    for wt in WHOOSH_TIMES:
        s0 = int(max(0, wt - 0.1) * sr)
        ln = int(0.55 * sr)
        if s0 >= n:
            continue
        ln = min(ln, n - s0)
        dt = np.arange(ln) / sr
        env = np.sin(np.pi * (dt / 0.55)) ** 2
        wn = rng.standard_normal(ln)
        # Simple moving average lowpass
        smooth_n = np.convolve(wn, np.ones(18) / 18.0, mode="same")
        w_sig = smooth_n * env * 0.28
        left[s0:s0 + ln] += w_sig * 0.9
        right[s0:s0 + ln] += w_sig * 1.1

    # 4. Subtle glossy ballpoint roll texture during macro writing (19.8 - 26.2s)
    w0, w1 = int(19.8 * sr), int(26.2 * sr)
    wlen = w1 - w0
    raw = rng.standard_normal(wlen)
    tex = np.convolve(raw, np.ones(6) / 6.0, mode="same") - np.convolve(raw, np.ones(40) / 40.0, mode="same")
    w_env = np.sin(np.linspace(0, np.pi, wlen)) ** 0.5
    left[w0:w1] += tex * w_env * 0.045
    right[w0:w1] += tex * w_env * 0.045

    # Soft limiter + normalize to -1.5 dBFS
    master_env = np.clip(t / 0.8, 0.0, 1.0) * np.clip((DUR - t) / 1.2, 0.0, 1.0)
    left = np.tanh(left * master_env * 1.2)
    right = np.tanh(right * master_env * 1.2)
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    gain = 0.84 / peak
    stereo = np.stack([left * gain, right * gain], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def draw_callouts(im, t, callouts, f_id, f_name, f_note):
    """Draw razor-sharp leader lines + numbered callouts during Exploded View (5.2 - 11.4s)."""
    if t < 5.2 or t > 11.5:
        return
    d = ImageDraw.Draw(im, "RGBA")
    fade = min(1.0, (t - 5.2) / 0.55) * min(1.0, (11.5 - t) / 0.5)
    label_x = 575

    for idx, c in enumerate(callouts):
        stagger = max(0.0, min(1.0, (t - (5.4 + idx * 0.14)) / 0.35))
        alpha = int(255 * fade * stagger)
        if alpha < 8:
            continue
        ax, ay = c["x"], c["y"]
        ly = 430 + idx * 145
        elbow_x = label_x - 28
        line_col = (240, 109, 79, alpha) if idx in (0, 1, 6) else (150, 195, 240, int(alpha * 0.9))

        # Anchor dot + thin orthogonal leader line
        d.ellipse([ax - 6, ay - 6, ax + 6, ay + 6], fill=line_col)
        d.line([(ax, ay), (elbow_x, ly), (label_x - 8, ly)], fill=line_col, width=3)

        # Callout card text (right column, safely clear of Shorts UI)
        d.text((label_x, ly - 24), f"{c['id']}", font=f_id, fill=(240, 109, 79, alpha), anchor="lm")
        d.text((label_x + 42, ly - 24), c["name"], font=f_name, fill=(245, 248, 255, alpha), anchor="lm")
        d.text((label_x + 42, ly + 14), c["note"], font=f_note, fill=(170, 192, 222, alpha), anchor="lm")


def draw_hud(im, t, f_badge, f_title, f_sub):
    """Draw crisp title & badge safely inside 9:16 YouTube Shorts safe zones."""
    d = ImageDraw.Draw(im, "RGBA")
    active = CHAPTERS[-1]
    for ch in CHAPTERS:
        if ch[0] <= t < ch[1]:
            active = ch
            break
    s, e, badge, title, sub = active
    lt = t - s
    alpha = int(255 * min(1.0, lt / 0.35) * min(1.0, max(0.0, (e - t) / 0.3)))
    if alpha <= 5:
        return

    # Subtle bottom gradient vignette so white type pops cleanly
    d.rectangle([0, H - 430, W, H], fill=(8, 12, 22, int(alpha * 0.56)))

    margin_x = 72
    base_y = H - 340
    bw = d.textlength(badge, font=f_badge)
    pad_x = 18
    badge_y = base_y - 62
    d.rounded_rectangle(
        [margin_x, badge_y, margin_x + bw + pad_x * 2, badge_y + 42],
        radius=8,
        fill=(240, 109, 79, int(alpha * 0.94)),
    )
    d.text((margin_x + pad_x, badge_y + 21), badge, font=f_badge, fill=(255, 255, 255, alpha), anchor="lm")
    d.text((margin_x, base_y), title, font=f_title, fill=(246, 249, 255, alpha), anchor="lt")
    d.text((margin_x, base_y + 74), sub, font=f_sub, fill=(192, 208, 232, alpha), anchor="lt")

    # Top thin progress bar inside safe zone
    bar_y = 92
    bar_w = W - margin_x * 2
    d.rounded_rectangle([margin_x, bar_y, margin_x + bar_w, bar_y + 6], radius=3, fill=(38, 52, 78, 170))
    prog = min(1.0, max(0.0, t / DUR))
    d.rounded_rectangle([margin_x, bar_y, margin_x + int(bar_w * prog), bar_y + 6], radius=3, fill=(240, 109, 79, 235))


def make_contact_sheet(snaps, out_path):
    if not snaps:
        return
    cols = 3
    rows = (len(snaps) + cols - 1) // cols
    tw, th = 360, 640
    sheet = Image.new("RGB", (cols * tw, rows * th), (12, 18, 30))
    for i, im in enumerate(snaps):
        thumb = im.resize((tw, th), Image.LANCZOS)
        sheet.paste(thumb, ((i % cols) * tw, (i // cols) * th))
    sheet.save(out_path, quality=90)
    print(f"[CONTACT] Saved {out_path}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snap", type=str, default="", help="Comma-separated timestamps for quick still QA")
    args = ap.parse_args()

    if not HTML_PATH.exists():
        raise FileNotFoundError(f"Missing scene file: {HTML_PATH}")

    f_badge = find_font(22, bold=True)
    f_title = find_font(54, bold=True)
    f_sub = find_font(29, bold=False)
    f_id = find_font(24, bold=True)
    f_name = find_font(26, bold=True)
    f_note = find_font(21, bold=False)

    snap_times = [float(x.strip()) for x in args.snap.split(",") if x.strip()] if args.snap else []

    httpd, port = start_local_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}"
    t0 = time.time()
    page_errors = []
    console_errors = []
    sheet_snaps = []
    sheet_frames = {24, 255, 426, 684, 882, 1044}

    silent_mp4 = SCRIPT_DIR / "silent_1080p.mp4"
    audio_path = SCRIPT_DIR / "pen_mix.wav"
    enc = None

    try:
        if not snap_times:
            print("[AUDIO] Synthesizing 48kHz stereo ambient + mechanical SFX...", flush=True)
            synth_audio_mix(audio_path)
            enc = subprocess.Popen([
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
                str(silent_mp4),
            ], stdin=subprocess.PIPE)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--force-color-profile=srgb",
                    "--enable-webgl",
                ],
            )
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.on("pageerror", lambda err: (page_errors.append(str(err)), print(f"[PAGEERROR] {err}", flush=True)))
            page.on("console", lambda msg: (console_errors.append(msg.text), print(f"[CONSOLE.ERROR] {msg.text}", flush=True)) if msg.type == "error" else None)

            page.goto(url, wait_until="load", timeout=60000)
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)

            def grab_frame(t):
                res = page.evaluate(
                    """(t) => {
                        window.renderAt(t);
                        const c = document.querySelector('canvas');
                        return { jpg: c.toDataURL('image/jpeg', 0.94), callouts: window.getCallouts() };
                    }""",
                    t,
                )
                im = Image.open(io.BytesIO(base64.b64decode(res["jpg"].split(",", 1)[1]))).convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.LANCZOS)
                draw_callouts(im, t, res["callouts"], f_id, f_name, f_note)
                draw_hud(im, t, f_badge, f_title, f_sub)
                return im

            if snap_times:
                for st in snap_times:
                    im = grab_frame(st)
                    out = SCRIPT_DIR / f"snap_{st:.1f}.jpg"
                    im.save(out, quality=92)
                    sheet_snaps.append(im)
                    print(f"[SNAP] Saved {out}", flush=True)
                make_contact_sheet(sheet_snaps, CONTACT_JPG)
            else:
                for i in range(NUM_FRAMES):
                    t = i / FPS
                    im = grab_frame(t)
                    enc.stdin.write(im.tobytes())
                    if i in sheet_frames:
                        sheet_snaps.append(im.copy())
                    if i % 90 == 0:
                        print(f"[FRAME] {i}/{NUM_FRAMES} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
                make_contact_sheet(sheet_snaps, CONTACT_JPG)

            browser.close()
    finally:
        httpd.shutdown()
        if enc is not None:
            enc.stdin.close()
            enc.wait()

    if page_errors or console_errors:
        raise RuntimeError(f"Browser errors detected: page={page_errors[:3]} console={console_errors[:3]}")
    if snap_times:
        return
    if enc.returncode != 0:
        raise RuntimeError(f"FFmpeg video encode failed with code {enc.returncode}")

    # Mux video + 48kHz stereo AAC audio
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(silent_mp4),
        "-i", str(audio_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)

    # Validate output MP4 with ffprobe
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(OUT_MP4),
    ], text=True))
    v_streams = [s for s in probe["streams"] if s["codec_type"] == "video"]
    a_streams = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    if not v_streams or not a_streams:
        raise RuntimeError("Invalid MP4: missing video or audio stream")
    vdur = float(probe["format"]["duration"])
    print(f"[FFPROBE] {v_streams[0]['width']}x{v_streams[0]['height']} {v_streams[0]['codec_name']} + {a_streams[0]['codec_name']} {vdur:.2f}s", flush=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
