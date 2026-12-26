# run 2026-12-26T08:17:03.001Z
# Viral Three.js Shorts Renderer — Reel #2: Nobody Remembers YESTERDAY...
# Runs on GitHub Actions via Playwright + Headless Chromium + SwiftShader + FFmpeg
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

W, H = 720, 1280
FPS = 24
DUR = 20.0
NUM_FRAMES = int(FPS * DUR)

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "story_yesterday.html"
HTML_PATH = SCRIPT_DIR / HTML_NAME
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()

SCENES = [
    (0.0, 6.0, "MIDNIGHT GLITCH", "DEC 26 -> DEC 25",
     ["Everyone", "woke", "up", "and", "forgot", "YESTERDAY."], (34, 211, 238)),
    (6.0, 13.0, "TIME REVERSAL", "CLOCKS SPIN BACK",
     ["At", "midnight,", "every", "clock", "ran", "BACKWARD."], (245, 158, 11)),
    (13.0, 20.0, "PLOT TWIST", "STUCK FOREVER",
     ["The", "calendar", "never", "turned", "to", "TOMORROW."], (163, 230, 53)),
]
CUT_TIMES = (6.0, 13.0)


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


def synth_audio(wav_path):
    sr = 48000
    n = int(sr * DUR)
    t = np.linspace(0.0, DUR, n, endpoint=False, dtype=np.float64)
    # Eerie midnight drone + reverse clock ticking
    drone = np.sin(2.0 * np.pi * 65.4 * t) * 0.16 + np.sin(2.0 * np.pi * 98.0 * t) * 0.10
    drone *= (0.7 + 0.3 * np.sin(2.0 * np.pi * 0.35 * t))
    tick_rate = np.where(t < 6.0, 1.0, 3.5)
    tick = np.exp(-((t * tick_rate) % 1.0) * 36.0) * np.sin(2.0 * np.pi * 1200.0 * t) * 0.09
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n)
    whoosh = np.zeros(n)
    for ct in CUT_TIMES:
        whoosh += noise * np.exp(-((t - ct) ** 2) / (2.0 * 0.09 ** 2)) * 0.14
    master = np.clip(t / 0.4, 0.0, 1.0) * np.clip((DUR - t) / 0.8, 0.0, 1.0)
    sig = (drone + tick + whoosh) * master
    stereo = np.stack([sig * 0.95, sig * 1.05], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm.tobytes())


def draw_hud(im, t, f_badge, f_title, f_cap):
    d = ImageDraw.Draw(im, "RGBA")
    active = SCENES[-1]
    for sc in SCENES:
        if sc[0] <= t < sc[1]:
            active = sc
            break
    s, e, badge, title, words, accent = active
    lt = t - s
    dur_sc = max(0.01, e - s)
    alpha = int(255 * min(1.0, lt / 0.25) * min(1.0, max(0.0, (e - t) / 0.22)))
    d.rectangle([0, 0, W, 10], fill=(15, 23, 42, 180))
    d.rectangle([0, 0, int(W * min(1.0, max(0.0, t / DUR))), 10], fill=(*accent, 255))
    bw = d.textlength(badge, font=f_badge)
    px = 20
    bx = (W - (bw + px * 2)) / 2
    by = 62
    d.rounded_rectangle([bx, by, bx + bw + px * 2, by + 40], radius=10, fill=(*accent, int(alpha * 0.94)))
    d.text((W / 2, by + 20), badge, font=f_badge, fill=(10, 14, 22, alpha), anchor="mm")
    d.text((W / 2 + 2, by + 78), title, font=f_title, fill=(0, 0, 0, int(alpha * 0.65)), anchor="mm")
    d.text((W / 2, by + 76), title, font=f_title, fill=(248, 250, 252, alpha), anchor="mm")

    n_words = len(words)
    w_idx = min(n_words - 1, int((lt / dur_sc) * n_words))
    lines = [words[:3], words[3:]]
    base_y = int(H * 0.735)
    sp = d.textlength(" ", font=f_cap)
    fi = 0
    for li, line in enumerate(lines):
        tw = sum(d.textlength(w, font=f_cap) for w in line) + sp * (len(line) - 1)
        x = (W - tw) / 2
        y = base_y + li * 60
        for w in line:
            ww = d.textlength(w, font=f_cap)
            if fi == w_idx:
                d.rounded_rectangle([x - 10, y - 28, x + ww + 10, y + 28], radius=10, fill=(*accent, int(alpha * 0.96)))
                d.text((x + ww / 2, y), w, font=f_cap, fill=(10, 14, 22, alpha), anchor="mm")
            else:
                d.text((x + ww / 2 + 2, y + 2), w, font=f_cap, fill=(0, 0, 0, int(alpha * 0.75)), anchor="mm")
                d.text((x + ww / 2, y), w, font=f_cap, fill=(248, 250, 252, alpha), anchor="mm")
            x += ww + sp
            fi += 1


def main():
    f_badge, f_title, f_cap = find_font(22), find_font(40), find_font(40)
    audio_path = SCRIPT_DIR / "audio.wav"
    synth_audio(audio_path)
    silent_mp4 = SCRIPT_DIR / "silent.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        str(silent_mp4),
    ], stdin=subprocess.PIPE)
    httpd, port = start_local_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=[
                "--no-sandbox", "--disable-dev-shm-usage", "--disable-web-security",
                "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--enable-webgl",
            ])
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.goto(url, wait_until="load", timeout=60000)
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)
            for i in range(NUM_FRAMES):
                t = i / FPS
                data_url = page.evaluate("(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/jpeg', 0.94); }", t)
                im = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")
                if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS)
                for ct in CUT_TIMES:
                    dist = abs(t - ct)
                    if dist < 0.14:
                        im = Image.blend(im, Image.new("RGB", (W, H), (200, 245, 255)), (1.0 - dist / 0.14) * 0.42)
                draw_hud(im, t, f_badge, f_title, f_cap)
                enc.stdin.write(im.tobytes())
            browser.close()
    finally:
        httpd.shutdown(); enc.stdin.close(); enc.wait()
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(silent_mp4), "-i", str(audio_path),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)


if __name__ == "__main__":
    main()
