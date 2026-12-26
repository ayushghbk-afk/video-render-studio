import base64
import functools
import http.server
import importlib.util
import io
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path


def ensure_deps():
    missing = [pkg for mod, pkg in (("numpy", "numpy"), ("PIL", "pillow"), ("playwright", "playwright")) if importlib.util.find_spec(mod) is None]
    if missing:
        print(f"[SETUP] Installing {missing}...", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *missing], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)


ensure_deps()

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

SCRIPT_DIR = Path(__file__).resolve().parent
TIMELINE = json.loads((SCRIPT_DIR / "timeline.json").read_text(encoding="utf-8"))
W = int(os.environ.get("RENDER_W", "1080"))
H = int(os.environ.get("RENDER_H", "1920"))
FPS = int(os.environ.get("RENDER_FPS", str(TIMELINE.get("fps", 30))))
DUR = float(TIMELINE["totalDuration"])
NUM_FRAMES = int(round(DUR * FPS))
SCALE = W / 1080.0

HTML_NAME = "internet_works.html"
AUDIO_PATH = SCRIPT_DIR / "audio" / "mix.m4a"
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", str(SCRIPT_DIR / "video.mp4"))).resolve()
COVER_PNG = OUT_MP4.with_name("cover.png")
PREV_DIR = OUT_MP4.parent / "previews"
PREV_DIR.mkdir(parents=True, exist_ok=True)
PREV_TIMES = {round((s["sceneStart"] + s["sceneEnd"]) * 0.5, 2): s["id"] for s in TIMELINE["segments"]}


def find_font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if os.path.exists(p):
            return ImageFont.truetype(p, max(10, int(size)))
    return ImageFont.load_default()


def start_server(directory):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    class Quiet(socketserver.TCPServer):
        allow_reuse_address = True
    httpd = Quiet(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def draw_hud(im, t, f_badge, f_title, f_cap):
    d = ImageDraw.Draw(im, "RGBA")
    segs = TIMELINE["segments"]
    active = segs[-1]
    for sc in segs:
        if sc["sceneStart"] <= t < sc["sceneEnd"]:
            active = sc
            break

    s, e = active["sceneStart"], active["sceneEnd"]
    alpha = int(255 * min(1.0, (t - s) / 0.28) * min(1.0, max(0.0, (e - t) / 0.22)))
    safe_left = int(68 * SCALE)
    safe_right = int(W - 150 * SCALE)  # leave right Shorts action bar clear
    cx = (safe_left + safe_right) // 2

    # Top badge + title safely BELOW top 11% margin (y >= 225px @ 1920)
    if alpha > 12:
        badge_y = int(232 * SCALE)
        bw = d.textlength(active["badge"], font=f_badge)
        px, ph = int(22 * SCALE), int(48 * SCALE)
        d.rounded_rectangle(
            [cx - bw / 2 - px, badge_y, cx + bw / 2 + px, badge_y + ph],
            radius=int(12 * SCALE),
            fill=(255, 107, 87, int(alpha * 0.94)),
        )
        d.text((cx, badge_y + ph / 2), active["badge"], font=f_badge, fill=(255, 255, 255, alpha), anchor="mm")

        title_y = badge_y + ph + int(42 * SCALE)
        # High-contrast title color matched to light studio vs dark ocean scene
        is_dark = (active["id"] == "s05_cable")
        title_fg = (255, 255, 255, alpha) if is_dark else (30, 41, 59, alpha)
        if is_dark:
            d.text((cx + 3 * SCALE, title_y + 3 * SCALE), active["title"], font=f_title, fill=(8, 18, 32, int(alpha * 0.7)), anchor="mm")
        d.text((cx, title_y), active["title"], font=f_title, fill=title_fg, anchor="mm")

    # Word-chunk captions inside YouTube Shorts safe zone (y ≈ 1240–1370 px @ 1920)
    cap = None
    for c in TIMELINE["captions"]:
        if c["tStart"] <= t < c["tEnd"]:
            cap = c
            break
    if cap:
        cap_y = int(1345 * SCALE)
        txt = cap["text"].upper()
        tw = d.textlength(txt, font=f_cap)
        cpx, cpy = int(24 * SCALE), int(16 * SCALE)
        d.rounded_rectangle(
            [cx - tw / 2 - cpx, cap_y - int(32 * SCALE) - cpy / 2, cx + tw / 2 + cpx, cap_y + int(32 * SCALE) + cpy / 2],
            radius=int(14 * SCALE),
            fill=(15, 23, 42, 208),
        )
        d.text((cx, cap_y), txt, font=f_cap, fill=(254, 240, 138, 255), anchor="mm")

    # Subtle bottom progress hairline above UI zone
    bar_y = int(1424 * SCALE)
    bar_w = safe_right - safe_left
    d.rounded_rectangle([safe_left, bar_y, safe_right, bar_y + max(3, int(6 * SCALE))], radius=3, fill=(255, 255, 255, 70))
    prog = min(1.0, max(0.0, t / DUR))
    d.rounded_rectangle([safe_left, bar_y, safe_left + int(bar_w * prog), bar_y + max(3, int(6 * SCALE))], radius=3, fill=(255, 184, 48, 235))


def main():
    f_badge = find_font(26 * SCALE)
    f_title = find_font(58 * SCALE)
    f_cap = find_font(44 * SCALE)

    silent_mp4 = SCRIPT_DIR / "_silent.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high",
        str(silent_mp4),
    ], stdin=subprocess.PIPE)

    httpd, port = start_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}?w={W}&h={H}&capture=1"
    errors = []
    t0 = time.time()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=[
                "--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
                "--disable-web-security", "--use-gl=angle", "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
                "--force-color-profile=srgb", "--enable-webgl",
            ])
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.on("pageerror", lambda e: (errors.append(f"pageerror:{e}"), print(f"[PAGEERROR] {e}", flush=True)))
            page.on("console", lambda m: (errors.append(f"console.error:{m.text}"), print(f"[CONSOLE] {m.text}", flush=True)) if m.type == "error" else None)
            page.goto(url, wait_until="load", timeout=90000)
            page.wait_for_function("() => window.__READY__ === true", timeout=90000)

            for i in range(NUM_FRAMES):
                t = i / FPS
                data_url = page.evaluate(
                    "(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/jpeg', 0.93); }",
                    t,
                )
                im = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.LANCZOS)

                # Soft crisp white flash across hard scene transitions
                for ct in [s["sceneStart"] for s in TIMELINE["segments"][1:]]:
                    dist = abs(t - ct)
                    if dist < 0.09:
                        im = Image.blend(im, Image.new("RGB", (W, H), (255, 250, 240)), (1 - dist / 0.09) * 0.42)

                draw_hud(im, t, f_badge, f_title, f_cap)
                if i == 15:
                    im.save(COVER_PNG)
                for pt, pid in PREV_TIMES.items():
                    if abs(i - int(round(pt * FPS))) == 0:
                        im.resize((360, 640), Image.LANCZOS).save(PREV_DIR / f"{pid}.jpg", quality=88)
                enc.stdin.write(im.tobytes())
                if i % 90 == 0 or i == NUM_FRAMES - 1:
                    print(f"[FRAME] {i+1}/{NUM_FRAMES} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
            browser.close()
    finally:
        httpd.shutdown()
        enc.stdin.close()
        enc.wait()

    if errors:
        raise RuntimeError(f"Browser errors detected: {errors[:5]}")
    if enc.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed rc={enc.returncode}")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(silent_mp4), "-i", str(AUDIO_PATH),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
