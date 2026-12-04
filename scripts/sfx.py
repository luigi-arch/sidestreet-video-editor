#!/usr/bin/env python3
"""Synthesised sound-design kit (no stock files). Renders a list of events to a mono 48 kHz WAV.

Event kinds (t = seconds; for riser/swell, t is where it PEAKS, i.e. the hit it leads into):
  riser   build-up of filtered noise + rising tone, cut dead at t       {"dur": 1.6}
  swell   reverse-cymbal style suck-in ending at t (anticipation)       {"dur": 1.0}
  boom    deep impact: sub drop + body + click
  hit     lighter punch for smaller reveals
  whoosh  air movement peaking at t
  shutter camera shutter (news photos)
  type    typewriter clicks starting at t                               {"n": 6}
  pop     soft UI pop (tags)
  tick    timeline tick
  swipe   marker swipe (strike-through)
  stamp   rubber stamp thud
  drone   low tension bed from t to t1                                  {"t1": ...}
"""
import json
import sys
import wave

import numpy as np

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from tools import FFMPEG  # noqa: E402

SR = 48000
rng = np.random.default_rng(11)


def env_ar(n, a, r, curve=2.0):
    e = np.ones(n)
    ai, ri = max(1, int(a * SR)), max(1, int(r * SR))
    e[:ai] = np.linspace(0, 1, ai) ** curve
    e[-ri:] *= np.linspace(1, 0, ri) ** curve
    return e


def band_noise(n, f_lo, f_hi, frame=1024):
    """Noise whose pass-band centre glides from f_lo to f_hi (STFT shaping, vectorised)."""
    hop = frame // 4
    m = n // hop + 4
    x = rng.standard_normal((m, frame // 2 + 1)) + 1j * rng.standard_normal((m, frame // 2 + 1))
    freqs = np.fft.rfftfreq(frame, 1 / SR)
    centres = np.geomspace(f_lo, f_hi, m)
    bw = 0.9  # octaves
    mask = np.exp(-0.5 * (np.log2((freqs[None, :] + 1) / centres[:, None]) / bw) ** 2)
    frames = np.fft.irfft(x * mask, frame) * np.hanning(frame)
    out = np.zeros(m * hop + frame)
    for i in range(m):
        out[i * hop:i * hop + frame] += frames[i]
    out = out[:n]
    return out / (np.abs(out).max() + 1e-9)


def sweep(n, f0, f1, shape="exp"):
    f = np.geomspace(f0, f1, n) if shape == "exp" else np.linspace(f0, f1, n)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def reverb(x, t60=0.6, mix=0.25):
    n = int(t60 * SR)
    ir = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n)
    ir = np.convolve(ir, np.ones(24) / 24, mode="same")   # dark room, no hiss
    ir[0] = 0
    y = np.concatenate([x, np.zeros(n)])
    wet = np.convolve(x, ir)[:len(y)] / 30
    wet = np.pad(wet, (0, len(y) - len(wet)))
    return (1 - mix) * y + mix * wet


def make(kind, ev):
    if kind == "riser":
        d = ev.get("dur", 1.6)
        n = int(d * SR)
        g = np.linspace(0, 1, n) ** 2.6
        y = 0.55 * band_noise(n, 300, 7000) * g + 0.25 * sweep(n, 110, 880) * g
        y += 0.15 * sweep(n, 55, 220) * g
        return y * 0.9, -d
    if kind == "swell":
        d = ev.get("dur", 1.0)
        n = int(d * SR)
        y = band_noise(n, 2500, 9000) * (np.linspace(0, 1, n) ** 3)
        return y * 0.5, -d
    if kind == "boom":
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        sub = np.sin(2 * np.pi * np.cumsum(np.geomspace(90, 32, n)) / SR) * np.exp(-t * 2.6)
        body = band_noise(n, 900, 120) * np.exp(-t * 9)
        click = np.zeros(n); click[:240] = rng.standard_normal(240) * np.linspace(1, 0, 240)
        y = reverb(0.95 * sub + 0.35 * body + 0.3 * click, 1.2, 0.2)
        return y * 0.95, 0.0
    if kind == "hit":
        n = int(0.7 * SR)
        t = np.arange(n) / SR
        y = np.sin(2 * np.pi * np.cumsum(np.geomspace(160, 60, n)) / SR) * np.exp(-t * 7)
        y += 0.4 * band_noise(n, 2000, 400) * np.exp(-t * 18)
        return reverb(y, 0.5, 0.2) * 0.7, 0.0
    if kind == "whoosh":
        d = ev.get("dur", 0.55)
        n = int(d * SR)
        up = band_noise(n, 250, 6000) * env_ar(n, d * 0.62, d * 0.38, 2.2)
        return up * 0.45, -d * 0.62
    if kind == "shutter":
        n = int(0.16 * SR)
        y = np.zeros(n)
        for off, g in ((0, 1.0), (int(0.07 * SR), 0.7)):
            k = int(0.025 * SR)
            y[off:off + k] += band_noise(k, 3000, 1500) * np.exp(-np.arange(k) / (0.004 * SR)) * g
        return y * 0.5, 0.0
    if kind == "type":
        out = np.zeros(int((ev.get("n", 6) * 0.075 + 0.1) * SR))
        for i in range(ev.get("n", 6)):
            k = int(0.03 * SR)
            c = band_noise(k, 4500, 2500) * np.exp(-np.arange(k) / (0.003 * SR))
            c += 0.4 * np.sin(2 * np.pi * 1800 * np.arange(k) / SR) * np.exp(-np.arange(k) / (0.004 * SR))
            o = int((i * 0.075 + rng.uniform(-0.015, 0.015)) * SR)
            out[max(0, o):max(0, o) + k] += c * rng.uniform(0.6, 1.0)
        return out * 0.32, 0.0
    if kind == "pop":
        n = int(0.12 * SR)
        t = np.arange(n) / SR
        y = np.sin(2 * np.pi * np.cumsum(np.geomspace(700, 380, n)) / SR) * np.exp(-t * 40)
        return y * 0.35, 0.0
    if kind == "tick":
        n = int(0.06 * SR)
        t = np.arange(n) / SR
        return np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 90) * 0.18, 0.0
    if kind == "swipe":
        n = int(0.32 * SR)
        return band_noise(n, 1800, 6500) * env_ar(n, 0.04, 0.22) * 0.35, 0.0
    if kind == "stamp":
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        y = np.sin(2 * np.pi * np.cumsum(np.geomspace(130, 55, n)) / SR) * np.exp(-t * 14)
        y += 0.5 * band_noise(n, 1500, 300) * np.exp(-t * 30)
        return reverb(y, 0.35, 0.15) * 0.8, 0.0
    if kind == "flyby":
        d = ev.get("dur", 1.8)
        n = int(d * SR)
        t = np.arange(n) / SR
        h = n // 2
        rumble = band_noise(n, 90, 260)
        air = np.concatenate([band_noise(h, 700, 3800), band_noise(n - h, 3800, 900)])   # doppler-ish rise/fall
        tone = sweep(n, 210, 150) * 0.5 + sweep(n, 420, 300) * 0.25                      # engine whine dropping in pitch
        env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.4
        return (0.55 * rumble + 0.35 * air + 0.18 * tone) * env * 0.75, 0.0
    if kind == "drone":
        d = ev["t1"] - ev["t"]
        n = int(d * SR)
        t = np.arange(n) / SR
        y = 0.6 * np.sin(2 * np.pi * 55 * t) + 0.3 * np.sin(2 * np.pi * 82.4 * t + 0.3 * np.sin(2 * np.pi * 0.2 * t))
        y += 0.15 * band_noise(n, 180, 260)
        return y * env_ar(n, min(0.8, d / 3), min(0.6, d / 3), 1.0) * 0.16, 0.0
    raise ValueError(kind)


