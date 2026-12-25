# run 2026-12-25T08:26:37.740Z
# Roblox RIVALS All Live Events (Dec 25, 2026) - 9:16 YouTube Short
import math
import random
import struct
import subprocess
import wave
from PIL import Image, ImageDraw, ImageFont

random.seed(2026)
W, H, FPS, DUR = 720, 1280, 24, 24
TOTAL_FRAMES = FPS * DUR

# 1. Synthesize clean upbeat gaming-festive chiptune/synth beat (stdlib only)
SR = 44100
wav_path = "audio.wav"
notes = [261.63, 329.63, 392.00, 523.25, 392.00, 329.63, 440.00, 392.00]
scene_cuts = [0.0, 3.5, 9.0, 14.5, 19.0]

with wave.open(wav_path, "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    buf = bytearray()
    for i in range(SR * DUR):
        t = i / SR
        beat_idx = int(t * 4.0)
        beat_pos = (t * 4.0) % 1.0
        # Kick drum on every 2nd beat
        kick = 0.0
        if beat_idx % 2 == 0 and beat_pos < 0.25:
            kf = 120.0 * math.exp(-beat_pos * 18.0) + 42.0
            kick = 0.35 * math.exp(-beat_pos * 14.0) * math.sin(2.0 * math.pi * kf * beat_pos)
        # Arpeggio synth melody
        nf = notes[beat_idx % len(notes)]
        if t >= 9.0 and t < 14.5:
            nf *= 1.122  # Shift up slightly for ENC27 hype
        arp_env = math.exp(-beat_pos * 5.5)
        arp = 0.16 * arp_env * (math.sin(2.0 * math.pi * nf * t) + 0.35 * math.sin(4.0 * math.pi * nf * t))
        # Warm sub bass
        bass_f = 65.41 if (beat_idx // 4) % 2 == 0 else 73.42
        bass = 0.16 * math.sin(2.0 * math.pi * bass_f * t)
        # Transition whoosh/chime on scene cuts
        chime = 0.0
        for sc in scene_cuts:
            dt = t - sc
            if 0.0 <= dt < 0.35:
                chime += 0.28 * math.exp(-dt * 9.0) * math.sin(2.0 * math.pi * (880.0 + dt * 400.0) * dt)
        # Fade in / fade out
        fade = min(1.0, t / 0.4) * min(1.0, (DUR - t) / 0.8)
        sample = max(-0.95, min(0.95, (kick + arp + bass + chime) * fade))
        s_int = int(sample * 32767)
        buf += struct.pack("<hh", s_int, s_int)
    wf.writeframes(bytes(buf))

# 2. Fonts (Pillow built-in scalable default font)
f_huge = ImageFont.load_default(size=66)
f_title = ImageFont.load_default(size=52)
f_sub = ImageFont.load_default(size=36)
f_body = ImageFont.load_default(size=32)
f_small = ImageFont.load_default(size=26)

# Particles (snowflakes + glowing sparks)
particles = [
    (random.uniform(0, W), random.uniform(0, H), random.uniform(2, 6), random.uniform(45, 130), random.uniform(0, 6.28))
    for _ in range(90)
]

SECTIONS = [
    {
        "start": 0.0, "end": 3.5,
        "bg1": (12, 16, 42), "bg2": (36, 12, 58), "accent": (0, 235, 255),
        "tag": "ROBLOX RIVALS • DEC 25, 2026",
        "headline": ["EVERY EVENT", "LIVE RIGHT NOW!"],
        "cards": [
            ("EVENT 1", "RIVALSMAS 2026 (Update 26)"),
            ("EVENT 2", "ENC27 Esports ($250K Prize!)"),
            ("EVENT 3", "Roblox Giftsplosion 2026"),
        ],
    },
    {
        "start": 3.5, "end": 9.0,
        "bg1": (10, 32, 48), "bg2": (54, 14, 24), "accent": (255, 72, 92),
        "tag": "EVENT 1 OF 3 • ENDS JAN 9, 2027",
        "headline": ["RIVALSMAS 2026", "FESTIVE UPDATE"],
        "cards": [
            ("ADVENT CALENDAR", "Win 1 duel/day = 1 Advent Key\nOpen doors for free skins!"),
            ("FESTIVE WHEEL", "Win 5 & 20 duels = 2 FREE spins\n1% Legendary Snowman Scythe"),
            ("5X CRYSTAL RUSH", "First 200 Crystals/day = 5x boost\nFree Code: COMMUNITY29"),
        ],
    },
    {
        "start": 9.0, "end": 14.5,
        "bg1": (26, 18, 6), "bg2": (48, 28, 8), "accent": (255, 204, 0),
        "tag": "EVENT 2 OF 3 • ENDS JAN 22, 2027",
        "headline": ["RIVALS JOINS", "ENC27 ESPORTS!"],
        "cards": [
            ("$250,000 PRIZE", "32 players battle in 1v1 duels\nat Riyadh LAN Finals (Nov 2027)"),
            ("9 LEADERBOARDS", "Live NOW! Top 16 get direct invites\nNext 64/region -> Feb Qualifiers"),
            ("FREE TO ENTER", "Age 13+ • PC, Mobile & Console\nJoin in the lobby ENC corner"),
        ],
    },
    {
        "start": 14.5, "end": 19.0,
        "bg1": (22, 10, 44), "bg2": (10, 42, 54), "accent": (72, 255, 168),
        "tag": "EVENT 3 OF 3 • ENDS DEC 31, 2026",
        "headline": ["GIFTSPLOSION", "2026 + SEASON 4"],
        "cards": [
            ("RIVALS BADGE", "841K+ players won it yesterday!\nEarn bonus free avatar items"),
            ("UNWRAPPING DAYS", "Open your wrapped gifts on:\nDEC 26 (Tomorrow) & DEC 31"),
            ("SEASON 4 RANKED", "Still LIVE alongside RIVALSMAS\nGlory progress keeps counting"),
        ],
    },
    {
        "start": 19.0, "end": 24.0,
        "bg1": (14, 18, 36), "bg2": (44, 10, 42), "accent": (0, 235, 255),
        "tag": "DAILY GRIND CHECKLIST",
        "headline": ["DO THIS TODAY", "DON'T MISS OUT!"],
        "cards": [
            ("STEP 1", "Redeem code: COMMUNITY29\n(Free Community Wrap)"),
            ("STEP 2", "Win 1 duel -> Open Advent Door\nWin 5 -> Free Prize Wheel Spin"),
            ("STEP 3", "Pick your nation in ENC corner\nLIKE & SUBSCRIBE FOR MORE!"),
        ],
    },
]

def lerp(a, b, t):
    return int(a + (b - a) * t)

def make_bg(c1, c2):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        r = y / H
        d.line([(0, y), (W, y)], fill=(lerp(c1[0], c2[0], r), lerp(c1[1], c2[1], r), lerp(c1[2], c2[2], r)))
    return im

bgs = [make_bg(s["bg1"], s["bg2"]) for s in SECTIONS]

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
    sec_idx = 0
    for idx, s in enumerate(SECTIONS):
        if s["start"] <= t < s["end"]:
            sec_idx = idx
            break
    sec = SECTIONS[sec_idx]
    local_t = t - sec["start"]
    accent = sec["accent"]

    im = bgs[sec_idx].copy()
    d = ImageDraw.Draw(im)

    # Subtle glowing aurora ribbon
    for k in range(3):
        pts = []
        for x in range(0, W + 40, 40):
            y = int(210 + k * 70 + math.sin(x * 0.008 + t * 1.8 + k) * 35)
            pts.append((x, y))
        d.line(pts, fill=(accent[0] // 3, accent[1] // 3, accent[2] // 3), width=8)

    # Animated snow / spark particles
    for px, py, pr, spd, ph in particles:
        yy = (py + t * spd) % H
        xx = (px + math.sin(t * 2.0 + ph) * 18) % W
        d.ellipse([xx - pr, yy - pr, xx + pr, yy + pr], fill=(220, 240, 255))

    # Top progress bar
    d.rectangle([36, 48, W - 36, 60], fill=(35, 40, 58))
    prog_w = int((W - 72) * (t / DUR))
    d.rectangle([36, 48, 36 + prog_w, 60], fill=accent)

    # Top pill tag
    tag_y = 115
    d.rounded_rectangle([60, tag_y - 28, W - 60, tag_y + 28], radius=24, fill=(18, 22, 34), outline=accent, width=3)
    d.text((W // 2, tag_y), sec["tag"], font=f_small, fill=accent, anchor="mm")

    # Animated headline (pop-in bounce)
    slide = max(0.0, 1.0 - min(1.0, local_t / 0.30))
    y_off = int(slide * slide * 45)
    for idx_h, line in enumerate(sec["headline"]):
        hy = 225 + idx_h * 74 + y_off
        d.text((W // 2, hy), line, font=f_huge if sec_idx == 0 else f_title, fill="white", anchor="mm", stroke_width=4, stroke_fill=(8, 10, 18))

    # Accent divider line
    d.rectangle([160, 345, W - 160, 353], fill=accent)

    # Animated feature cards
    card_top = 405
    card_h = 215
    card_gap = 32
    for c_idx, (c_title, c_body) in enumerate(sec["cards"]):
        delay = 0.12 + c_idx * 0.16
        cp = max(0.0, min(1.0, (local_t - delay) / 0.28))
        ease = 1.0 - (1.0 - cp) ** 3
        if cp <= 0.0:
            continue
        x_shift = int((1.0 - ease) * 140)
        y0 = card_top + c_idx * (card_h + card_gap)
        x0 = 48 + x_shift
        x1 = W - 48 + x_shift
        d.rounded_rectangle([x0, y0, x1, y0 + card_h], radius=26, fill=(16, 20, 34), outline=accent, width=4)
        # Badge strip
        d.rounded_rectangle([x0 + 24, y0 + 20, x0 + 340, y0 + 66], radius=14, fill=accent)
        d.text((x0 + 182, y0 + 43), c_title, font=f_small, fill=(10, 12, 20), anchor="mm")
        # Multi-line body text
        lines = c_body.split("\n")
        for li, line in enumerate(lines):
            d.text((x0 + 28, y0 + 96 + li * 48), line, font=f_body, fill=(242, 246, 255), anchor="lm")

    # Bottom footer watermark
    d.text((W // 2, H - 72), "@hackerdon_roblox • CodeWithVikrant", font=f_small, fill=(180, 195, 220), anchor="mm")

    proc.stdin.write(im.tobytes())

proc.stdin.close()
if proc.wait() != 0:
    raise SystemExit("ffmpeg failed")
print("Rendered video.mp4 successfully")
