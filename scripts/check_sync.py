#!/usr/bin/env python3
"""Measure real lip-sync error in a rendered cut.

  python3 scripts/check_sync.py exports/cut.mp4 "RAW/video.mp4" work/<clip>/synced.wav work/<clip>/edl.json

For sample points in un-zoomed segments it finds:
  S_v = which SOURCE time the output video frame shows (frame matching), and
  S_a = which SOURCE time the output audio contains (cross-correlation vs the mic track),
and prints the error S_a - S_v in milliseconds (positive = audio is ahead of the picture).
"""
import json
import subprocess
import sys

import numpy as np

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from tools import FFMPEG as FF  # noqa: E402
SR = 8000
W, H = 54, 96


def frames(path, start, dur, crop=None):
    vf = "scale=%d:%d,format=gray" % (W, H)
    r = subprocess.run([FF, "-v", "error", "-ss", "%.3f" % max(0, start), "-i", path, "-t", "%.3f" % dur, "-vf", vf,
                        "-f", "rawvideo", "-"], capture_output=True, check=True)
    a = np.frombuffer(r.stdout, np.uint8).astype(np.float32).reshape(-1, H, W)
    return a


def audio(path, start, dur):
    r = subprocess.run([FF, "-v", "error", "-ss", "%.3f" % max(0, start), "-i", path, "-t", "%.3f" % dur, "-vn",
                        "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def env(x):
    e = np.convolve(np.abs(x - x.mean()), np.ones(80) / 80, mode="same")
    e = np.diff(e, prepend=e[0])
    return (e - e.mean()) / (e.std() + 1e-9)


def main():
    out, src, mic, edl_path = sys.argv[1:5]
    edl = json.load(open(edl_path))
    # output-time map of segments (approx, from EDL)
    t = 0.0
    segs = []
    for k in edl["keep"]:
        d = k["end"] - k["start"]
        segs.append((t, t + d, k))
        t += d
    print("  out_t   src_video   src_audio   error_ms")
    for o0, o1, k in segs:
        if k.get("zoom", 1.0) != 1.0 or o1 - o0 < 2.0:
            continue
        T = (o0 + o1) / 2
        guess = k["start"] + (T - o0)
        # video: match one output frame against source frames +-1.5s around the guess
        of = frames(out, T, 1 / 30)[0]
        sf = frames(src, guess - 1.5, 3.0)
        d = ((sf - of) ** 2).mean(axis=(1, 2))
        sv = guess - 1.5 + int(np.argmin(d)) / 30
        # audio: 1.2s of output audio around T vs mic +-1.5s around the guess
        oa = env(audio(out, T - 0.6, 1.2))
        ma = env(audio(mic, guess - 2.1, 4.2))
        c = np.correlate(ma, oa, mode="valid")
        sa = guess - 2.1 + int(np.argmax(c)) / SR + 0.6
        print("%7.2f  %9.3f  %9.3f   %+7.0f" % (T, sv, sa, (sa - sv) * 1000))


if __name__ == "__main__":
    main()
