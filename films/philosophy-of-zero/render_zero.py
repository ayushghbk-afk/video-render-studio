import base64, functools, http.server, importlib.util, io, json, os
import socketserver, subprocess, sys, threading, time
from pathlib import Path

def ensure_deps():
    missing = [pkg for mod, pkg in (("numpy", "numpy"), ("PIL", "pillow"), ("playwright", "playwright")) if importlib.util.find_spec(mod) is None]
    if missing:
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

HTML_NAME = "zero_philosophy.html"
AUDIO_PATH = SCRIPT_DIR / "audio" / "mix.m4a"
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", str(SCRIPT_DIR / "video.mp4"))).resolve()
COVER_PNG = OUT_MP4.with_name("cover.png")
PREV_DIR = OUT_MP4.parent / "previews"
PREV_DIR.mkdir(parents=True, exist_ok=True)
PREV_TIMES = {round((s["sceneStart"] + s["sceneEnd"]) * 0.5, 2): s["id"] for s in TIMELINE["segments"]}

def find_font(size, bold=True):
    cands = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
        if bold else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]
    )
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, max(10, int(size)))
    return ImageFont.load_default()

def start_server(directory):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    class Q(socketserver.TCPServer): allow_reuse_address = True
    httpd = Q(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

def draw_hud(im, t, f_top, f_big, f_cap):
    """Minimal isDrYdxELi8 / Dan Koe 2-tier floating typography (NO pill boxes!)."""
    d = ImageDraw.Draw(im, "RGBA")
    segs = TIMELINE["segments"]
    active = segs[-1]
    for sc in segs:
        if sc["sceneStart"] <= t < sc["sceneEnd"]:
            active = sc
            break
    s, e = active["sceneStart"], active["sceneEnd"]
    alpha = int(255 * min(1.0, (t - s) / 0.45) * min(1.0, max(0.0, (e - t) / 0.35)))
    cx = W // 2

    if alpha > 8:
        top_y = int(310 * SCALE)
        big_y = int(388 * SCALE)
        # Quiet lowercase setup line
        d.text((cx + 2 * SCALE, top_y + 2 * SCALE), active["top"], font=f_top, fill=(0, 0, 0, int(alpha * 0.65)), anchor="mm")
        d.text((cx, top_y), active["top"], font=f_top, fill=(215, 224, 240, int(alpha * 0.88)), anchor="mm")
        # Big bold ALL-CAPS punch word (soft warm gold-ivory glow)
        d.text((cx + 3 * SCALE, big_y + 3 * SCALE), active["big"], font=f_big, fill=(0, 0, 0, int(alpha * 0.75)), anchor="mm")
        d.text((cx, big_y), active["big"], font=f_big, fill=(254, 243, 199, alpha), anchor="mm")

    # Minimal floating subtitle (no dark box, soft shadow) inside Shorts safe zone
    cap = next((c for c in TIMELINE["captions"] if c["tStart"] <= t < c["tEnd"]), None)
    if cap:
        cy = int(1345 * SCALE)
        txt = cap["text"]
        d.text((cx + 2 * SCALE, cy + 2 * SCALE), txt, font=f_cap, fill=(0, 0, 0, 215), anchor="mm")
        d.text((cx, cy), txt, font=f_cap, fill=(241, 245, 249, 238), anchor="mm")

    # Whisper-thin progress line
    px0, px1 = int(96 * SCALE), int(W - 140 * SCALE)
    py = int(1418 * SCALE)
    d.line([(px0, py), (px1, py)], fill=(255, 255, 255, 42), width=max(2, int(3 * SCALE)))
    prog = min(1.0, max(0.0, t / DUR))
    d.line([(px0, py), (px0 + int((px1 - px0) * prog), py)], fill=(245, 196, 81, 210), width=max(2, int(3 * SCALE)))

def main():
    f_top = find_font(36 * SCALE, bold=False)
    f_big = find_font(84 * SCALE, bold=True)
    f_cap = find_font(38 * SCALE, bold=True)
    silent_mp4 = SCRIPT_DIR / "_silent.mp4"
    enc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
        str(silent_mp4),
    ], stdin=subprocess.PIPE)

    httpd, port = start_server(SCRIPT_DIR)
    url = f"http://127.0.0.1:{port}/{HTML_NAME}?w={W}&h={H}&capture=1"
    errors = []
    t0 = time.time()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True, args=[
                "--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
                "--disable-web-security", "--use-gl=angle", "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
                "--force-color-profile=srgb", "--enable-webgl",
            ])
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.on("pageerror", lambda e: (errors.append(f"pageerror:{e}"), print(f"[PAGEERROR] {e}", flush=True)))
            pg.on("console", lambda m: (errors.append(f"console:{m.text}"), print(f"[CONSOLE] {m.text}", flush=True)) if m.type == "error" else None)
            pg.goto(url, wait_until="load", timeout=90000)
            pg.wait_for_function("() => window.__READY__ === true", timeout=90000)
            for i in range(NUM_FRAMES):
                t = i / FPS
                du = pg.evaluate("(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/jpeg', 0.94); }", t)
                im = Image.open(io.BytesIO(base64.b64decode(du.split(",", 1)[1]))).convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.LANCZOS)
                draw_hud(im, t, f_top, f_big, f_cap)
                if i == 90:
                    im.save(COVER_PNG)
                for pt, pid in PREV_TIMES.items():
                    if abs(i - int(round(pt * FPS))) == 0:
                        im.resize((360, 640), Image.LANCZOS).save(PREV_DIR / f"{pid}.jpg", quality=90)
                enc.stdin.write(im.tobytes())
                if i % 120 == 0 or i == NUM_FRAMES - 1:
                    print(f"[FRAME] {i+1}/{NUM_FRAMES} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
            b.close()
    finally:
        httpd.shutdown(); enc.stdin.close(); enc.wait()

    if errors:
        raise RuntimeError(f"Browser errors: {errors[:5]}")
    if enc.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed rc={enc.returncode}")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(silent_mp4), "-i", str(AUDIO_PATH),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)
    print(f"[DONE] {OUT_MP4} ({OUT_MP4.stat().st_size/(1024*1024):.2f} MB) in {time.time()-t0:.1f}s", flush=True)

if __name__ == "__main__":
    main()
