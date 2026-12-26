# run 2026-12-26T08:19:03.601Z
# Viral Three.js Short — Reel #3: Your Shadow Grows Every Time You Lie (10s fast render)
import base64
import functools
import http.server
import io
import os
import socketserver
import subprocess
import sys
import threading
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
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *missing], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)


ensure_deps()

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

W, H = 720, 1280
FPS = 24
DUR = 10.0
NUM_FRAMES = int(FPS * DUR)

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "story_shadow_lie.html"
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()

SCENES = [
    (0.0, 3.5, "RULE #1", "NEVER LIE HERE", ["Your", "shadow", "grows", "every", "lie."], (34, 211, 238)),
    (3.5, 7.0, "WARNING", "IT'S WATCHING", ["One", "tiny", "lie...", "it", "STRETCHES."], (245, 158, 11)),
    (7.0, 10.0, "PLOT TWIST", "LOOK DOWN", ["Don't", "blink", "at", "0:08."], (255, 59, 79)),
]


def find_font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def start_server(d):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d))
    class S(socketserver.TCPServer):
        allow_reuse_address = True
    httpd = S(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def synth_audio(path):
    sr = 48000
    t = np.linspace(0.0, DUR, int(sr * DUR), endpoint=False)
    drone = np.sin(2 * np.pi * 55 * t) * 0.22 + np.sin(2 * np.pi * 82.4 * t) * 0.12
    rise = np.clip((t - 4.0) / 6.0, 0.0, 1.0)
    tension = np.sin(2 * np.pi * (110 + rise * 220) * t) * 0.08 * rise
    env = np.clip(t / 0.25, 0, 1) * np.clip((DUR - t) / 0.4, 0, 1)
    sig = (drone + tension) * env
    pcm = np.clip(np.stack([sig, sig], axis=1) * 32767, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm.tobytes())


def draw_hud(im, t, fb, ft, fc):
    d = ImageDraw.Draw(im, "RGBA")
    s, e, badge, title, words, accent = next((sc for sc in SCENES if sc[0] <= t < sc[1]), SCENES[-1])
    lt, ds = t - s, max(0.01, e - s)
    d.rectangle([0, 0, W, 10], fill=(15, 23, 42, 180))
    d.rectangle([0, 0, int(W * min(1, t / DUR)), 10], fill=(*accent, 255))
    bw = d.textlength(badge, font=fb)
    d.rounded_rectangle([(W - bw - 40) / 2, 62, (W + bw + 40) / 2, 102], radius=10, fill=(*accent, 240))
    d.text((W / 2, 82), badge, font=fb, fill=(10, 14, 22, 255), anchor="mm")
    d.text((W / 2, 138), title, font=ft, fill=(248, 250, 252, 255), anchor="mm")
    wi = min(len(words) - 1, int((lt / ds) * len(words)))
    sp = d.textlength(" ", font=fc)
    tw = sum(d.textlength(w, font=fc) for w in words) + sp * (len(words) - 1)
    x, y = (W - tw) / 2, int(H * 0.74)
    for i, w in enumerate(words):
        ww = d.textlength(w, font=fc)
        if i == wi:
            d.rounded_rectangle([x - 8, y - 26, x + ww + 8, y + 26], radius=10, fill=(*accent, 245))
            d.text((x + ww / 2, y), w, font=fc, fill=(10, 14, 22, 255), anchor="mm")
        else:
            d.text((x + ww / 2, y), w, font=fc, fill=(248, 250, 252, 255), anchor="mm")
        x += ww + sp


def main():
    fb, ft, fc = find_font(22), find_font(42), find_font(38)
    ap = SCRIPT_DIR / "audio.wav"
    synth_audio(ap)
    smp4 = SCRIPT_DIR / "silent.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", str(smp4),
    ], stdin=subprocess.PIPE)
    httpd, port = start_server(SCRIPT_DIR)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, args=[
                "--no-sandbox", "--disable-dev-shm-usage", "--disable-web-security",
                "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--enable-webgl",
            ])
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.goto(f"http://127.0.0.1:{port}/{HTML_NAME}", wait_until="load", timeout=60000)
            pg.wait_for_function("() => window.__READY__ === true", timeout=60000)
            for i in range(NUM_FRAMES):
                t = i / FPS
                # Stretch 10s across the 18s animation range so shadow stretches dramatically!
                du = pg.evaluate("(t) => { window.renderAt(t * 1.7); return document.querySelector('canvas').toDataURL('image/jpeg', 0.92); }", t)
                im = Image.open(io.BytesIO(base64.b64decode(du.split(",", 1)[1]))).convert("RGB")
                if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS)
                draw_hud(im, t, fb, ft, fc)
                enc.stdin.write(im.tobytes())
            b.close()
    finally:
        httpd.shutdown(); enc.stdin.close(); enc.wait()
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(smp4), "-i", str(ap),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)


if __name__ == "__main__":
    main()
