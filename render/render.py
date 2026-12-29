#!/usr/bin/env python3
"""High-energy beat-synced video FX & audio mix renderer for render/source.mp4."""

import json
import math
import os
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC = "render/source.mp4"
OUT = "video.mp4"
SR = 44100

# Detected beat/onset and scene-cut timestamps (seconds)
BEATS = [
    0.40, 1.00, 1.60, 8.00, 8.50, 9.10, 10.70, 11.50, 13.10,
    15.50, 16.90, 17.60, 18.70, 19.30, 20.80, 21.80, 26.60,
    27.50, 28.20, 28.70, 29.90, 30.90, 31.40, 32.30, 33.80, 34.50,
]
DROPS = [1.00, 15.50, 18.70, 21.80, 26.60, 29.90, 32.30]
CUTS = [0.40, 1.93, 6.27, 10.23, 12.07, 18.93, 19.17, 19.33, 19.47, 21.03, 26.00, 28.00, 30.00, 32.00]
INVERT_TIMES = [15.50, 18.70, 26.60]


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


def synth_fx_and_music(duration, out_wav):
    n = int(duration * SR)
    buf_l = np.zeros(n, dtype=np.float64)
    buf_r = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(42)

    # 1. Sub-bass 808 drops on DROPS and strong BEATS
    for t_drop in DROPS:
        d = 0.75
        t = np.linspace(0, d, int(d * SR), endpoint=False)
        freq = 44.0 + 75.0 * np.exp(-t * 18.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.exp(-t * 4.2) * np.minimum(1.0, t / 0.006)
        sub = np.tanh(1.8 * np.sin(phase)) * env * 0.58
        add_mono(buf_l, buf_r, t_drop, sub, 1.0, 1.0)

    # 2. Driving phonk/trap beat + metallic cowbell melody from 15.5s to 34.5s
    bpm = 130.0
    step = 60.0 / bpm / 2.0  # 8th note (~0.2307s)
    notes_hz = [293.66, 349.23, 392.00, 440.00, 392.00, 349.23, 329.63, 293.66]  # D minor vibe
    t_cur = 15.50
    idx = 0
    while t_cur < min(duration - 0.5, 34.5):
        # Kick on even 8th notes
        if idx % 2 == 0:
            kd = 0.22
            tk = np.linspace(0, kd, int(kd * SR), endpoint=False)
            kf = 48.0 + 110.0 * np.exp(-tk * 35.0)
            kph = 2.0 * np.pi * np.cumsum(kf) / SR
            kick = np.tanh(2.0 * np.sin(kph)) * np.exp(-tk * 12.0) * 0.42
            add_mono(buf_l, buf_r, t_cur, kick, 1.0, 1.0)

        # Clap/snare on beat 2 & 4 (idx % 4 == 2)
        if idx % 4 == 2:
            sd = 0.16
            ts = np.linspace(0, sd, int(sd * SR), endpoint=False)
            noise = rng.normal(0, 1, len(ts))
            body = np.sin(2.0 * np.pi * 185.0 * ts) * np.exp(-ts * 22.0)
            snare = (noise * np.exp(-ts * 18.0) * 0.65 + body * 0.5) * 0.30
            add_mono(buf_l, buf_r, t_cur, snare, 0.95, 1.05)

        # Crisp hi-hat on every 8th + occasional 16th roll
        hd = 0.05
        th = np.linspace(0, hd, int(hd * SR), endpoint=False)
        hat = rng.normal(0, 1, len(th)) * np.exp(-th * 80.0) * 0.14
        pan = 0.85 if idx % 2 == 0 else 1.15
        add_mono(buf_l, buf_r, t_cur, hat, pan, 2.0 - pan)

        # Phonk cowbell / FM lead pluck
        f0 = notes_hz[idx % len(notes_hz)]
        cd = 0.18
        tc = np.linspace(0, cd, int(cd * SR), endpoint=False)
        mod = np.sin(2.0 * np.pi * f0 * 1.414 * tc) * 1.5 * np.exp(-tc * 20.0)
        bell = np.sin(2.0 * np.pi * f0 * tc + mod) * np.exp(-tc * 11.0) * 0.16
        add_mono(buf_l, buf_r, t_cur, bell, 1.1 if idx % 2 == 0 else 0.9, 0.9 if idx % 2 == 0 else 1.1)

        t_cur += step
        idx += 1

    # 3. Tension risers before major drops (15.5, 21.8, 26.6)
    for target in [15.50, 21.80, 26.60]:
        rd = 2.2
        start = max(0.0, target - rd - 0.06)
        tr = np.linspace(0, rd, int(rd * SR), endpoint=False)
        rf = np.linspace(180.0, 1600.0, len(tr))
        rph = 2.0 * np.pi * np.cumsum(rf) / SR
        riser = (np.sin(rph) * 0.35 + rng.normal(0, 0.25, len(tr))) * ((tr / rd) ** 2.2) * 0.28
        add_mono(buf_l, buf_r, start, riser, 1.0, 1.0)

    # 4. Whooshes & impact hits on scene cuts
    for c in CUTS:
        wd = 0.35
        tw = np.linspace(0, wd, int(wd * SR), endpoint=False)
        whoosh = rng.normal(0, 1, len(tw)) * np.sin(np.pi * tw / wd) ** 1.5 * 0.22
        add_mono(buf_l, buf_r, max(0.0, c - 0.22), whoosh, 0.85, 1.15)

        hd = 0.25
        th = np.linspace(0, hd, int(hd * SR), endpoint=False)
        hit = np.sin(2.0 * np.pi * 65.0 * th) * np.exp(-th * 14.0) * 0.38
        add_mono(buf_l, buf_r, max(0.0, c - 0.02), hit, 1.0, 1.0)

    write_wav_stereo(out_wav, buf_l, buf_r)


def mix_audio(orig_wav, fx_wav, mixed_wav):
    # Keep original vocals/track strong while blending our 808/phonk/FX bed cleanly, then loudnorm
    cmd = [
        "ffmpeg", "-y",
        "-i", orig_wav,
        "-i", fx_wav,
        "-filter_complex",
        "[0:a]aresample=44100,volume=0.92[v];"
        "[1:a]aresample=44100,volume=0.85[m];"
        "[v][m]amix=inputs=2:duration=first:normalize=0,"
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
        if 0.0 <= dt < 1.2:
            e = math.exp(-dt * decay)
            if e > val:
                val = e
    return val


def is_near(t, times, window=0.045):
    return any(abs(t - ts) <= window for ts in times)


def build_vignette(w, h):
    y = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = x * x + y * y
    vig = np.clip(1.0 - 0.36 * (r2 ** 1.15), 0.32, 1.0)
    return vig[:, :, None]


def process_video(w, h, fps, dur, mixed_wav):
    frame_bytes = w * h * 3
    vig = build_vignette(w, h)
    rng = np.random.default_rng(2026)

    # 50 neon spark particles
    num_p = 50
    px = rng.uniform(0, w, num_p)
    py = rng.uniform(0, h, num_p)
    pvx = rng.uniform(-1.5, 1.5, num_p)
    pvy = rng.uniform(-6.5, -2.0, num_p)
    prad = rng.integers(2, 6, num_p)
    pcol = rng.choice(["#00f0ff", "#ffffff", "#38bdf8", "#fbbf24"], size=num_p)

    # Precompute scanline mask (every 4th row slightly darkened)
    scan_mask = np.ones((h, 1, 1), dtype=np.float32)
    scan_mask[::4, 0, 0] = 0.86

    dec_cmd = [
        "ffmpeg", "-i", SRC,
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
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

    prev_frame = None
    idx = 0
    while True:
        raw = dec.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        t = idx / fps
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3)).astype(np.float32)

        beat_e = env_from_times(t, BEATS, 9.5)
        drop_e = env_from_times(t, DROPS, 5.2)
        cut_e = env_from_times(t, CUTS, 14.0)

        # 1. Ghost trail / motion echo on car section
        if prev_frame is not None and t >= 15.3:
            trail = 0.20 + 0.12 * drop_e
            arr = arr * (1.0 - trail) + prev_frame * trail
        prev_frame = arr.copy()

        # 2. Beat-synced zoom punch + camera shake
        zoom = 1.0 + 0.13 * drop_e + 0.05 * beat_e
        if zoom > 1.005:
            cw = int(w / zoom)
            ch = int(h / zoom)
            shake_amp = 18.0 * drop_e + 7.0 * cut_e
            sx = int((w - cw) / 2 + math.sin(idx * 7.3) * shake_amp)
            sy = int((h - ch) / 2 + math.cos(idx * 11.1) * shake_amp)
            sx = max(0, min(w - cw, sx))
            sy = max(0, min(h - ch, sy))
            cropped = Image.fromarray(arr[sy : sy + ch, sx : sx + cw].astype(np.uint8))
            arr = np.asarray(cropped.resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)

        # 3. RGB Chromatic aberration (glitch split)
        shift = int(3 + 26 * drop_e + 16 * cut_e)
        if shift > 0:
            arr[:, :, 0] = np.roll(arr[:, :, 0], shift, axis=1)
            arr[:, :, 0] = np.roll(arr[:, :, 0], -shift // 3, axis=0)
            arr[:, :, 2] = np.roll(arr[:, :, 2], -shift, axis=1)
            arr[:, :, 2] = np.roll(arr[:, :, 2], shift // 3, axis=0)

        # 4. Horizontal slice glitch on scene cuts
        if cut_e > 0.22:
            bands = 8
            for _ in range(bands):
                y0 = int(rng.integers(0, h - 60))
                bh = int(rng.integers(12, 55))
                dx = int(rng.integers(-55, 56) * cut_e)
                arr[y0 : y0 + bh] = np.roll(arr[y0 : y0 + bh], dx, axis=1)

        # 5. Color grade: punchy contrast + cyan/blue car pop + subtle bloom
        arr = (arr - 128.0) * (1.12 + 0.14 * drop_e) + 128.0
        if t >= 15.3:
            # Boost blue/cyan highlights slightly
            arr[:, :, 2] *= 1.06
            arr[:, :, 1] *= 1.02

        # 6. Strobe & impact flashes (more flash!)
        strobe = 0.0
        if (15.40 <= t <= 15.85) or (18.60 <= t <= 19.50) or (26.50 <= t <= 26.85) or (29.80 <= t <= 30.15):
            if idx % 2 == 0:
                strobe = 95.0
        flash = 135.0 * cut_e + 105.0 * drop_e + 45.0 * beat_e + strobe
        if flash > 1.0:
            # Slightly cool-white flash
            arr[:, :, 0] += flash * 0.90
            arr[:, :, 1] += flash * 0.96
            arr[:, :, 2] += flash * 1.05

        # 7. 1-frame negative / invert flash on hardest drops
        if is_near(t, INVERT_TIMES, window=0.022):
            arr = 255.0 - arr

        # 8. Scanlines + vignette
        arr *= scan_mask
        arr *= vig

        # 9. Diagonal light-sweep flare during car drops
        if drop_e > 0.35 and t >= 15.3:
            sweep_x = int(((t * 1.7) % 1.0) * (w + 400) - 200)
            y_grid = np.arange(h, dtype=np.float32)[:, None]
            x_grid = np.arange(w, dtype=np.float32)[None, :]
            dist = np.abs((x_grid - sweep_x) - 0.35 * (y_grid - h * 0.5))
            flare = np.exp(-(dist ** 2) / (2.0 * 55.0 ** 2)) * (95.0 * drop_e)
            arr[:, :, 0] += flare * 0.6
            arr[:, :, 1] += flare * 0.9
            arr[:, :, 2] += flare * 1.2

        # 10. Draw neon spark particles
        frame_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        draw = ImageDraw.Draw(frame_img)
        speed_mult = 1.0 + 3.2 * drop_e + 1.2 * beat_e
        for p in range(num_p):
            px[p] = (px[p] + pvx[p] * speed_mult) % w
            py[p] = (py[p] + pvy[p] * speed_mult) % h
            r = int(prad[p] * (1.0 + 0.6 * drop_e))
            x0, y0 = int(px[p]), int(py[p])
            draw.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=pcol[p])

        enc.stdin.write(frame_img.tobytes())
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
    fx_wav = "fx_music.wav"
    mixed_wav = "mixed_audio.wav"

    subprocess.check_call([
        "ffmpeg", "-y", "-i", SRC, "-vn",
        "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", orig_wav,
    ])
    synth_fx_and_music(dur, fx_wav)
    mix_audio(orig_wav, fx_wav, mixed_wav)
    process_video(w, h, fps, dur, mixed_wav)

    for tmp in (orig_wav, fx_wav, mixed_wav):
        if os.path.exists(tmp):
            os.remove(tmp)


if __name__ == "__main__":
    main()
