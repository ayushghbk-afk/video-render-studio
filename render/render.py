# run 2026-12-25T09:58:01.102Z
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

W, H = 1080, 1920
SRC_FPS = 30
OUT_FPS = 60
DUR = 34.4
NUM_FRAMES = int(SRC_FPS * DUR)

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "blue_led.html"
HTML_PATH = SCRIPT_DIR / HTML_NAME
AUDIO_OVERRIDE = SCRIPT_DIR / "blue_led_peaceful.m4a"
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()

SCALE = W / 720.0

CAPTIONS = [
    (0.0, 4.2, "Why did scientists take 30 years just to make a blue light?", "30 YEARS", "1962 \u2192 1993"),
    (4.2, 9.8, "Inside an LED, electricity pushes electrons off a cliff into empty holes.", "LED PHYSICS", "ELECTRON DROP"),
    (9.8, 13.8, "The higher the cliff, the more energy the flash of light carries.", "BANDGAP", "HIGHER = BLUER"),
    (13.8, 17.0, "Red is a tiny hop, and green is a bit taller.", "1.8 \u2192 2.2 eV", "RED & GREEN"),
    (17.0, 22.8, "Blue needs 3.4 electron volts \u2014 and every crystal kept cracking.", "3.4 eV", "MATERIAL DEFECTS"),
    (22.8, 28.2, "Then Shuji Nakamura stacked gallium nitride inside a layered sandwich.", "GaN", "1993 BREAKTHROUGH"),
    (28.2, 34.4, "One switch turned blue sparks into every LED bulb, phone, and TV.", "WHITE LED", "BLUE + PHOSPHOR"),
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
    """Generate a slow, warm, peaceful ambient pad (low volume, no harsh SFX)."""
    sr = 48000
    n = int(sr * DUR)
    t = np.linspace(0.0, DUR, n, endpoint=False, dtype=np.float64)

    chords = [
        (0.0, 8.6, [130.81, 196.00, 246.94, 293.66]),
        (8.6, 17.2, [110.00, 164.81, 196.00, 246.94]),
        (17.2, 25.8, [87.31, 130.81, 164.81, 220.00]),
        (25.8, 34.4, [98.00, 146.83, 196.00, 246.94]),
    ]

    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    for start, end, freqs in chords:
        fade = 2.2
        env = np.clip((t - (start - 0.9)) / fade, 0.0, 1.0) * np.clip(((end + 0.9) - t) / fade, 0.0, 1.0)
        env = env * env * (3.0 - 2.0 * env)
        for idx, f in enumerate(freqs):
            detune = 0.0022 * (idx - 1.5)
            lfo = 1.0 + 0.07 * np.sin(2.0 * np.pi * (0.08 + 0.02 * idx) * t + idx)
            left += env * lfo * (
                np.sin(2.0 * np.pi * f * (1.0 + detune) * t)
                + 0.16 * np.sin(2.0 * np.pi * f * 2.0 * t)
            ) / len(freqs)
            right += env * lfo * (
                np.sin(2.0 * np.pi * f * (1.0 - detune) * t + 0.35)
                + 0.16 * np.sin(2.0 * np.pi * f * 2.0 * t + 0.2)
            ) / len(freqs)

    master_env = np.clip(t / 1.8, 0.0, 1.0) * np.clip((DUR - t) / 2.6, 0.0, 1.0)
    left = np.tanh(left * 0.20 * master_env)
    right = np.tanh(right * 0.20 * master_env)

    pcm = (np.clip(np.stack([left, right], axis=1), -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def draw_overlay(im, t, f_cap, f_num, f_sub):
    d = ImageDraw.Draw(im)
    seg = CAPTIONS[-1]
    for s in CAPTIONS:
        if s[0] <= t < s[1]:
            seg = s
            break
    s0, s1, text, big_num, sub_lbl = seg
    lt = t - s0
    dur = s1 - s0

    bar_x = int(42 * SCALE)
    bar_y = int(46 * SCALE)
    bar_h = int(6 * SCALE)
    d.rectangle([bar_x, bar_y, W - bar_x, bar_y + bar_h], fill=(40, 52, 70))
    fill_w = int((W - 2 * bar_x) * (t / DUR))
    d.rectangle([bar_x, bar_y, bar_x + fill_w, bar_y + bar_h], fill=(0, 210, 255))

    pop = 1.0 - (1.0 - min(1.0, lt / 0.22)) ** 3
    y_call = int((128 - (1.0 - pop) * 18) * SCALE)
    d.text((W // 2, y_call), big_num, font=f_num, fill=(255, 255, 255), anchor="mm",
           stroke_width=max(2, int(4 * SCALE)), stroke_fill=(10, 14, 22))
    d.text((W // 2, y_call + int(52 * SCALE)), sub_lbl, font=f_sub, fill=(0, 216, 255), anchor="mm",
           stroke_width=max(1, int(2 * SCALE)), stroke_fill=(10, 14, 22))

    words = text.split()
    active_idx = min(len(words) - 1, max(0, int((lt / max(0.3, dur * 0.92)) * len(words))))
    lines = [" ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
    line_start_word = 0
    base_y = int(955 * SCALE)
    for li, line in enumerate(lines):
        lwords = line.split()
        total_w = sum(d.textlength(w + " ", font=f_cap) for w in lwords)
        cur_x = (W - total_w) / 2
        ly = base_y + li * int(58 * SCALE)
        for wi, w in enumerate(lwords):
            global_wi = line_start_word + wi
            ww = d.textlength(w, font=f_cap)
            if global_wi == active_idx:
                pad_x = int(8 * SCALE)
                pad_top = int(24 * SCALE)
                pad_bot = int(26 * SCALE)
                d.rounded_rectangle(
                    [cur_x - pad_x, ly - pad_top, cur_x + ww + pad_x, ly + pad_bot],
                    radius=int(10 * SCALE),
                    fill=(0, 196, 255),
                )
                d.text((cur_x, ly), w, font=f_cap, fill=(10, 14, 22), anchor="lm")
            else:
                d.text((cur_x, ly), w, font=f_cap, fill=(242, 246, 255), anchor="lm",
                       stroke_width=max(2, int(3 * SCALE)), stroke_fill=(10, 14, 22))
            cur_x += d.textlength(w + " ", font=f_cap)
        line_start_word += len(lwords)


def main():
    if not HTML_PATH.exists():
        raise FileNotFoundError(f"Missing scene file: {HTML_PATH}")

    f_cap = find_font(int(42 * SCALE))
    f_num = find_font(int(64 * SCALE))
    f_sub = find_font(int(24 * SCALE))

    audio_path = AUDIO_OVERRIDE
    if not audio_path.exists():
        audio_path = SCRIPT_DIR / "peaceful_pad.wav"
        print("[AUDIO] Synthesizing slow peaceful ambient pad...", flush=True)
        synth_peaceful_ambient(audio_path)
    else:
        print(f"[AUDIO] Using {audio_path}", flush=True)

    silent_mp4 = SCRIPT_DIR / "silent_1080p60.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(SRC_FPS), "-i", "-",
        "-vf", f"minterpolate=fps={OUT_FPS}:mi_mode=blend",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        str(silent_mp4),
    ], stdin=subprocess.PIPE)

    httpd, port = start_local_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}"
    t0 = time.time()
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
            page = browser.new_page(viewport={"width": 720, "height": 1280}, device_scale_factor=1)
            page.on("pageerror", lambda err: print(f"[PAGEERROR] {err}", flush=True))
            page.goto(url, wait_until="load", timeout=60000)
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)

            for i in range(NUM_FRAMES):
                t = i / SRC_FPS
                data_url = page.evaluate(
                    "(t) => { window.renderAt(t); const c = document.querySelector('canvas'); return c.toDataURL('image/jpeg', 0.95); }",
                    t,
                )
                jpg_bytes = base64.b64decode(data_url.split(",", 1)[1])
                im = Image.open(io.BytesIO(jpg_bytes)).convert("RGB").resize((W, H), Image.LANCZOS)

                for ct in (4.3, 9.8, 13.8, 17.0, 22.8, 28.2):
                    dist = abs(t - ct)
                    if dist < 0.14:
                        alpha = (1.0 - dist / 0.14) * 0.42
                        im = Image.blend(im, Image.new("RGB", (W, H), (210, 238, 255)), alpha)

                draw_overlay(im, t, f_cap, f_num, f_sub)
                enc.stdin.write(im.tobytes())
                if i % 90 == 0:
                    print(f"[FRAME] {i}/{NUM_FRAMES} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)

            browser.close()
    finally:
        httpd.shutdown()
        enc.stdin.close()
        enc.wait()

    if enc.returncode != 0:
        raise RuntimeError(f"FFmpeg video encode failed with code {enc.returncode}")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(silent_mp4),
        "-i", str(audio_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