def voice_gain(voice_path, n, depth_db=-18.0, look=0.12, release=0.30, thr_db=-40.0):
    """Gain curve that pulls SFX down wherever the voice is active, starting `look` s BEFORE each
    word (so a hit can never land on a soft onset like "Four") and releasing slowly afterwards."""
    import subprocess
    x = np.frombuffer(subprocess.run([FFMPEG, "-v", "error", "-i", voice_path,
                                      "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                     capture_output=True, check=True).stdout, np.float32)
    hop = 160
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + 320] ** 2)) + 1e-9) for i in range(0, len(x) - 320, hop)])
    act = (db > thr_db).astype(float)
    L = int(look * 100)
    act = np.maximum.reduce([np.roll(act, -k) for k in range(L + 1)])          # look-ahead
    g, r = np.zeros_like(act), np.exp(-1 / (release * 100))
    for i in range(len(act)):                                                   # fast attack, slow release
        g[i] = act[i] if act[i] >= (g[i - 1] if i else 0) else (g[i - 1] * r)
    lin = 1 - (1 - 10 ** (depth_db / 20)) * g
    return np.interp(np.arange(n) / SR, np.arange(len(lin)) / 100, lin, right=1.0)


def render(events, dur, path, voice=None):
    out = np.zeros(int((dur + 2) * SR))
    for ev in events:
        y, off = make(ev["kind"], ev)
        y = y * ev.get("gain", 1.0)
        i = int((ev["t"] + off) * SR)
        if i < 0:
            y, i = y[-i:], 0
        out[i:i + len(y)] += y[:len(out) - i]
    out = out[:int(dur * SR)]
    if voice:
        out *= voice_gain(voice, len(out))
    peak = np.abs(out).max()
    if peak > 0.95:
        out *= 0.95 / peak
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    tl = json.load(open(sys.argv[1]))
    render(tl["sfx"], tl["duration"], sys.argv[2])
    print("wrote", sys.argv[2], len(tl["sfx"]), "events")
