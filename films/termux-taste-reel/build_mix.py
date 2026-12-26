import json
import pathlib
import subprocess
import wave
import numpy as np

PROJ = pathlib.Path(__file__).resolve().parent
AUDIO = PROJ / "audio"
TL = json.loads((PROJ / "timeline.json").read_text(encoding="utf-8"))
SR = 48000
DUR = float(TL["totalDuration"])
N = int(round(SR * DUR))
SEGS = {s["id"]: s for s in TL["segments"]}


def add_stereo(buf, start_sec, mono_sig, gain=1.0, pan=0.5):
    i0 = int(round(start_sec * SR))
    if i0 < 0:
        mono_sig = mono_sig[-i0:]
        i0 = 0
    i1 = min(N, i0 + len(mono_sig))
    if i1 <= i0:
        return
    seg = mono_sig[: i1 - i0] * gain
    buf[i0:i1, 0] += seg * np.cos(pan * np.pi / 2)
    buf[i0:i1, 1] += seg * np.sin(pan * np.pi / 2)


def midi_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def sfx_sub_hit(dur=0.42, f_start=125.0, f_end=42.0):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = f_end + (f_start - f_end) * np.exp(-t * 24.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    click = np.sin(2.0 * np.pi * 240.0 * t) * np.exp(-t * 60.0) * 0.25
    return np.sin(phase) * np.exp(-t * 9.5) * 0.9 + click


def sfx_whoosh(dur=0.34, rng=None):
    rng = rng or np.random.default_rng(1)
    n = int(SR * dur)
    noise = rng.standard_normal(n)
    smooth = np.convolve(noise, np.ones(14) / 14.0, mode="same")
    t = np.linspace(0, 1, n, endpoint=False)
    env = (t ** 1.6) * np.sin(np.pi * t)
    sweep = np.sin(2.0 * np.pi * np.cumsum(160.0 + 780.0 * (t ** 1.4)) / SR) * 0.2
    return (smooth * 2.4 + sweep) * env


def sfx_pop(f0=300.0, f1=980.0, dur=0.08):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = f0 * (f1 / f0) ** (t / dur)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    return np.sin(phase) * np.exp(-t * 36.0)


def sfx_tick(freq=1450.0, dur=0.032):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return (np.sin(2.0 * np.pi * freq * t) + 0.35 * np.sin(2.0 * np.pi * freq * 1.5 * t)) * np.exp(-t * 110.0)


def sfx_chime(freq=880.0, dur=0.45):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return (np.sin(2.0 * np.pi * freq * t) + 0.3 * np.sin(2.0 * np.pi * freq * 2.0 * t)) * np.exp(-t * 7.5) * 0.65


def sfx_riser(dur=1.45, rng=None):
    rng = rng or np.random.default_rng(7)
    n = int(SR * dur)
    t = np.linspace(0, 1, n, endpoint=False)
    noise = np.convolve(rng.standard_normal(n), np.ones(8) / 8.0, mode="same")
    tone = np.sin(2.0 * np.pi * np.cumsum(110.0 + 520.0 * (t ** 2.2)) / SR)
    env = (t ** 2.0) * (1.0 - np.clip((t - 0.96) / 0.04, 0.0, 1.0))
    return (noise * 1.3 + tone * 0.45) * env


def build_music():
    buf = np.zeros((N, 2), dtype=np.float64)
    rng = np.random.default_rng(101)
    # 128 BPM kinetic synthwave (Dm - Bb - C - Am)
    bpm = 128.0
    beat = 60.0 / bpm
    step = beat / 4.0  # 16th note (~0.117s)
    prog = [
        [50, 53, 57, 62],  # Dm
        [46, 50, 53, 58],  # Bb
        [48, 52, 55, 60],  # C
        [45, 48, 52, 57],  # Am
    ]

    t_taste_s = SEGS["s04_taste"]["sceneStart"]
    t_taste_e = SEGS["s04_taste"]["sceneEnd"]
    t_cosmos = SEGS["s05_cosmos"]["sceneStart"]
    t_cloud = SEGS["s10_cloud"]["sceneStart"]

    # Chord pad bed (drops smoothly during pre-drop silence before s10_cloud)
    bar_dur = beat * 4.0
    num_bars = int(np.ceil(DUR / bar_dur))
    for b in range(num_bars):
        st = b * bar_dur
        en = min(DUR, st + bar_dur)
        chord = prog[b % len(prog)]
        i0, i1 = int(st * SR), int(en * SR)
        bt = np.linspace(0, en - st, i1 - i0, endpoint=False)
        env = np.sin(np.pi * np.clip(bt / max(0.01, en - st), 0, 1)) ** 0.45
        sig = np.zeros_like(bt)
        for m in chord:
            f = midi_hz(m)
            sig += np.sin(2.0 * np.pi * f * bt) * 0.14 + np.sin(2.0 * np.pi * (f * 1.003) * bt) * 0.08
        buf[i0:i1, 0] += sig * env * 0.28
        buf[i0:i1, 1] += sig * env * 0.28

    # Kick + bass + arps on 16th grid
    total_steps = int(DUR / step)
    for k in range(total_steps):
        st = k * step
        # Silence gate before s10_cloud drop (0.14s clean drop silence!) and spare Dan Koe contrast section
        if t_cloud - 0.16 <= st < t_cloud:
            continue
        in_taste = t_taste_s <= st < t_taste_e
        bar_idx = int(st / bar_dur) % len(prog)
        chord = prog[bar_idx]
        root_hz = midi_hz(chord[0] - 12)

        if not in_taste:
            # Quarter kick on every beat
            if k % 4 == 0:
                add_stereo(buf, st, sfx_sub_hit(0.18, 120.0, 48.0), gain=0.48, pan=0.5)
            # Crisp off-beat hi-hat on 8ths
            if k % 4 == 2:
                ht = np.linspace(0, 0.045, int(SR * 0.045), endpoint=False)
                hat = rng.standard_normal(len(ht)) * np.exp(-ht * 95.0)
                add_stereo(buf, st, hat, gain=0.09, pan=0.6)
            # Driving 16th octave bassline
            if k % 2 == 0:
                bdur = step * 1.6
                bt = np.linspace(0, bdur, int(SR * bdur), endpoint=False)
                f = root_hz * (2.0 if (k % 4 == 2) else 1.0)
                bass = (np.sin(2.0 * np.pi * f * bt) + 0.35 * np.sin(2.0 * np.pi * f * 2.0 * bt)) * np.exp(-bt * 12.0)
                add_stereo(buf, st, bass, gain=0.22, pan=0.5)
            # Kinetic arpeggio notes (stronger after cloud drop!)
            note_hz = midi_hz(chord[k % len(chord)] + (12 if st >= t_cloud else 0))
            adur = step * 1.4
            at = np.linspace(0, adur, int(SR * adur), endpoint=False)
            arp = (np.sin(2.0 * np.pi * note_hz * at) + 0.25 * (2.0 * ((note_hz * at) % 1.0) - 1.0)) * np.exp(-at * 16.0)
            add_stereo(buf, st, arp, gain=(0.13 if st >= t_cloud else 0.08), pan=0.35 + 0.3 * (k % 2))
        else:
            # Minimal atmospheric ticks during Dan Koe section, breath silence right before "Taste"
            if k % 4 == 0 and st < t_taste_s + 1.1:
                add_stereo(buf, st, sfx_tick(660.0, 0.04), gain=0.14, pan=0.5)

    # Zero exact pre-drop silence window (0.14s before t_cloud)
    s0 = max(0, int((t_cloud - 0.14) * SR))
    s1 = int(t_cloud * SR)
    buf[s0:s1, :] *= 0.04

    t = np.linspace(0, DUR, N, endpoint=False)
    fade = np.clip(t / 0.05, 0.0, 1.0) * np.clip((DUR - t) / 0.25, 0.0, 1.0)
    buf *= fade[:, None]
    return buf


def build_sfx():
    buf = np.zeros((N, 2), dtype=np.float64)
    rng = np.random.default_rng(77)

    # Hook slam on frame 0
    add_stereo(buf, 0.00, sfx_sub_hit(0.45, 130.0, 40.0), gain=0.72, pan=0.5)
    add_stereo(buf, 0.04, sfx_tick(1560.0, 0.04), gain=0.28, pan=0.5)

    # Cut whooshes & hits synced 1 frame (-0.03s) before each segment boundary!
    for idx, seg in enumerate(TL["segments"][1:], 1):
        ct = seg["sceneStart"]
        if seg["id"] == "s10_cloud":
            # Big riser leading into silence cut, then monster hit at ct!
            add_stereo(buf, max(0.0, ct - 1.55), sfx_riser(1.40, rng), gain=0.45, pan=0.5)
            add_stereo(buf, max(0.0, ct - 0.02), sfx_sub_hit(0.55, 150.0, 36.0), gain=0.92, pan=0.5)
            add_stereo(buf, ct, sfx_chime(1174.66, 0.50), gain=0.26, pan=0.5)
        else:
            add_stereo(buf, max(0.0, ct - 0.30), sfx_whoosh(0.30, rng), gain=0.34, pan=0.5)
            add_stereo(buf, max(0.0, ct - 0.02), sfx_sub_hit(0.30, 110.0, 44.0), gain=0.55, pan=0.5)

    # World-specific tactical foley cues
    # s02_mcp: rapid terminal ticks
    s2 = SEGS["s02_mcp"]["sceneStart"]
    for k in range(5):
        add_stereo(buf, s2 + 0.25 + k * 0.22, sfx_tick(1100.0 + k * 140.0, 0.035), gain=0.22, pan=0.35 + k * 0.08)

    # s03_studio: isometric layer lock pops
    s3 = SEGS["s03_studio"]["sceneStart"]
    for k, freq in enumerate([440.0, 523.25, 659.25, 783.99]):
        add_stereo(buf, s3 + 0.22 + k * 0.18, sfx_pop(freq * 0.6, freq, 0.08), gain=0.26, pan=0.3 + k * 0.12)

    # s04_taste: crown bloom chime on "Taste"
    s4 = SEGS["s04_taste"]["sceneStart"]
    add_stereo(buf, s4 + 1.35, sfx_chime(1046.5, 0.60), gain=0.34, pan=0.5)

    # s06_voxel: 5 rapid block drop thuds
    s6 = SEGS["s06_voxel"]["sceneStart"]
    for k in range(5):
        add_stereo(buf, s6 + 0.22 + k * 0.22, sfx_sub_hit(0.14, 180.0 + k * 25, 68.0), gain=0.34, pan=0.3 + (k % 3) * 0.2)

    # s11_qa: verified double lock chime
    s11 = SEGS["s11_qa"]["sceneStart"]
    add_stereo(buf, s11 + 0.70, sfx_chime(880.0, 0.30), gain=0.24, pan=0.4)
    add_stereo(buf, s11 + 1.15, sfx_chime(1318.5, 0.45), gain=0.28, pan=0.6)

    return buf


def write_wav(path, arr):
    pcm = np.clip(arr, -0.98, 0.98)
    pcm = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def main():
    music_wav = AUDIO / "music.wav"
    sfx_wav = AUDIO / "sfx.wav"
    voice_wav = AUDIO / "voice.wav"
    mix_wav = AUDIO / "mix.wav"
    mix_m4a = AUDIO / "mix.m4a"

    write_wav(music_wav, build_music())
    write_wav(sfx_wav, build_sfx())

    fc = (
        "[0:a]aresample=48000,highpass=f=85,acompressor=threshold=-18dB:ratio=3:attack=10:release=140,volume=1.08,asplit=2[vo_sc][vo_mix];"
        "[1:a]aresample=48000,volume=0.82[mus];"
        "[mus][vo_sc]sidechaincompress=threshold=0.025:ratio=6:attack=15:release=240[mus_duck];"
        "[2:a]aresample=48000,volume=0.92[sfx];"
        "[vo_mix][mus_duck][sfx]amix=inputs=3:duration=first:normalize=0[mixed];"
        "[mixed]loudnorm=I=-14:TP=-1.8:LRA=7,alimiter=limit=0.85:level=disabled[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(voice_wav), "-i", str(music_wav), "-i", str(sfx_wav),
            "-filter_complex", fc, "-map", "[out]",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(mix_wav),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(mix_wav), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(mix_m4a),
        ],
        check=True,
    )

    eb = subprocess.run(["ffmpeg", "-i", str(mix_m4a), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    vd = subprocess.run(["ffmpeg", "-i", str(mix_m4a), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    print("MIX_OK:", mix_m4a, f"({mix_m4a.stat().st_size / 1024:.1f} KB)")
    for l in eb.stderr.splitlines():
        if "I:" in l or "Peak:" in l or "LRA:" in l:
            print("  ebur128:", l.strip())
    for l in vd.stderr.splitlines():
        if "mean_volume" in l or "max_volume" in l:
            print("  vol:", l.strip())


if __name__ == "__main__":
    main()
