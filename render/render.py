# run 2026-12-25T08:30:32.285Z
# Roblox RIVALS All Live Events - Fast-Cut Viral Hook + Kinetic Captions Short (22s, 9:16)
import math
import random
import struct
import subprocess
import wave
from PIL import Image, ImageDraw, ImageFont

random.seed(2027)
W, H, FPS, DUR = 720, 1280, 24, 22
TOTAL_FRAMES = FPS * DUR

CUTS = [
    (0.0, 1.8, (48, 8, 18), (16, 6, 26), (255, 56, 78), "WAIT — STOP!", ["STOP SCROLLING!", "3 LIVE EVENTS"], "YOU ARE MISSING FREE RIVALS LOOT!"),
    (1.8, 3.8, (8, 22, 48), (22, 8, 42), (0, 238, 255), "DEC 25, 2026", ["FREE SKINS +", "$250,000?!"], "WAIT FOR THE FREE CODE AT THE END!"),
    (3.8, 5.8, (12, 38, 46), (52, 12, 22), (255, 76, 94), "EVENT #1 • ENDS JAN 9", ["RIVALSMAS", "IS LIVE NOW!"], "WIN 1 DUEL TODAY = FREE ADVENT KEY!"),
    (5.8, 7.8, (18, 28, 54), (48, 12, 34), (255, 210, 48), "FESTIVE PRIZE WHEEL", ["2 FREE SPINS", "EVERY DAY!"], "WIN 5 & 20 DUELS FOR SNOWMAN SCYTHE!"),
    (7.8, 9.8, (8, 34, 52), (16, 14, 46), (64, 245, 255), "5X CRYSTAL RUSH", ["FIRST 200", "CRYSTALS = 5X!"], "GRIND COCOA CAT & SNOWBALL EMOTE!"),
    (9.8, 11.8, (42, 26, 4), (20, 10, 4), (255, 204, 0), "EVENT #2 • ENDS JAN 22", ["RIVALS JOINS", "ENC27 ESPORTS!"], "$250,000 PRIZE POOL AT LAN FINALS!"),
    (11.8, 13.8, (34, 20, 8), (14, 14, 30), (255, 168, 38), "9 REGIONAL LEADERBOARDS", ["FREE ENTRY", "AGE 13+ ALL PLATFORMS"], "JOIN NOW IN THE LOBBY ENC CORNER!"),
    (13.8, 15.8, (28, 10, 52), (10, 42, 48), (68, 255, 164), "EVENT #3 • ENDS DEC 31", ["ROBLOX", "GIFTSPLOSION!"], "841K+ PLAYERS WON THE RIVALS BADGE!"),
    (15.8, 17.8, (16, 36, 48), (40, 14, 46), (110, 255, 190), "UNWRAPPING ALERT", ["OPEN GIFTS ON", "DEC 26 & DEC 31!"], "PLUS SEASON 4 RANKED IS STILL LIVE!"),
    (17.8, 19.8, (44, 10, 34), (16, 12, 46), (255, 224, 56), "FREE CODE PAYOFF", ["CODE:", "COMMUNITY29"], "REDEEM IT NOW FOR A FREE WRAP!"),
    (19.8, 22.0, (12, 18, 42), (46, 10, 46), (0, 238, 255), "COMMENT BELOW!", ["WHICH EVENT", "ARE YOU GRINDING?"], "LIKE & SUBSCRIBE FOR MORE RIVALS!"),
]

# 1. Synthesize high-energy phonk/gaming beat with bass drops & whoosh hits on every cut
SR = 44100
wav_path = "audio.wav"
cut_times = [c[0] for c in CUTS]
melody = [261.63, 311.13, 392.00, 466.16, 392.00, 311.13, 349.23, 311.13]

