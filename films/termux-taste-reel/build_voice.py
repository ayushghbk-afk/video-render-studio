import asyncio
import json
import pathlib
import re
import subprocess
import wave
import numpy as np
import edge_tts

PROJ = pathlib.Path(__file__).resolve().parent
AUDIO = PROJ / "audio"
LINES = json.loads((PROJ / "lines.json").read_text(encoding="utf-8"))
WHISPER_CLI = pathlib.Path.home() / "mcp-workspace" / "Reels studio" / "tools" / "whisper.cpp" / "build" / "bin" / "whisper-cli"
WHISPER_MODEL = pathlib.Path.home() / "mcp-workspace" / "Reels studio" / "tools" / "whisper.cpp" / "models" / "ggml-base.en.bin"

VOICE = "en-US-AndrewNeural"
RATE = "+10%"
SR = 48000
LEAD_SEC = 0.08


async def synth_one(text, out_mp3):
    for attempt in range(4):
        try:
            comm = edge_tts.Communicate(text, VOICE, rate=RATE)
            await comm.save(str(out_mp3))
            return
        except Exception:
            if attempt == 3:
                raise
            await asyncio.sleep(1.5)


def probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def mp3_to_trimmed_wav(mp3, wav):
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3),
            "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(wav),
        ],
        check=True,
    )


def make_silence(wav, dur):
    n = max(1, int(round(SR * dur)))
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.zeros((n, 2), dtype=np.int16).tobytes())


def extract_whisper_words(seg_wav, t_offset, display_caption):
    """Align display words to real Whisper BPE token timestamps."""
    w16 = seg_wav.with_suffix(".16k.wav")
    if not w16.exists():
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(seg_wav), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(w16)],
            check=True,
        )
    out_prefix = seg_wav.with_suffix(".w")
    wjson = pathlib.Path(str(out_prefix) + ".json")
    if not wjson.exists():
        subprocess.run(
            [str(WHISPER_CLI), "-m", str(WHISPER_MODEL), "-f", str(w16), "-ml", "1", "-sow", "-ojf", "-np", "-of", str(out_prefix)],
            check=True, capture_output=True, text=True,
        )
    raw = json.loads(wjson.read_text(encoding="utf-8"))

    # Collect raw non-special BPE tokens with offsets
    bpe = []
    for item in raw.get("transcription", []):
        for tk in item.get("tokens", []):
            txt = tk.get("text", "")
            if txt.startswith("[_") and txt.endswith("]"):
                continue
            off = tk.get("offsets", {})
            bpe.append((txt, int(off.get("from", 0)), int(off.get("to", 0))))

    # Group BPE tokens into word-level chunks (splitting on space OR hyphen/dot boundaries when matching multi-word phrases)
    clean_words = display_caption.split()
    words_grouped = []
    cur_t, cur_s, cur_e = "", None, None
    for txt, ts, te in bpe:
        if txt in (".", ",", "!", "?", ";", ":"):
            continue
        is_sep = txt.startswith(" ") or (txt == "-")
        if is_sep and cur_t.strip():
            words_grouped.append((cur_t.strip(), cur_s, cur_e))
            cur_t, cur_s, cur_e = "", None, None
        if txt == "-":
            continue
        if not cur_t.strip():
            cur_s = ts
        cur_t += txt
        cur_e = max(cur_e or te, te)
    if cur_t.strip():
        words_grouped.append((cur_t.strip(), cur_s, cur_e))

    # Special case: if Whisper fused "Subc3.js" into 1 group while clean_words has 2 ("Subsea", "Three.js."), split at digit/dot BPE token!
    if len(words_grouped) < len(clean_words) and len(bpe) >= len(clean_words):
        # Rebuild directly from meaningful alphanumeric BPE tokens
        alpha_bpe = [(t.strip(), s, e) for t, s, e in bpe if re.search(r"[A-Za-z0-9]", t)]
        # Try grouping BPE by character length proportions of clean_words
        if len(alpha_bpe) >= len(clean_words):
            total_chars = sum(len(re.sub(r"[^A-Za-z0-9]", "", w)) for w in clean_words) or 1
            words_grouped = []
            idx = 0
            cum = 0
            for ci, cw in enumerate(clean_words):
                cw_len = len(re.sub(r"[^A-Za-z0-9]", "", cw))
                target_end = len(alpha_bpe) if ci == len(clean_words) - 1 else max(idx + 1, round((cum + cw_len) / total_chars * len(alpha_bpe)))
                target_end = min(len(alpha_bpe) - (len(clean_words) - 1 - ci), target_end)
                span = alpha_bpe[idx:target_end]
                words_grouped.append((cw, span[0][1], span[-1][2]))
                idx = target_end
                cum += cw_len

    out = []
    if len(words_grouped) == len(clean_words):
        for cw, (_, s, e) in zip(clean_words, words_grouped):
            out.append({
                "text": cw,
                "startMs": int(round(t_offset * 1000)) + int(s),
                "endMs": int(round(t_offset * 1000)) + max(int(s) + 80, int(e)),
            })
    else:
        n_w = max(1, len(words_grouped))
        n_c = len(clean_words)
        for ci, cw in enumerate(clean_words):
            i0 = int(ci * n_w / n_c)
            i1 = max(i0, int((ci + 1) * n_w / n_c) - 1)
            s = words_grouped[i0][1] if words_grouped else 0
            e = words_grouped[i1][2] if words_grouped else int(probe_dur(seg_wav) * 1000)
            out.append({
                "text": cw,
                "startMs": int(round(t_offset * 1000)) + int(s),
                "endMs": int(round(t_offset * 1000)) + max(int(s) + 80, int(e)),
            })

    for i in range(len(out)):
        if i > 0 and out[i]["startMs"] < out[i - 1]["endMs"]:
            out[i]["startMs"] = out[i - 1]["endMs"]
        if out[i]["endMs"] <= out[i]["startMs"]:
            out[i]["endMs"] = out[i]["startMs"] + 80
    return out


