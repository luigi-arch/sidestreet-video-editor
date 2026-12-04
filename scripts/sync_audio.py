#!/usr/bin/env python3
"""Sync an external mic recording to a camera file by cross-correlating their audio.

  python3 scripts/sync_audio.py "RAW/video.mp4" "RAW/mic.wav" work/<clip>/synced.wav

Measures the offset near the start and near the end (to catch clock drift between
devices), then writes a 48 kHz WAV that lines up sample-for-sample with the video
timeline (silence where the mic wasn't recording).
"""
import json
import subprocess
import sys

import numpy as np

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from tools import FFMPEG, FFPROBE  # noqa: E402
SR = 8000


def load(path, start=0.0, dur=None):
    cmd = [FFMPEG, "-v", "error", "-ss", str(start), "-i", path]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype=np.float32)


def envelope(x):
    x = x - x.mean()
    # emphasise speech onsets; robust to different mic EQ
    e = np.abs(x)
    k = int(SR * 0.01)
    e = np.convolve(e, np.ones(k) / k, mode="same")
    e = np.diff(e, prepend=e[0])
    return (e - e.mean()) / (e.std() + 1e-9)


def xcorr_offset(a, b):
    """Return lag L (s) such that b(t) ~= a(t + L), and a confidence score."""
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
    c = np.concatenate([c[-(len(b) - 1):], c[:len(a)]])
    i = int(np.argmax(c))
    lag = i - (len(b) - 1)
    peak = c[i]
    others = np.delete(c, slice(max(0, i - SR // 2), i + SR // 2))
    return lag / SR, float(peak / (np.std(others) * 1e-9 + np.std(others) + 1e-9))


def duration(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(r.stdout)


def main():
    video, mic, out = sys.argv[1:4]
    vdur, mdur = duration(video), duration(mic)
    # Coarse: first 90s of mic against first 150s of video.
    v = envelope(load(video, 0, 150))
    m = envelope(load(mic, 0, 90))
    off1, conf1 = xcorr_offset(v, m)        # mic t=0 is at video t=off1
    # Fine/drift: a window near the end of the mic.
    ms = max(0.0, mdur - 100)
    vs = max(0.0, ms + off1 - 20)
    v2 = envelope(load(video, vs, 120))
    m2 = envelope(load(mic, ms, 80))
    l2, conf2 = xcorr_offset(v2, m2)
    off2 = vs + l2 - ms
    drift = (off2 - off1) / max(1.0, ms)    # seconds of offset change per mic-second
    res = {"video_duration": vdur, "mic_duration": mdur, "offset_start": round(off1, 4),
           "offset_end": round(off2, 4), "drift_ppm": round(drift * 1e6, 1),
           "confidence_start": round(conf1, 1), "confidence_end": round(conf2, 1)}
    print(json.dumps(res, indent=1))
    if abs(off2 - off1) > 0.5:
        sys.exit("start/end offsets disagree by >0.5s - check the files are the same take")

    # mic speed factor: mic runs (1+drift) relative to camera clock
    tempo = 1.0 / (1.0 + drift) if abs(drift) > 2e-6 else 1.0
    af = []
    if tempo != 1.0:
        af.append("aresample=48000,asetrate=%f,aresample=48000" % (48000 * (1 + drift)))
    else:
        af.append("aresample=48000")
    if off1 >= 0:
        af.append("adelay=%d:all=1" % round(off1 * 1000))
        ss = []
    else:
        ss = ["-ss", "%.4f" % (-off1)]
    af.append("apad,atrim=0:%.4f" % vdur)
    subprocess.run([FFMPEG, "-y", "-v", "error"] + ss + ["-i", mic, "-af", ",".join(af), "-ac", "1",
                    "-c:a", "pcm_s24le", out], check=True)
    json.dump(res, open(out.rsplit(".", 1)[0] + "_sync.json", "w"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