with wave.open(wav_path, "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    buf = bytearray()
    for i in range(SR * DUR):
        t = i / SR
        beat_idx = int(t * 4.5)
        beat_pos = (t * 4.5) % 1.0
        # Punchy kick
        kick = 0.0
        if beat_idx % 2 == 0 and beat_pos < 0.22:
            kf = 145.0 * math.exp(-beat_pos * 22.0) + 44.0
            kick = 0.42 * math.exp(-beat_pos * 15.0) * math.sin(2.0 * math.pi * kf * beat_pos)
        # Snappy synth lead
        nf = melody[beat_idx % len(melody)]
        if 9.8 <= t < 13.8:
            nf *= 1.189  # Hype pitch lift on ENC27
        elif 17.8 <= t < 19.8:
            nf *= 1.335  # Payoff lift on free code
        lead = 0.16 * math.exp(-beat_pos * 6.0) * (
            math.sin(2.0 * math.pi * nf * t) + 0.4 * math.sin(4.0 * math.pi * nf * t)
        )
        # Sub bass
        bf = 55.0 if (beat_idx // 4) % 2 == 0 else 65.41
        bass = 0.18 * math.sin(2.0 * math.pi * bf * t)
        # Sharp transition impact + chime on every cut
        hit = 0.0
        for ct in cut_times:
            dt = t - ct
            if 0.0 <= dt < 0.25:
                hit += 0.36 * math.exp(-dt * 14.0) * (
                    math.sin(2.0 * math.pi * (95.0 * math.exp(-dt * 10.0) + 45.0) * dt)
                    + 0.45 * math.sin(2.0 * math.pi * (920.0 + dt * 500.0) * dt)
                )
        fade = min(1.0, t / 0.15) * min(1.0, (DUR - t) / 0.5)
        val = max(-0.95, min(0.95, (kick + lead + bass + hit) * fade))
        s = int(val * 32767)
        buf += struct.pack("<hh", s, s)
    wf.writeframes(bytes(buf))

# 2. Fonts
f_huge = ImageFont.load_default(size=72)
f_big = ImageFont.load_default(size=58)
f_tag = ImageFont.load_default(size=30)
f_cap = ImageFont.load_default(size=40)
f_small = ImageFont.load_default(size=24)

particles = [
    (random.uniform(0, W), random.uniform(0, H), random.uniform(2, 6), random.uniform(90, 220), random.uniform(0, 6.28))
    for _ in range(85)
]

def lerp(a, b, r):
    return int(a + (b - a) * r)

def make_grad(c1, c2):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        r = y / H
        d.line([(0, y), (W, y)], fill=(lerp(c1[0], c2[0], r), lerp(c1[1], c2[1], r), lerp(c1[2], c2[2], r)))
    return im

def wrap_text(text, max_chars=24):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= max_chars:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

bgs = [make_grad(c[2], c[3]) for c in CUTS]

cmd = [
    "ffmpeg", "-y", "-loglevel", "error",
    "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
    "-i", wav_path,
    "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
    "video.mp4",
]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

for frame in range(TOTAL_FRAMES):
    t = frame / FPS
    ci = len(CUTS) - 1
    for idx, c in enumerate(CUTS):
        if c[0] <= t < c[1]:
            ci = idx
            break
    c_start, c_end, _, _, accent, tag, headlines, caption = CUTS[ci]
    lt = t - c_start
    cdur = c_end - c_start

    im = bgs[ci].copy()
    d = ImageDraw.Draw(im)

    # Dynamic speed lines / neon diagonals
    for k in range(-2, 7):
        y_base = int(((k * 220) + t * 240) % (H + 260)) - 130
        d.line([(0, y_base), (W, y_base - 140)], fill=(accent[0] // 4, accent[1] // 4, accent[2] // 4), width=5)

    # Fast snow/spark streaks
    for px, py, pr, spd, ph in particles:
        yy = (py + t * spd) % H
        xx = (px + math.sin(t * 3.0 + ph) * 20) % W
        d.ellipse([xx - pr, yy - pr, xx + pr, yy + pr], fill=(235, 245, 255))

    # Impact camera shake on first 0.22s of each cut
    shake_mag = max(0.0, 1.0 - lt / 0.22) * 14.0
    sx = int(math.sin(t * 95.0) * shake_mag)
    sy = int(math.cos(t * 87.0) * shake_mag)

    # Top progress bar
    d.rectangle([36, 46, W - 36, 58], fill=(32, 36, 52))
    d.rectangle([36, 46, 36 + int((W - 72) * (t / DUR)), 58], fill=accent)

    # Cut counter pill
    d.rounded_rectangle([64 + sx, 98 + sy, W - 64 + sx, 156 + sy], radius=26, fill=(14, 16, 28), outline=accent, width=4)
    d.text((W // 2 + sx, 127 + sy), tag, font=f_tag, fill=accent, anchor="mm")

    # Center dramatic card with pop-in bounce
    pop = min(1.0, lt / 0.18)
    ease = 1.0 - (1.0 - pop) ** 3
    box_pad = int((1.0 - ease) * 65)
    bx0, by0, bx1, by1 = 44 + box_pad + sx, 250 + sy, W - 44 - box_pad + sx, 680 + sy
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=34, fill=(14, 18, 30), outline=accent, width=6)

    # Glowing top bar inside hero card
    d.rounded_rectangle([bx0 + 28, by0 + 22, bx1 - 28, by0 + 34], radius=6, fill=accent)

    # Hero headlines
    for hi, hline in enumerate(headlines):
        hy = 415 + hi * 96 + sy
        hfont = f_huge if len(hline) <= 13 else f_big
        hcol = accent if (hi == 1 and ci in (1, 5, 9)) else (255, 255, 255)
        d.text((W // 2 + sx, hy), hline, font=hfont, fill=hcol, anchor="mm", stroke_width=5, stroke_fill=(6, 8, 14))

    # Kinetic burned-in Shorts captions (word-by-word highlight reveal!)
    cap_lines = wrap_text(caption, 22)
    cap_words = caption.split()
    words_shown = max(1, min(len(cap_words), int((lt / max(0.35, cdur * 0.72)) * len(cap_words)) + 1))
    active_word = cap_words[words_shown - 1]

    cap_box_y0 = 780 + sy
    cap_box_h = 56 + len(cap_lines) * 62
    d.rounded_rectangle([40 + sx, cap_box_y0, W - 40 + sx, cap_box_y0 + cap_box_h], radius=26, fill=(10, 12, 20), outline=(255, 255, 255), width=3)

    # Draw progressive revealed caption lines
    revealed_text = " ".join(cap_words[:words_shown])
    r_lines = wrap_text(revealed_text, 22)
    for li, rline in enumerate(r_lines):
        cy = cap_box_y0 + 52 + li * 60
        fill_col = (255, 232, 64) if li == len(r_lines) - 1 else (255, 255, 255)
        d.text((W // 2 + sx, cy), rline, font=f_cap, fill=fill_col, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))

    # Watermark
    d.text((W // 2, H - 68), "@hackerdon_roblox • CodeWithVikrant", font=f_small, fill=(195, 210, 232), anchor="mm")

    # Crisp 2-frame flash on cut boundaries
    if lt < 0.085 and ci > 0:
        flash_alpha = int((1.0 - lt / 0.085) * 140)
        overlay = Image.new("RGB", (W, H), (255, 255, 255))
        im = Image.blend(im, overlay, flash_alpha / 255.0)

    proc.stdin.write(im.tobytes())

proc.stdin.close()
if proc.wait() != 0:
    raise SystemExit("ffmpeg failed")
print("Rendered upgraded fast-cut video.mp4 successfully")
