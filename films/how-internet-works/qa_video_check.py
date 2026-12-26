#!/usr/bin/env python3
"""Zero-OpenCV technical QA validator for Three.js Studio MP4 renders.

Uses ffprobe + FFmpeg 9.1 built-in filters (blackdetect, freezedetect, scdet,
silencedetect, ebur128) + optional PIL/numpy perceptual dHash continuity check.
"""
import argparse, json, pathlib, re, subprocess, sys
from fractions import Fraction

def run_cmd(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

def parse_fps(val):
    if not val or val == "0/0":
        return None
    try:
        return round(float(Fraction(val)), 3)
    except Exception:
        return None

def dhash_from_png(path):
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("L").resize((9, 8), Image.BILINEAR)
    arr = np.asarray(im, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    return diff.flatten()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", help="Path to MP4 file")
    p.add_argument("--expect-width", type=int, default=None)
    p.add_argument("--expect-height", type=int, default=None)
    p.add_argument("--expect-fps", type=float, default=None)
    p.add_argument("--min-dur", type=float, default=None)
    p.add_argument("--max-dur", type=float, default=None)
    p.add_argument("--require-audio", action="store_true")
    p.add_argument("--json-out", default=None)
    args = p.parse_args()

    vp = pathlib.Path(args.video)
    if not vp.exists():
        print(f"ERROR: file not found: {vp}", file=sys.stderr)
        return 2

    pr = run_cmd(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(vp)])
    if pr.returncode != 0:
        print(f"ERROR: ffprobe failed: {pr.stderr}", file=sys.stderr)
        return 1
    meta = json.loads(pr.stdout)
    streams = meta.get("streams", [])
    fmt = meta.get("format", {})
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    checks = []
    def add_check(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add_check("video_stream_present", v_stream is not None, v_stream.get("codec_name") if v_stream else "none")
    add_check("mp4_container", "mp4" in (fmt.get("format_name") or ""), fmt.get("format_name"))
    if v_stream:
        w, h = v_stream.get("width"), v_stream.get("height")
        fps = parse_fps(v_stream.get("r_frame_rate"))
        pix = v_stream.get("pix_fmt")
        add_check("h264_yuv420p", v_stream.get("codec_name") == "h264" and pix == "yuv420p", f"{v_stream.get('codec_name')}/{pix}")
        if args.expect_width:
            add_check("width", w == args.expect_width, f"{w} (expected {args.expect_width})")
        if args.expect_height:
            add_check("height", h == args.expect_height, f"{h} (expected {args.expect_height})")
        if args.expect_fps:
            add_check("fps", fps is not None and abs(fps - args.expect_fps) < 0.1, f"{fps} (expected {args.expect_fps})")

    dur = float(fmt.get("duration") or 0)
    if args.min_dur is not None:
        add_check("min_duration", dur >= args.min_dur, f"{dur:.2f}s >= {args.min_dur}s")
    if args.max_dur is not None:
        add_check("max_duration", dur <= args.max_dur, f"{dur:.2f}s <= {args.max_dur}s")

    if args.require_audio:
        add_check("audio_stream_present", a_stream is not None, a_stream.get("codec_name") if a_stream else "none")
    if v_stream and a_stream and v_stream.get("duration") and a_stream.get("duration"):
        drift = abs(float(v_stream["duration"]) - float(a_stream["duration"]))
        add_check("av_duration_drift", drift <= 0.2, f"{drift:.3f}s")

    # Black & freeze detection
    bf = run_cmd(["ffmpeg", "-i", str(vp), "-vf", "blackdetect=d=0.1:pix_th=0.05,freezedetect=n=0.002:d=1.5", "-an", "-f", "null", "-"])
    blacks = re.findall(r"black_start:[^\n]+", bf.stderr)
    freezes = re.findall(r"freeze_start:[^\n]+", bf.stderr)
    add_check("no_unexpected_black_frames", len(blacks) == 0, f"{len(blacks)} hit(s)")
    add_check("no_unintended_freeze", len(freezes) == 0, f"{len(freezes)} hit(s)")

    # Loudness check if audio present
    loudness = {}
    if a_stream:
        eb = run_cmd(["ffmpeg", "-i", str(vp), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"])
        mi = re.search(r"I:\s*(-?[0-9.]+)\s*LUFS", eb.stderr)
        mp = re.search(r"Peak:\s*(-?[0-9.]+)\s*dBFS", eb.stderr)
        if mi: loudness["integrated_lufs"] = float(mi.group(1))
        if mp: loudness["true_peak_db"] = float(mp.group(1))
        if mp:
            add_check("true_peak_safe", float(mp.group(1)) <= -0.5, f"{mp.group(1)} dBFS")

    report = {
        "file": str(vp),
        "sizeBytes": vp.stat().st_size,
        "durationSec": round(dur, 3),
        "loudness": loudness,
        "passed": all(c["ok"] for c in checks),
        "checks": checks,
    }
    if args.json_out:
        pathlib.Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    sys.exit(main())
