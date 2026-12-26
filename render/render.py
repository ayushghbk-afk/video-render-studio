# 4K Agentic Three.js Video Renderer (No Voice Model / No Video Model)
import base64
import functools
import http.server
import io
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
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)


ensure_deps()

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

W, H = 3840, 2160
FPS = 24
DUR = 28.0
NUM_FRAMES = int(FPS * DUR)

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "agent_video_4k.html"
HTML_PATH = SCRIPT_DIR / HTML_NAME
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()

SCALE = W / 1920.0  # 2.0 at 4K

SCENES = [
    (0.0, 5.0, "ZERO AI MEDIA MODELS", "Agent-Driven 3D Video", "Pure code, math & Three.js — no voice model, no video model."),
    (5.0, 11.0, "STEP 01 · CODE AS CINEMA", "The Agent Writes the Scene", "Procedural geometry, PBR materials, studio lighting & camera paths."),
    (11.0, 17.0, "STEP 02 · VIRTUAL CLOCK", "Deterministic Frame Stepping", "Headless Chromium calls window.renderAt(t) — zero stutter, any hardware."),
    (17.0, 23.0, "STEP 03 · 4K CI PIPELINE", "GitHub Actions + FFmpeg", "Push 4 KB of code from a 2 GB phone -> render 3840x2160 MP4 in the cloud."),
    (23.0, 28.0, "RESULT · 3840x2160 MP4", "Code Once. Render Anywhere.", "Three.js + Playwright + FFmpeg — 100% deterministic 4K pipeline."),
]