def write_srt(segments, srt_path):
    def ts(sec):
        ms = int(round(sec * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    blocks = [f"{idx}\n{ts(seg['tStart'])} --> {ts(seg['tEnd'])}\n{seg['caption']}\n" for idx, seg in enumerate(segments, 1)]
    srt_path.write_text("\n".join(blocks), encoding="utf-8")


async def main():
    AUDIO.mkdir(parents=True, exist_ok=True)
    segments = []
    concat_parts = []
    word_tokens = []

    lead_wav = AUDIO / "sil_lead.wav"
    make_silence(lead_wav, LEAD_SEC)
    concat_parts.append(lead_wav)
    t = LEAD_SEC

    for i, line in enumerate(LINES):
        mp3 = AUDIO / f"{line['id']}.mp3"
        wav = AUDIO / f"{line['id']}.wav"
        if not mp3.exists():
            await synth_one(line["voice"], mp3)
        if not wav.exists():
            mp3_to_trimmed_wav(mp3, wav)
        vo_dur = probe_dur(wav)

        gap_after = float(line.get("gapAfter", 0.14))
        pad_extra = max(0.0, float(line.get("minDur", 1.8)) - (vo_dur + gap_after + (LEAD_SEC if i == 0 else 0.0)))
        total_gap = gap_after + pad_extra

        scene_start = 0.0 if i == 0 else round(t - (float(LINES[i - 1].get("gapAfter", 0.14)) * 0.4), 3)
        t_vo_start = round(t, 3)
        t_vo_end = round(t + vo_dur, 3)

        toks = extract_whisper_words(wav, t_vo_start, line["caption"])
        for tk in toks:
            tk["segId"] = line["id"]
        word_tokens.extend(toks)

        concat_parts.append(wav)
        t += vo_dur

        gap_wav = AUDIO / f"sil_gap_{i:02d}.wav"
        make_silence(gap_wav, total_gap)
        concat_parts.append(gap_wav)
        t += total_gap

        seg = dict(line)
        seg["tStart"] = t_vo_start
        seg["tEnd"] = t_vo_end
        seg["voDuration"] = round(vo_dur, 3)
        seg["sceneStart"] = scene_start
        seg["sceneEnd"] = round(t - (0.0 if i == len(LINES) - 1 else gap_after * 0.4), 3)
        segments.append(seg)

    for i in range(len(segments) - 1):
        segments[i]["sceneEnd"] = segments[i + 1]["sceneStart"]
    total_dur = round(t, 3)
    segments[-1]["sceneEnd"] = total_dur

    list_txt = AUDIO / "concat.txt"
    list_txt.write_text("\n".join(f"file '{p.name}'" for p in concat_parts) + "\n", encoding="utf-8")
    voice_wav = AUDIO / "voice.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-c:a", "pcm_s16le", str(voice_wav)],
        check=True,
    )

    pages = []
    for seg in segments:
        stoks = [tk for tk in word_tokens if tk["segId"] == seg["id"]]
        for j in range(0, len(stoks), 4):
            chunk = stoks[j : j + 4]
            pages.append({
                "segId": seg["id"],
                "startMs": chunk[0]["startMs"],
                "endMs": int(round(seg["sceneEnd"] * 1000)) if j + 4 >= len(stoks) else chunk[-1]["endMs"] + 60,
                "tokens": chunk,
            })

    meta = {
        "voice": VOICE,
        "rate": RATE,
        "totalDuration": total_dur,
        "fps": 30,
        "segments": segments,
        "wordTokens": word_tokens,
        "captionPages": pages,
    }
    (PROJ / "timeline.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    write_srt(segments, AUDIO / "captions.srt")
    print(f"VOICE_OK totalDuration={total_dur:.3f}s segments={len(segments)} wordTokens={len(word_tokens)}")


if __name__ == "__main__":
    asyncio.run(main())
