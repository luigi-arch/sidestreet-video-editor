#!/usr/bin/env python3
"""Strict lip-sync + continuity check for a rendered cut.

  python3 scripts/verify_cut.py exports/<cut>.mp4 "RAW/<source>.mp4" work/<clip>/synced.wav work/<clip>/edl.json

1. Video timestamps must be gap-free 30 fps (players that assume CFR otherwise drift).
2. For points across every piece, it reads the output frame by INDEX (what any player shows),
   finds which source frame that is, finds which source moment the output audio is, and
   reports the difference. Expect 0 ms (±1 frame = ±33 ms is the measurement resolution).
"""
import json
import subprocess
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
import check_sync as cs  # noqa: E402
from tools import FFPROBE  # noqa: E402

FPS = 30


def main():
    out, src, mic, edl_path = sys.argv[1:5]
    pk = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries",
                         "packet=pts_time", "-of", "csv=p=0", out], capture_output=True, text=True).stdout
    p = sorted(float(l.strip().strip(",")) for l in pk.splitlines() if l.strip())
    bad = [(round(p[i], 3), round(p[i + 1] - p[i], 4)) for i in range(len(p) - 1) if abs(p[i + 1] - p[i] - 1 / FPS) > 0.002]
    print("frames %d, timestamp gaps: %s" % (len(p), bad or "none"))

    edl = json.load(open(edl_path))
    merged = []
    for k in edl["keep"]:
        if merged and 0 <= k["start"] - merged[-1]["end"] < 0.02 and k.get("zoom") == merged[-1].get("zoom") \
                and k.get("focus") == merged[-1].get("focus"):
            merged[-1] = dict(merged[-1], end=k["end"])
        else:
            merged.append(dict(k))
    t, errs = 0.0, []
    for k in merged:
        f0, f1 = round(k["start"] * FPS), round(k["end"] * FPS)
        o0, o1, s0 = t, t + (f1 - f0) / FPS, f0 / FPS
        t = o1
        for T in np.arange(o0 + 0.5, o1 - 0.3, 2.0):
            if T < 0.7:
                continue
            z = k.get("zoom", 1.0)
            fx, fy = k.get("focus", [0.5, 0.5])
            guess = s0 + (T - o0)
            crop = ("crop=w=iw/%.4f:h=ih/%.4f:x=(iw-iw/%.4f)*%.4f:y=(ih-ih/%.4f)*%.4f," % (z, z, z, fx, z, fy)) if z > 1.001 else ""
            n = int(round(T * FPS))
            r = subprocess.run([cs.FF, "-v", "error", "-i", out, "-vf", "select=eq(n\\,%d),scale=54:96,format=gray" % n,
                                "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, check=True)
            of = np.frombuffer(r.stdout, np.uint8).astype(np.float32).reshape(96, 54)
            r = subprocess.run([cs.FF, "-v", "error", "-ss", "%.3f" % (guess - 3.0), "-i", src, "-t", "6", "-vf",
                                crop + "scale=54:96,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True)
            sf = np.frombuffer(r.stdout, np.uint8).astype(np.float32).reshape(-1, 96, 54)
            d = ((sf - of) ** 2).mean(axis=(1, 2))
            # only trust frames inside +-1s (seeking 3s early avoids the HEVC dropped-frame problem)
            lo, hi = 60, 120
            sv = guess - 3.0 + (lo + int(np.argmin(d[lo:hi]))) / FPS
            oa = cs.env(cs.audio(out, n / FPS - 0.6, 1.2))
            ma = cs.env(cs.audio(mic, guess - 2.1, 4.2))
            sa = guess - 2.1 + int(np.argmax(np.correlate(ma, oa, mode="valid"))) / cs.SR + 0.6
            errs.append((sa - sv) * 1000)
            print("%6.2f  %-8s %.1f  %+6.0f ms" % (T, k.get("id", ""), z, errs[-1]))
    print("mean %+.0f ms, worst %+.0f ms over %d points" % (np.mean(errs), max(errs, key=abs), len(errs)))


if __name__ == "__main__":
    main()
