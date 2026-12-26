# run 2026-12-26T08:00:54.919Z
# Viral Three.js Shorts Renderer — MINI EV (MH12WJ0021) Physics Explainer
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
DUR = 30.0
NUM_FRAMES = int(FPS * DUR)

SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "mini_ev_short.html"
HTML_PATH = SCRIPT_DIR / HTML_NAME
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()

# (start, end, badge, headline, caption_words, accent_rgb)
SCENES = [
    (0.0, 5.5, "MH12WJ0021", "GREEN PLATE PHYSICS",
     ["Why", "does", "this", "MINI", "have", "a", "GREEN", "plate?"], (34, 211, 238)),
    (5.5, 11.5, "X-RAY VIEW", "400V SKATEBOARD",
     ["No", "engine.", "Just", "a", "400V", "battery", "and", "motor."], (34, 211, 238)),
    (11.5, 18.0, "TORQUE TEST", "0 RPM = MAX PULL",
     ["Petrol", "waits", "for", "RPM.", "EV", "hits", "100%", "instantly."], (245, 158, 11)),
    (18.0, 24.0, "ENERGY LOOP", "REGEN BRAKING",
     ["Let", "off", "the", "pedal", "and", "the", "wheels", "recharge."], (163, 230, 53)),
    (24.0, 30.0, "VERDICT", "ZERO TAILPIPE",
     ["Silent,", "instant,", "and", "green", "plate", "approved."], (163, 230, 53)),
]

