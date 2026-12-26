#!/usr/bin/env python3
"""Deterministic renderer and post-encoder for Termux Taste Reel."""

import argparse
import functools
import http.server
import json
import os
import platform
import shutil
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = socketserver.TCPServer(('127.0.0.1', 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def find_chrome(force_lavapipe: bool):
    is_arm = platform.machine() in ('aarch64', 'arm64')
    if force_lavapipe or is_arm:
        env = os.environ.copy()
        env.setdefault(
            'VK_ICD_FILENAMES',
            '/data/data/com.termux/files/usr/share/vulkan/icd.d/lvp_icd.aarch64.json',
        )
        exe = env.get('CHROME_PATH') or '/data/data/com.termux/files/usr/bin/chromium-browser'
        args = [
            '--headless=new',
            '--no-sandbox',
            '--use-gl=angle',
            '--use-angle=vulkan',
            '--enable-features=Vulkan',
            '--disable-vulkan-surface',
            '--ignore-gpu-blocklist',
            '--disable-dev-shm-usage',
            '--hide-scrollbars',
            '--mute-audio',
        ]
        return exe if Path(exe).exists() else None, args, env
    args = [
        '--no-sandbox',
        '--disable-setuid-sandbox',
        '--disable-dev-shm-usage',
        '--use-gl=angle',
        '--use-angle=swiftshader',
        '--enable-unsafe-swiftshader',
        '--ignore-gpu-blocklist',
        '--force-color-profile=srgb',
        '--enable-webgl',
        '--hide-scrollbars',
        '--mute-audio',
    ]
    return None, args, os.environ.copy()


def render_frames(args, timeline):
    from playwright.sync_api import sync_playwright

    fps = int(timeline.get('fps', 30))
    total_dur = float(timeline['totalDuration'])
    total_frames = int(round(total_dur * fps))

    start_f = max(0, args.start_frame)
    end_f = min(total_frames, args.end_frame if args.end_frame is not None else total_frames)

    frames_dir = ROOT / args.frames_dir
    frames_dir.mkdir(parents=True, exist_ok=True)

    httpd, port = start_static_server(ROOT)
    query = '?bloom=1' if args.bloom else ''
    url = f'http://127.0.0.1:{port}/taste_reel.html{query}'
    exe, chrome_args, env = find_chrome(args.lavapipe)

    try:
        with sync_playwright() as p:
            launch_kw = dict(headless=True, args=chrome_args)
            if exe:
                launch_kw['executable_path'] = exe
                launch_kw['env'] = env
            browser = p.chromium.launch(**launch_kw)
            page = browser.new_page(viewport={'width': args.width, 'height': args.height}, device_scale_factor=1)
            errors = []
            page.on('pageerror', lambda err: errors.append(f'pageerror: {err}'))
            page.on('console', lambda msg: errors.append(f'console.{msg.type}: {msg.text}') if msg.type == 'error' else None)
            page.on('requestfailed', lambda req: errors.append(f'reqfailed: {req.url} ({req.failure})'))

            page.goto(url, wait_until='domcontentloaded', timeout=60000)
            page.wait_for_function('() => window.__ready === true && typeof window.seek === "function"', timeout=60000)

            if args.stills:
                stills_dir = ROOT / args.stills_dir
                stills_dir.mkdir(parents=True, exist_ok=True)
                for ts in [float(x) for x in args.stills.split(',') if x.strip()]:
                    page.evaluate(f'(t) => {{ window.seek(t); return new Promise(r => requestAnimationFrame(() => r())); }}', ts)
                    out_p = stills_dir / f'still_{ts:06.2f}s.png'
                    page.screenshot(path=str(out_p), type='png')
                    print(f'WROTE {out_p}')
            else:
                for idx in range(start_f, end_f):
                    t = idx / fps
                    out_p = frames_dir / f'frame_{idx:04d}.png'
                    page.evaluate('(t) => { window.seek(t); return new Promise(r => requestAnimationFrame(() => r())); }', t)
                    page.screenshot(path=str(out_p), type='png')
                    if idx == start_f or idx == end_f - 1 or (idx - start_f) % 30 == 0:
                        print(f'FRAME {idx}/{end_f - 1} t={t:.3f}s')

            browser.close()
            if errors:
                raise RuntimeError('Browser errors encountered:\n' + '\n'.join(errors[:15]))
    finally:
        httpd.shutdown()


def encode_and_package(args, timeline):
    fps = int(timeline.get('fps', 30))
    total_dur = float(timeline['totalDuration'])
    frames_dir = ROOT / args.frames_dir
    out_mp4 = ROOT / args.out
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    frame_list = sorted(frames_dir.glob('frame_*.png'))
    if not frame_list:
        raise FileNotFoundError(f'No frame_*.png files in {frames_dir}')

    # Cover thumbnail from clean opening hero frame
    cover_out = out_mp4.parent / 'cover.png'
    shutil.copyfile(frame_list[0], cover_out)

    # Preview stills at key timeline moments
    previews_dir = out_mp4.parent / 'previews'
    previews_dir.mkdir(parents=True, exist_ok=True)
    for seg in timeline['segments']:
        mid_t = 0.5 * (seg['sceneStart'] + seg['sceneEnd'])
        f_idx = min(len(frame_list) - 1, max(0, int(round(mid_t * fps))))
        src_png = frames_dir / f'frame_{f_idx:04d}.png'
        if src_png.exists():
            from PIL import Image
            Image.open(src_png).convert('RGB').save(previews_dir / f'{seg["id"]}.jpg', quality=92)

    raw_vid = out_mp4.with_suffix('.video_only.mp4')
    vf = (
        'eq=contrast=1.05:saturation=1.07,'
        'vignette=PI/6,'
        'noise=alls=4:allf=t,'
        'scale=out_color_matrix=bt709:out_range=tv,'
        'format=yuv420p,'
        'setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv'
    )
    cmd_v = [
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
        '-framerate', str(fps),
        '-i', str(frames_dir / 'frame_%04d.png'),
        '-vf', vf,
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '17',
        '-pix_fmt', 'yuv420p',
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
        '-movflags', '+faststart',
        str(raw_vid),
    ]
    subprocess.run(cmd_v, check=True)

    audio_path = ROOT / args.audio
    if audio_path.exists():
        cmd_mux = [
            'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
            '-i', str(raw_vid),
            '-i', str(audio_path),
            '-map', '0:v:0', '-map', '1:a:0',
            '-c:v', 'copy',
            '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', '48000',
            '-t', f'{total_dur:.3f}',
            '-movflags', '+faststart',
            str(out_mp4),
        ]
        subprocess.run(cmd_mux, check=True)
        raw_vid.unlink(missing_ok=True)
    else:
        raw_vid.rename(out_mp4)

    print(f'ENCODE_OK out={out_mp4} frames={len(frame_list)} duration={total_dur:.3f}s')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--width', type=int, default=1080)
    ap.add_argument('--height', type=int, default=1920)
    ap.add_argument('--start-frame', type=int, default=0)
    ap.add_argument('--end-frame', type=int, default=None)
    ap.add_argument('--frames-dir', default='frames')
    ap.add_argument('--stills', default=None)
    ap.add_argument('--stills-dir', default='drafts/py_stills')
    ap.add_argument('--bloom', action='store_true')
    ap.add_argument('--lavapipe', action='store_true')
    ap.add_argument('--encode-only', action='store_true')
    ap.add_argument('--render-only', action='store_true')
    ap.add_argument('--audio', default='audio/mix.m4a')
    ap.add_argument('--out', default='out/termux-taste-reel.mp4')
    args = ap.parse_args()

    timeline = json.loads((ROOT / 'timeline.json').read_text())

    if not args.encode_only:
        render_frames(args, timeline)
    if not args.stills and not args.render_only:
        encode_and_package(args, timeline)


if __name__ == '__main__':
    main()
