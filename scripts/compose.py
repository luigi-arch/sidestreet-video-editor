#!/usr/bin/env python3
"""Composite the A-roll cut + motion-graphics frames + sound effects into the final video.

  python3 scripts/compose.py work/<clip>/timeline.json exports/<cut>.mp4 work/<clip>/overlay exports/<final>.mp4
  python3 scripts/compose.py ... --stills 3,7,11 sheet.jpg     (contact sheet of chosen times, for review)

timeline.json supplies: "blur" windows (A-roll blurred + darkened under cards) and "sfx" events.
Sound effects are synthesised here (no stock files needed).
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from tools import FFMPEG  # noqa: E402
SR = 48000


def blur_expr(windows):
    # end-exclusive (graphics are end-exclusive too) so blur and its card always leave on the same frame
    return "+".join("between(t,%.4f,%.4f)" % (a, b - 0.005) for a, b in windows) or "0"


def video_filter(windows):
    e = blur_expr(windows)
    return ("[0:v]split[a][b];[b]gblur=sigma=26,eq=brightness=-0.16:saturation=0.75[bl];"
            "[a][bl]overlay=enable='%s'[bg];[bg][1:v]overlay=format=auto:shortest=0[v]" % e)


# ------------------------------------------------------------------ sfx synthesis
def sfx_track(events, dur, path):
    rng = np.random.default_rng(7)
    out = np.zeros(int(dur * SR) + SR, dtype=np.float64)

    def env(n, a, r):
        e = np.ones(n)
        ai, ri = int(a * SR), int(r * SR)
        e[:ai] = np.linspace(0, 1, ai) ** 2
        e[-ri:] *= np.linspace(1, 0, ri) ** 2
        return e

    def noise_sweep(d, f0, f1, gain):
        n = int(d * SR)
        x = rng.standard_normal(n)
        # crude swept band-pass: one-pole lowpass with moving cutoff, minus a slower lowpass
        f = np.geomspace(f0, f1, n)
        a = np.exp(-2 * np.pi * f / SR)
        y = np.zeros(n); z = 0.0
        for i in range(n):
            z = (1 - a[i]) * x[i] + a[i] * z
            y[i] = z
        hp = np.zeros(n); z = 0.0
        for i in range(n):
            z = 0.02 * y[i] + 0.98 * z
            hp[i] = y[i] - z
        return hp / (np.abs(hp).max() + 1e-9) * gain

    def tone(d, f0, f1, gain, decay):
        n = int(d * SR)
        t = np.arange(n) / SR
        ph = 2 * np.pi * np.cumsum(np.geomspace(f0, f1, n)) / SR
        return np.sin(ph) * np.exp(-t * decay) * gain

    for ev in events:
        k = ev["kind"]
        if k == "whoosh":
            s = noise_sweep(0.42, 300, 5000, 0.22) * env(int(0.42 * SR), 0.28, 0.12)
            start = ev["t"] - 0.28
        elif k == "swipe":
            s = noise_sweep(0.3, 1500, 7000, 0.14) * env(int(0.3 * SR), 0.05, 0.2)
            start = ev["t"]
        elif k == "pop":
            s = tone(0.09, 900, 500, 0.22, 45) * env(int(0.09 * SR), 0.003, 0.05)
            start = ev["t"]
        elif k == "tick":
            s = tone(0.05, 2400, 2000, 0.12, 90) * env(int(0.05 * SR), 0.001, 0.03)
            start = ev["t"]
        elif k == "stamp":
            s = (tone(0.18, 140, 60, 0.45, 22) + noise_sweep(0.18, 2000, 400, 0.12)) * env(int(0.18 * SR), 0.002, 0.12)
            start = ev["t"]
        else:
            continue
        i = max(0, int(start * SR))
        out[i:i + len(s)] += s[:len(out) - i]
    out = np.clip(out, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


def ensure_rgba(frames_dir):
    """Chrome writes fully-opaque frames (black scenes, full-screen B-roll, end card) as RGB PNGs and
    the rest as RGBA. A pixel-format change mid-sequence makes ffmpeg rebuild the filter graph and
    drop frames at exactly those transitions, so convert every RGB frame to RGBA first."""
    from concurrent.futures import ThreadPoolExecutor
    todo = []
    for f in sorted(os.listdir(frames_dir)):
        if f.endswith(".png"):
            with open(os.path.join(frames_dir, f), "rb") as fh:
                if fh.read(26)[25] != 6:          # PNG IHDR colour type 6 = RGBA
                    todo.append(os.path.join(frames_dir, f))

    def conv(path):
        tmp = path[:-4] + "_rgba.png"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", path, "-pix_fmt", "rgba", tmp], check=True)
        os.replace(tmp, path)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(conv, todo))
    if todo:
        print("converted %d opaque frames to RGBA" % len(todo))


def main():
    tl_path, aroll, frames, out = sys.argv[1:5]
    tl = json.load(open(tl_path))
    fps = tl.get("fps", 30)
    if "--stills" in sys.argv:
        times = [float(x) for x in sys.argv[sys.argv.index("--stills") + 1].split(",")]
        sheet = sys.argv[sys.argv.index("--stills") + 2]
        tiles = []
        for t in times:
            f = int(round(t * fps))
            png = os.path.join(frames, "f_%05d.png" % f)
            tile = sheet + ".%05d.jpg" % f
            subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", "%.3f" % t, "-i", aroll, "-i", png, "-filter_complex",
                            video_filter([w for w in tl["blur"] if w[0] <= t <= w[1]] and [[0, 999]] or [])
                            + ";[v]scale=360:-2[o]", "-map", "[o]", "-frames:v", "1", tile], check=True)
            tiles.append(tile)
        n = len(tiles)
        cols = min(8, n)
        inputs = sum([["-i", t] for t in tiles], [])
        rows = (n + cols - 1) // cols
        lay = "|".join("%d_%d" % ((i % cols) * 364, (i // cols) * 644) for i in range(n))
        subprocess.run([FFMPEG, "-v", "error", "-y"] + inputs + ["-filter_complex",
                        "xstack=inputs=%d:layout=%s:fill=gray" % (n, lay) if n > 1 else "null", sheet], check=True)
        for t in tiles:
            os.remove(t)
        print("wrote", sheet)
        return

    ensure_rgba(frames)
    sfx = os.path.splitext(out)[0] + "_sfx.wav"
    mix = os.path.splitext(out)[0] + "_mix.wav"
    vid = os.path.splitext(out)[0] + "_video.mp4"
    import importlib.util
    spec = importlib.util.spec_from_file_location("sfx", os.path.join(os.path.dirname(__file__), "sfx.py"))
    kit = importlib.util.module_from_spec(spec); spec.loader.exec_module(kit)
    kit.render(tl.get("sfx", []), tl["duration"], sfx, voice=aroll)   # SFX pre-ducked under the voice
    dur, tail = float(tl["duration"]), float(tl.get("tail", 0))
    nfr = int(round(dur * fps))
    # Pass 1, audio only. Mixing audio in the same ffmpeg run as the overlay graph reset the audio
    # timestamps mid-stream, and the muxer then squashed samples together (words slid 0.8 s early).
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", aroll, "-i", sfx, "-filter_complex",
                    "[0:a]aresample=48000,apad[va];[1:a]volume=%.2f,apad[fx];"
                    "[va][fx]amix=inputs=2:duration=longest:normalize=0,volume=0.7dB,alimiter=limit=0.79:level=false,"
                    "atrim=end=%.6f[a]" % (tl.get("sfx_gain", 0.6), dur),
                    "-map", "[a]", "-c:a", "pcm_s24le", mix], check=True)
    # Pass 2, video only: exactly nfr frames (last A-roll frame held under the end card for the tail).
    vf = video_filter(tl["blur"])
    if tail:
        vf = vf.replace("[0:v]split[a][b];", "[0:v]tpad=stop_mode=clone:stop_duration=%.3f,split[a][b];" % (tail + 1), 1)
    # -itsoffset -0.01: the A-roll's frame times round a hair below n/30, so without a tiny lead the
    # overlay picks the PREVIOUS graphics frame and every hard cut keeps the old graphic one frame too long.
    # "-r" as an INPUT option makes ffmpeg ignore the A-roll's stored (millisecond-rounded) timestamps and
    # number frames exactly n/30, the same as the PNG sequence, so video frame n always meets graphics frame n.
    subprocess.run([FFMPEG, "-v", "error", "-stats", "-y", "-r", str(fps), "-i", aroll, "-framerate", str(fps),
                    "-i", os.path.join(frames, "f_%05d.png"), "-filter_complex", vf,
                    "-map", "[v]", "-an", "-fps_mode", "cfr", "-r", str(fps), "-frames:v", str(nfr),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", vid], check=True)
    # Pass 3, mux.
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", vid, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    os.remove(mix); os.remove(vid)
    os.remove(sfx)
    print("wrote", out)


if __name__ == "__main__":
    main()