CUT_TIMES = (5.5, 11.5, 18.0, 24.0)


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
    """Pure math stereo studio score: sunset ambient pad + pulse + whooshes + EV sweep + regen chime."""
    sr = 48000
    n = int(sr * DUR)
    t = np.linspace(0.0, DUR, n, endpoint=False, dtype=np.float64)

    chords = [
        (0.0, 5.5, [130.81, 196.00, 246.94, 329.63]),
        (5.5, 11.5, [110.00, 164.81, 196.00, 261.63]),
        (11.5, 18.0, [98.00, 146.83, 196.00, 246.94]),
        (18.0, 24.0, [110.00, 164.81, 220.00, 277.18]),
        (24.0, 30.0, [130.81, 196.00, 246.94, 329.63]),
    ]

    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # Ambient synth bed
    for s, e, freqs in chords:
        env = np.clip((t - (s - 0.5)) / 0.9, 0.0, 1.0) * np.clip(((e + 0.5) - t) / 0.9, 0.0, 1.0)
        for idx, f in enumerate(freqs):
            det = 1.0 + (idx - 1.5) * 0.0022
            sig = np.sin(2.0 * np.pi * f * det * t) * 0.55 + np.sin(2.0 * np.pi * (f * 2.0) * t) * 0.1
            pan = 0.3 + 0.4 * (idx / max(1, len(freqs) - 1))
            left += env * sig * (1.0 - pan) * 0.14
            right += env * sig * pan * 0.14

    # Subtle kinetic bass pulse
    pulse = np.exp(-((t * 2.0) % 1.0) * 6.5) * np.sin(2.0 * np.pi * 65.4 * t) * 0.16
    left += pulse
    right += pulse

    # EV high-tech whine sweep during split-screen (11.5-18.0s)
    m_ev = (t >= 11.5) & (t < 18.0)
    lt_ev = np.clip((t - 11.5) / 6.5, 0.0, 1.0)
    f_ev = 280.0 + lt_ev * 920.0
    ev_sig = np.sin(2.0 * np.pi * np.cumsum(f_ev / sr)) * 0.07 * m_ev * np.sin(lt_ev * np.pi)
    left += ev_sig * 0.8
    right += ev_sig * 1.1

    # Regen chime at 20.3s
    m_ch = (t >= 20.3) & (t < 22.8)
    dt_ch = np.maximum(0.0, t - 20.3)
    chime = (np.sin(2.0 * np.pi * 880.0 * dt_ch) * 0.5 + np.sin(2.0 * np.pi * 1318.5 * dt_ch) * 0.5)
    chime *= np.exp(-dt_ch * 2.4) * m_ch * 0.14
    left += chime
    right += chime

    # Transition whooshes
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(n)
    for ct in CUT_TIMES:
        env = np.exp(-((t - ct) ** 2) / (2.0 * 0.08 ** 2))
        w_sig = noise * env * 0.12
        left += w_sig
        right += w_sig

    master = np.clip(t / 0.6, 0.0, 1.0) * np.clip((DUR - t) / 1.2, 0.0, 1.0)
    stereo = np.stack([left * master, right * master], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def draw_hud(im, t, f_badge, f_title, f_cap, f_split):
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

    # Top progress bar
    d.rectangle([0, 0, W, 10], fill=(15, 23, 42, 180))
    prog = min(1.0, max(0.0, t / DUR))
    d.rectangle([0, 0, int(W * prog), 10], fill=(*accent, 255))

    # Top safe badge & headline
    bw = d.textlength(badge, font=f_badge)
    px = 20
    bx = (W - (bw + px * 2)) / 2
    by = 62
    d.rounded_rectangle([bx, by, bx + bw + px * 2, by + 40], radius=10, fill=(*accent, int(alpha * 0.94)))
    d.text((W / 2, by + 20), badge, font=f_badge, fill=(10, 14, 22, alpha), anchor="mm")
    d.text((W / 2 + 2, by + 76 + 2), title, font=f_title, fill=(0, 0, 0, int(alpha * 0.65)), anchor="mm")
    d.text((W / 2, by + 76), title, font=f_title, fill=(248, 250, 252, alpha), anchor="mm")

    # Split-screen divider labels in Scene 3
    if 11.5 <= t < 18.0:
        d.rectangle([0, H // 2 - 4, W, H // 2 + 4], fill=(15, 23, 42, 235))
        d.rounded_rectangle([24, 196, 260, 238], radius=8, fill=(245, 158, 11, 225))
        d.text((142, 217), "PETROL: LAGS RPM", font=f_split, fill=(10, 14, 22, 255), anchor="mm")
        d.rounded_rectangle([24, H // 2 + 22, 286, H // 2 + 64], radius=8, fill=(34, 211, 238, 225))
        d.text((155, H // 2 + 43), "EV: INSTANT 100%", font=f_split, fill=(10, 14, 22, 255), anchor="mm")

    # Word-synced kinetic captions in lower safe zone (y = 0.74 * H, bottom 18% completely clear)
    n_words = len(words)
    w_idx = min(n_words - 1, int((lt / dur_sc) * n_words))
    lines = [words[:4], words[4:]] if n_words > 5 else [words]
    base_y = int(H * 0.735)
    space_w = d.textlength(" ", font=f_cap)

    flat_i = 0
    for li, line in enumerate(lines):
        total_w = sum(d.textlength(w, font=f_cap) for w in line) + space_w * (len(line) - 1)
        x = (W - total_w) / 2
        y = base_y + li * 58
        for w in line:
            ww = d.textlength(w, font=f_cap)
            if flat_i == w_idx:
                d.rounded_rectangle([x - 10, y - 28, x + ww + 10, y + 28], radius=10, fill=(*accent, int(alpha * 0.96)))
                d.text((x + ww / 2, y), w, font=f_cap, fill=(10, 14, 22, alpha), anchor="mm")
            else:
                d.text((x + ww / 2 + 2, y + 2), w, font=f_cap, fill=(0, 0, 0, int(alpha * 0.75)), anchor="mm")
                d.text((x + ww / 2, y), w, font=f_cap, fill=(248, 250, 252, alpha), anchor="mm")
            x += ww + space_w
            flat_i += 1


def main():
    if not HTML_PATH.exists():
        raise FileNotFoundError(f"Missing scene file: {HTML_PATH}")

    f_badge = find_font(22)
    f_title = find_font(40)
    f_cap = find_font(38)
    f_split = find_font(19)

    audio_path = SCRIPT_DIR / "audio.wav"
    print("[AUDIO] Synthesizing stereo soundtrack + SFX...", flush=True)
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

                # Fast cyan/white flash transition on scene cuts
                for ct in CUT_TIMES:
                    dist = abs(t - ct)
                    if dist < 0.14:
                        alpha = (1.0 - dist / 0.14) * 0.42
                        im = Image.blend(im, Image.new("RGB", (W, H), (200, 245, 255)), alpha)

                draw_hud(im, t, f_badge, f_title, f_cap, f_split)
                enc.stdin.write(im.tobytes())
                if i % 72 == 0:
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
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
