#!/usr/bin/env python3
"""Claude Code vs Antigravity — high-energy beat-synced VS edit & SFX mix."""

import json
import math
import os
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC = "render/source.mp4"
OUT = "video.mp4"
SR = 44100

BEATS = [
    0.10, 0.80, 1.50, 2.10, 2.90, 3.40, 3.90, 4.60, 5.20, 6.20, 6.80, 7.30,
    7.80, 9.10, 9.60, 10.20, 11.20, 11.70, 12.20, 13.20, 14.30, 15.30, 15.80,
    16.40, 17.00, 17.60, 18.20, 19.10, 19.80, 20.50, 21.80, 22.30, 23.40,
    23.90, 24.40, 25.30, 25.90, 26.50,
]
DROPS = [0.10, 3.40, 5.20, 7.30, 9.60, 11.70, 14.30, 16.40, 19.10, 21.80, 23.40]
INVERT_TIMES = [21.80, 23.40]

ORANGE = (255, 122, 56)
CYAN = (0, 229, 255)
WHITE = (255, 255, 255)
GOLD = (255, 210, 63)

# Timeline segments: (start, end, mode, top_tag, main_title, sub_title, score, accent)
SEGMENTS = [
    (0.00, 3.40, "vs", "AI CODING SHOWDOWN", "CLAUDE CODE  VS  ANTIGRAVITY", "WHO RULES THE TERMINAL & IDE?", "0  -  0", CYAN),
    (3.40, 5.20, "claude", "ROUND 1 // AUTONOMY", "CLAUDE CODE", "TERMINAL-FIRST • STEP-BY-STEP", "0  -  0", ORANGE),
    (5.20, 7.30, "agy", "ROUND 1 // AUTONOMY", "ANTIGRAVITY", "FULL IDE + BROWSER + SUBAGENTS", "0  -  1", CYAN),
    (7.30, 9.60, "claude", "ROUND 2 // TOOLS & MCP", "CLAUDE CODE", "CLI + BASH + MCP SERVERS", "1  -  1", ORANGE),
    (9.60, 11.70, "agy", "ROUND 2 // TOOLS & MCP", "ANTIGRAVITY", "NATIVE BROWSER • ARTIFACTS • MCP", "1  -  2", CYAN),
    (11.70, 14.30, "claude", "ROUND 3 // MULTI-AGENT", "CLAUDE CODE", "PARALLEL SUBAGENT TASKS", "1  -  2", ORANGE),
    (14.30, 16.40, "agy", "ROUND 3 // MULTI-AGENT", "ANTIGRAVITY", "SWARM + PYTHON WORKFLOWS", "1  -  3", CYAN),
    (16.40, 19.10, "claude", "ROUND 4 // LIVE PREVIEW", "CLAUDE CODE", "FAST TEXT & CODE DIFFS", "1  -  3", ORANGE),
    (19.10, 21.80, "agy", "ROUND 4 // LIVE PREVIEW", "ANTIGRAVITY", "BUILT-IN CHROME + LIVE SCREEN", "1  -  4", CYAN),
    (21.80, 23.40, "vs", "FINAL SCORE", "CLAUDE CODE  1  :  4  ANTIGRAVITY", "CALCULATING WINNER...", "1  -  4", GOLD),
    (23.40, 28.35, "winner", "SHOWDOWN WINNER", "ANTIGRAVITY", "FULL-STACK AGENTIC DOMINATION", "1  -  4", CYAN),
]


def load_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def probe_video(path):
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", path,
    ]
    info = json.loads(subprocess.check_output(cmd).decode())
    vstream = next(s for s in info["streams"] if s["codec_type"] == "video")
    w, h = int(vstream["width"]), int(vstream["height"])
    num, den = map(float, vstream["r_frame_rate"].split("/"))
    fps = num / den
    dur = float(info["format"]["duration"])
    return w, h, fps, dur