def find_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def start_local_server(directory):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))

    class QuietServer(socketserver.TCPServer):
        allow_reuse_address = True

    httpd = QuietServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def synth_peaceful_ambient(wav_path):
    """Pure math stereo ambient pad (no voice model, no external samples)."""
    sr = 48000
    n = int(sr * DUR)
    t = np.linspace(0.0, DUR, n, endpoint=False, dtype=np.float64)

    chords = [
        (0.0, 7.0, [130.81, 196.00, 246.94, 293.66]),
        (7.0, 14.0, [110.00, 164.81, 196.00, 246.94]),
        (14.0, 21.0, [87.31, 130.81, 164.81, 220.00]),
        (21.0, 28.0, [98.00, 146.83, 196.00, 246.94]),
    ]

    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    for start, end, freqs in chords:
        fade = 2.0
        env = np.clip((t - (start - 0.8)) / fade, 0.0, 1.0) * np.clip(((end + 0.8) - t) / fade, 0.0, 1.0)
        env = env * env * (3.0 - 2.0 * env)
        for idx, f in enumerate(freqs):
            detune = 1.0 + (idx - 1.5) * 0.0018
            sig = np.sin(2.0 * np.pi * f * detune * t) * 0.65 + np.sin(2.0 * np.pi * (f * 2.0) * t) * 0.12
            pan = 0.35 + 0.3 * (idx / max(1, len(freqs) - 1))
            left += env * sig * (1.0 - pan) * 0.12
            right += env * sig * pan * 0.12

    master_env = np.clip(t / 1.5, 0.0, 1.0) * np.clip((DUR - t) / 2.0, 0.0, 1.0)
    stereo = np.stack([left * master_env, right * master_env], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def draw_hud(im, t, f_badge, f_title, f_sub):
    d = ImageDraw.Draw(im, "RGBA")
    active = SCENES[-1]
    for sc in SCENES:
        if sc[0] <= t < sc[1]:
            active = sc
            break
    s, e, badge, title, sub = active
    lt = t - s
    alpha = int(255 * min(1.0, lt / 0.45) * min(1.0, max(0.0, (e - t) / 0.35)))
    if alpha <= 5:
        return

    margin_x = int(100 * SCALE)
    base_y = H - int(220 * SCALE)

    d.rectangle([0, H - int(310 * SCALE), W, H], fill=(6, 10, 18, int(alpha * 0.58)))

    bw = d.textlength(badge, font=f_badge)
    pad_x = int(18 * SCALE)
    badge_y = base_y - int(72 * SCALE)
    d.rounded_rectangle(
        [margin_x, badge_y, margin_x + bw + pad_x * 2, badge_y + int(38 * SCALE)],
        radius=int(8 * SCALE),
        fill=(0, 200, 255, int(alpha * 0.9)),
    )
    d.text((margin_x + pad_x, badge_y + int(19 * SCALE)), badge, font=f_badge, fill=(8, 12, 20, alpha), anchor="lm")
    d.text((margin_x, base_y), title, font=f_title, fill=(244, 248, 255, alpha), anchor="lt")
    d.text((margin_x, base_y + int(70 * SCALE)), sub, font=f_sub, fill=(185, 208, 235, alpha), anchor="lt")

    tag = "4K · 3840x2160 · THREE.JS"
    tw = d.textlength(tag, font=f_badge)
    d.text((W - margin_x - tw, int(52 * SCALE)), tag, font=f_badge, fill=(140, 210, 245, 200), anchor="lt")

    bar_w = W - margin_x * 2
    bar_y = H - int(42 * SCALE)
    d.rounded_rectangle([margin_x, bar_y, margin_x + bar_w, bar_y + int(6 * SCALE)], radius=3, fill=(40, 56, 80, 160))
    prog = min(1.0, max(0.0, t / DUR))
    d.rounded_rectangle([margin_x, bar_y, margin_x + int(bar_w * prog), bar_y + int(6 * SCALE)], radius=3, fill=(0, 216, 255, 230))


def main():
    if not HTML_PATH.exists():
        raise FileNotFoundError(f"Missing scene file: {HTML_PATH}")

    f_badge = find_font(int(20 * SCALE))
    f_title = find_font(int(54 * SCALE))
    f_sub = find_font(int(28 * SCALE))

    audio_path = SCRIPT_DIR / "ambient_pad.wav"
    print("[AUDIO] Synthesizing stereo ambient pad...", flush=True)
    synth_peaceful_ambient(audio_path)

    silent_mp4 = SCRIPT_DIR / "silent_4k.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        str(silent_mp4),
    ], stdin=subprocess.PIPE)

    httpd, port = start_local_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}"
    t0 = time.time()
    page_errors = []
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
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.on("pageerror", lambda err: (page_errors.append(str(err)), print(f"[PAGEERROR] {err}", flush=True)))
            page.goto(url, wait_until="load", timeout=60000)
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)

            for i in range(NUM_FRAMES):
                t = i / FPS
                data_url = page.evaluate(
                    "(t) => { window.renderAt(t); const c = document.querySelector('canvas'); return c.toDataURL('image/jpeg', 0.94); }",
                    t,
                )
                jpg_bytes = base64.b64decode(data_url.split(",", 1)[1])
                im = Image.open(io.BytesIO(jpg_bytes)).convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.LANCZOS)

                for ct in (5.0, 11.0, 17.0, 23.0):
                    dist = abs(t - ct)
                    if dist < 0.14:
                        alpha = (1.0 - dist / 0.14) * 0.35
                        im = Image.blend(im, Image.new("RGB", (W, H), (200, 238, 255)), alpha)

                draw_hud(im, t, f_badge, f_title, f_sub)
                enc.stdin.write(im.tobytes())
                if i % 48 == 0:
                    print(f"[FRAME] {i}/{NUM_FRAMES} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)

            browser.close()
    finally:
        httpd.shutdown()
        enc.stdin.close()
        enc.wait()

    if page_errors:
        raise RuntimeError(f"Page errors detected: {page_errors[:3]}")
    if enc.returncode != 0:
        raise RuntimeError(f"FFmpeg video encode failed with code {enc.returncode}")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(silent_mp4),
        "-i", str(audio_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
