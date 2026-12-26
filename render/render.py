# run 2026-12-26T08:37:17.715Z
# 720p Horror Short #1 — Don't Blink in the Mirror at 3 AM (Three.js + Jumpscare SFX)
import base64, functools, http.server, io, os, socketserver, subprocess, sys, threading, wave
from pathlib import Path

def ensure_deps():
    missing = [p for m, p in (("numpy", "numpy"), ("PIL", "pillow"), ("playwright", "playwright")) if not __import__("importlib").util.find_spec(m)]
    if missing: subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *missing], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)

ensure_deps()
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

W, H, FPS, DUR = 720, 1280, 24, 10.0
N = int(FPS * DUR)
SCARE_T = 7.2
SCRIPT_DIR = Path(__file__).resolve().parent
HTML_NAME = "horror_mirror_blink.html"
OUT_MP4 = Path(os.environ.get("OUTPUT_VIDEO", "video.mp4")).resolve()

CAPS = [
    (0.0, 3.6, "3:12 AM // MIRROR", "DON'T BLINK", (245, 158, 11)),
    (3.6, 7.2, "WAIT...", "IT'S STILL SMILING", (255, 59, 79)),
    (7.2, 10.0, "⚠️ RUN", "IT SAW YOU", (255, 30, 45)),
]

def font(s):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()

def serve(d):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d))
    class S(socketserver.TCPServer): allow_reuse_address = True
    httpd = S(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

def synth_horror_sfx(path):
    sr = 48000
    t = np.linspace(0, DUR, int(sr * DUR), endpoint=False)
    rng = np.random.default_rng(13)
    # Deep sub drone + heartbeat
    drone = (np.sin(2*np.pi*42*t)*0.22 + np.sin(2*np.pi*63*t)*0.12) * (0.65 + 0.35*np.sin(2*np.pi*0.4*t))
    hb = np.exp(-((t * 1.4) % 1.0) * 18.0) * np.sin(2*np.pi*52*t) * 0.25 * (t < SCARE_T)
    # Sudden terrifying discordant shriek + sub-bass slam at SCARE_T!
    m = (t >= SCARE_T)
    dt = np.maximum(0.0, t - SCARE_T)
    shriek = (
        np.sin(2*np.pi*440*dt) * 0.35 +
        np.sin(2*np.pi*466*dt) * 0.35 +
        np.sin(2*np.pi*830*dt) * 0.28 +
        np.sin(2*np.pi*1244*dt) * 0.22 +
        rng.standard_normal(len(t)) * 0.28
    ) * np.exp(-dt * 1.35) * m
    sub_hit = np.sin(2*np.pi*(90 * np.exp(-dt * 6) + 32) * dt) * np.exp(-dt * 2.2) * 0.65 * m
    sig = np.clip(drone + hb + shriek + sub_hit, -0.98, 0.98)
    pcm = (np.stack([sig, sig], axis=1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm.tobytes())

def main():
    fb, ft = font(24), font(44)
    ap, smp4 = SCRIPT_DIR / "audio.wav", SCRIPT_DIR / "silent.mp4"
    synth_horror_sfx(ap)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(smp4)], stdin=subprocess.PIPE)
    httpd, port = serve(SCRIPT_DIR)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, args=["--no-sandbox","--disable-dev-shm-usage","--disable-web-security","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--enable-webgl"])
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.goto(f"http://127.0.0.1:{port}/{HTML_NAME}", wait_until="load", timeout=60000)
            pg.wait_for_function("() => window.__READY__ === true", timeout=60000)
            for i in range(N):
                t = i / FPS
                du = pg.evaluate("(t) => { window.renderAt(t); return document.querySelector('canvas').toDataURL('image/jpeg', 0.92); }", t)
                im = Image.open(io.BytesIO(base64.b64decode(du.split(",", 1)[1]))).convert("RGB")
                if abs(t - SCARE_T) < 0.16:
                    im = Image.blend(im, Image.new("RGB", (W, H), (255, 210, 210)), (1 - abs(t - SCARE_T)/0.16) * 0.72)
                d = ImageDraw.Draw(im, "RGBA")
                _, _, badge, title, acc = next(c for c in CAPS if c[0] <= t < c[1])
                d.ellipse([28, 34, 48, 54], fill=(255, 30, 45, 255 if int(t*2)%2==0 else 90))
                d.text((62, 44), f"REC  03:12:0{min(9,int(t))}", font=fb, fill=(240, 244, 250, 220), anchor="lm")
                bw = d.textlength(badge, font=fb)
                d.rounded_rectangle([(W-bw-36)/2, int(H*0.72)-24, (W+bw+36)/2, int(H*0.72)+22], radius=10, fill=(*acc, 235))
                d.text((W/2, int(H*0.72)), badge, font=fb, fill=(10, 12, 16, 255), anchor="mm")
                d.text((W/2, int(H*0.78)), title, font=ft, fill=(255, 255, 255, 255), anchor="mm")
                enc.stdin.write(im.tobytes())
            b.close()
    finally:
        httpd.shutdown(); enc.stdin.close(); enc.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(smp4), "-i", str(ap), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(OUT_MP4)], check=True)

if __name__ == "__main__": main()