def write_wav_stereo(path, left, right):
    audio = np.stack([left, right], axis=1)
    audio = np.clip(audio, -0.99, 0.99)
    pcm = (audio * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def add_mono(buf_l, buf_r, start_t, sig, gain_l=1.0, gain_r=1.0):
    i0 = int(start_t * SR)
    if i0 >= len(buf_l):
        return
    i1 = min(len(buf_l), i0 + len(sig))
    seg = sig[: i1 - i0]
    buf_l[i0:i1] += seg * gain_l
    buf_r[i0:i1] += seg * gain_r


def synth_sfx(duration, out_wav):
    n = int(duration * SR)
    buf_l = np.zeros(n, dtype=np.float64)
    buf_r = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(99)

    # 808 sub drops + impact slams on every round/drop
    for t_drop in DROPS:
        d = 0.65
        t = np.linspace(0, d, int(d * SR), endpoint=False)
        freq = 45.0 + 95.0 * np.exp(-t * 22.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.exp(-t * 4.8) * np.minimum(1.0, t / 0.005)
        sub = np.tanh(1.9 * np.sin(phase)) * env * 0.52
        add_mono(buf_l, buf_r, t_drop, sub, 1.0, 1.0)

        # Crisp whoosh right into the drop
        if t_drop > 0.25:
            wd = 0.30
            tw = np.linspace(0, wd, int(wd * SR), endpoint=False)
            whoosh = rng.normal(0, 1, len(tw)) * (np.sin(np.pi * tw / wd) ** 1.6) * 0.24
            add_mono(buf_l, buf_r, t_drop - 0.20, whoosh, 0.85, 1.15)

    # Tension risers before 21.8s (final score) and 23.4s (winner)
    for target, rd in [(21.80, 1.8), (23.40, 1.3)]:
        start = max(0.0, target - rd - 0.05)
        tr = np.linspace(0, rd, int(rd * SR), endpoint=False)
        rf = np.linspace(200.0, 1800.0, len(tr))
        rph = 2.0 * np.pi * np.cumsum(rf) / SR
        riser = (np.sin(rph) * 0.38 + rng.normal(0, 0.22, len(tr))) * ((tr / rd) ** 2.3) * 0.30
        add_mono(buf_l, buf_r, start, riser, 1.0, 1.0)

    write_wav_stereo(out_wav, buf_l, buf_r)


def mix_audio(orig_wav, sfx_wav, mixed_wav):
    cmd = [
        "ffmpeg", "-y",
        "-i", orig_wav,
        "-i", sfx_wav,
        "-filter_complex",
        "[0:a]aresample=44100,volume=0.95[v];"
        "[1:a]aresample=44100,volume=0.82[s];"
        "[v][s]amix=inputs=2:duration=first:normalize=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=7[out]",
        "-map", "[out]",
        "-c:a", "pcm_s16le",
        mixed_wav,
    ]
    subprocess.check_call(cmd)


def env_from_times(t, times, decay):
    val = 0.0
    for ts in times:
        dt = t - ts
        if 0.0 <= dt < 1.0:
            e = math.exp(-dt * decay)
            if e > val:
                val = e
    return val


def is_near(t, times, window=0.022):
    return any(abs(t - ts) <= window for ts in times)


def get_segment(t):
    for seg in SEGMENTS:
        if seg[0] <= t < seg[1]:
            return seg
    return SEGMENTS[-1]


def draw_centered_pill(draw, cx, cy, text, font, text_col, bg_col, border_col, pad_x=28, pad_y=14, radius=18):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x0 = cx - tw // 2 - pad_x
    y0 = cy - th // 2 - pad_y
    x1 = cx + tw // 2 + pad_x
    y1 = cy + th // 2 + pad_y
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=bg_col, outline=border_col, width=3)
    draw.text((cx - tw // 2, cy - th // 2 - bbox[1] // 2), text, font=font, fill=text_col, stroke_width=2, stroke_fill=(0, 0, 0))


def process_video(w, h, fps, mixed_wav):
    frame_bytes = w * h * 3
    rng = np.random.default_rng(2026)

    f_tag = load_font(30)
    f_title = load_font(54)
    f_vs = load_font(44)
    f_sub = load_font(30)
    f_score = load_font(40)
    f_win = load_font(74)

    # Precompute vignette + edge glow mask
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = xx * xx + yy * yy
    vig = np.clip(1.0 - 0.30 * (r2 ** 1.15), 0.38, 1.0)[:, :, None]
    edge_mask = np.clip((r2 - 0.55) / 0.85, 0.0, 1.0)[:, :, None]

    # Particles
    num_p = 40
    px = rng.uniform(0, w, num_p)
    py = rng.uniform(0, h, num_p)
    pvy = rng.uniform(-6.0, -2.0, num_p)
    prad = rng.integers(2, 5, num_p)

    dec_cmd = ["ffmpeg", "-i", SRC, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    enc_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}", "-r", f"{fps:.6f}", "-i", "-",
        "-i", mixed_wav,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest", OUT,
    ]

    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)

    idx = 0
    while True:
        raw = dec.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        t = idx / fps
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3)).astype(np.float32)

        beat_e = env_from_times(t, BEATS, 9.0)
        drop_e = env_from_times(t, DROPS, 5.5)

        seg_start, seg_end, mode, top_tag, main_title, sub_title, score, accent = get_segment(t)
        slam_e = math.exp(-(t - seg_start) * 9.0) if (t - seg_start) < 0.8 else 0.0

        # Beat zoom + camera shake
        zoom = 1.0 + 0.11 * drop_e + 0.04 * beat_e
        if zoom > 1.005:
            cw, ch = int(w / zoom), int(h / zoom)
            amp = 14.0 * drop_e
            sx = max(0, min(w - cw, int((w - cw) / 2 + math.sin(idx * 7.3) * amp)))
            sy = max(0, min(h - ch, int((h - ch) / 2 + math.cos(idx * 11.1) * amp)))
            cropped = Image.fromarray(arr[sy : sy + ch, sx : sx + cw].astype(np.uint8))
            arr = np.asarray(cropped.resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)

        # RGB chromatic split on drops
        shift = int(2 + 22 * drop_e)
        if shift > 0:
            arr[:, :, 0] = np.roll(arr[:, :, 0], shift, axis=1)
            arr[:, :, 2] = np.roll(arr[:, :, 2], -shift, axis=1)

        # Accent edge glow (Orange for Claude Code, Cyan for Antigravity)
        glow_str = 0.28 + 0.35 * drop_e
        arr[:, :, 0] += edge_mask[:, :, 0] * accent[0] * glow_str
        arr[:, :, 1] += edge_mask[:, :, 0] * accent[1] * glow_str
        arr[:, :, 2] += edge_mask[:, :, 0] * accent[2] * glow_str

        # Flash pulse on drops
        flash = 85.0 * drop_e + 25.0 * beat_e
        if flash > 1.0:
            arr += flash

        # 1-frame invert on final score & winner reveal
        if is_near(t, INVERT_TIMES):
            arr = 255.0 - arr

        arr *= vig

        frame_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Sparks
        sp_mult = 1.0 + 2.8 * drop_e
        for p in range(num_p):
            py[p] = (py[p] + pvy[p] * sp_mult) % h
            r = int(prad[p])
            draw.ellipse([px[p] - r, py[p] - r, px[p] + r, py[p] + r], fill=(*accent, 190))

        # Top HUD tag (safe zone y=270)
        draw_centered_pill(draw, w // 2, 270, top_tag, f_tag, WHITE, (12, 16, 24, 210), (*accent, 235), pad_x=26, pad_y=12)

        # Main VS / Round card (safe zone y=430..560)
        slam_offset = int(-35 * slam_e)
        if mode == "vs":
            draw_centered_pill(draw, w // 2, 430 + slam_offset, main_title, f_vs, WHITE, (10, 12, 18, 225), (*accent, 245), pad_x=30, pad_y=18)
            draw_centered_pill(draw, w // 2, 535 + slam_offset, sub_title, f_sub, accent, (10, 12, 18, 210), (255, 255, 255, 160), pad_x=24, pad_y=11)
        elif mode == "winner":
            draw_centered_pill(draw, w // 2, 440 + slam_offset, main_title, f_win, CYAN, (8, 16, 28, 235), (0, 229, 255, 255), pad_x=40, pad_y=22)
            draw_centered_pill(draw, w // 2, 560 + slam_offset, sub_title, f_sub, WHITE, (8, 16, 28, 215), (255, 210, 63, 230), pad_x=26, pad_y=12)
        else:
            draw_centered_pill(draw, w // 2, 435 + slam_offset, main_title, f_title, accent, (10, 14, 20, 230), (*accent, 250), pad_x=36, pad_y=18)
            draw_centered_pill(draw, w // 2, 540 + slam_offset, sub_title, f_sub, WHITE, (10, 14, 20, 210), (*accent, 180), pad_x=24, pad_y=11)

        # Bottom Scoreboard (safe zone y=1520)
        score_text = f"CLAUDE CODE   {score}   ANTIGRAVITY"
        draw_centered_pill(draw, w // 2, 1520, score_text, f_score, WHITE, (10, 12, 18, 220), (*accent, 235), pad_x=30, pad_y=14)

        out_img = Image.alpha_composite(frame_img, overlay).convert("RGB")
        enc.stdin.write(out_img.tobytes())
        idx += 1
        if idx % 150 == 0:
            print(f"Processed {idx} frames ({t:.1f}s)...", flush=True)

    dec.wait()
    enc.stdin.close()
    enc.wait()
    if dec.returncode != 0 or enc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: dec={dec.returncode}, enc={enc.returncode}")
    print(f"Finished rendering {idx} frames to {OUT}", flush=True)


def main():
    w, h, fps, dur = probe_video(SRC)
    print(f"Source: {w}x{h} @ {fps:.2f}fps, {dur:.2f}s", flush=True)

    orig_wav = "orig_audio.wav"
    sfx_wav = "sfx.wav"
    mixed_wav = "mixed_audio.wav"

    subprocess.check_call([
        "ffmpeg", "-y", "-i", SRC, "-vn",
        "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", orig_wav,
    ])
    synth_sfx(dur, sfx_wav)
    mix_audio(orig_wav, sfx_wav, mixed_wav)
    process_video(w, h, fps, mixed_wav)

    for tmp in (orig_wav, sfx_wav, mixed_wav):
        if os.path.exists(tmp):
            os.remove(tmp)


if __name__ == "__main__":
    main()
