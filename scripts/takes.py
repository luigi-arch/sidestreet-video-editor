#!/usr/bin/env python3
"""Verify chosen takes: snap each [start, end] to real silences, re-transcribe each
clip on its own (short clips give Whisper much better word timing), print the text.

  python3 scripts/takes.py work/<clip>/takes.json

takes.json: {"audio": "work/<clip>/synced.wav", "takes": [{"id": "hook1", "start": 67.5, "end": 76.1}, ...]}
Writes work/<clip>/takes_checked.json with snapped times and per-word absolute timings.
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
WHISPER = "/opt/homebrew/bin/whisper-cli"
MODEL = os.path.expanduser("~/.cache/whisper.cpp/ggml-large-v3-turbo-q5_0.bin")
PRE, POST = 0.08, 0.15     # air kept before the first / after the last word


def snap(t, sil, side):
    """side='start': move t back to end of the silence it sits in / just after."""
    for s0, s1 in sil:
        if side == "start" and s0 - 0.05 <= t <= s1 + 0.35:
            return max(s0, s1 - PRE)
        if side == "end" and s0 - 0.35 <= t <= s1 + 0.05:
            return min(s1, s0 + POST)
    return t


def transcribe(audio, s, e, prompt):
    tmp = tempfile.mkdtemp(dir=os.path.join(ROOT, "work"))
    wav = os.path.join(tmp, "c.wav")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", "%.3f" % s, "-t", "%.3f" % (e - s), "-i", audio,
                    "-ac", "1", "-ar", "16000", wav], check=True)
    subprocess.run([WHISPER, "-m", MODEL, "-f", wav, "-l", "en", "-ml", "1", "-sow", "-oj", "-of",
                    os.path.join(tmp, "c"), "-np", "-mc", "0", "--dtw", "large.v3.turbo"] +
                   (["--prompt", prompt] if prompt else []),
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    segs = json.load(open(os.path.join(tmp, "c.json")))["transcription"]
    subprocess.run(["rm", "-r", tmp])
    return [{"w": x["text"].strip(), "start": round(s + x["offsets"]["from"] / 1000, 3),
             "end": round(s + x["offsets"]["to"] / 1000, 3)} for x in segs if x["text"].strip()]


def main():
    path = os.path.abspath(sys.argv[1])
    job = json.load(open(path))
    wd = os.path.dirname(path)
    sil = json.load(open(os.path.join(wd, "silences.json")))
    audio = os.path.join(ROOT, job["audio"])
    vocab = os.path.join(ROOT, "references", "vocab.txt")
    prompt = ", ".join(l.strip() for l in open(vocab) if l.strip() and not l.startswith("#")) + "."
    out = []
    for t in job["takes"]:
        s = t["start"] if t.get("exact") else snap(t["start"], sil, "start")
        e = t["end"] if t.get("exact") else snap(t["end"], sil, "end")
        words = transcribe(audio, s, e, prompt)
        text = " ".join(w["w"] for w in words)
        print("%-10s %8.2f-%8.2f (%4.1fs)  %s" % (t["id"], s, e, e - s, text))
        out.append(dict(t, start=round(s, 3), end=round(e, 3), text=text, words=words))
    json.dump(out, open(os.path.join(wd, "takes_checked.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
