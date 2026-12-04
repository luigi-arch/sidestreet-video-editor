"""Where the external tools live, on a Mac or on Linux (Claude Code cloud sessions for iPad users).

Every script imports these instead of hard-coding paths. Override any of them with an env var:
  FFMPEG, FFPROBE, WHISPER_CLI, WHISPER_MODEL, CHROME_PATH (the last is read by motion/render.js).
"""
import glob
import os
import shutil
import subprocess

IS_MAC = os.uname().sysname == "Darwin"


def _first(*cands):
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def _has_libass(ff):
    try:
        out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20).stdout
        return " subtitles " in out
    except Exception:
        return False


def _find_ffmpeg():
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    # On a Mac, Homebrew's ffmpeg-full is keg-only and is the build with libass (needed for captions).
    full = _first("/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg", "/usr/local/opt/ffmpeg-full/bin/ffmpeg")
    if full:
        return full
    for cand in (shutil.which("ffmpeg"), "/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if cand and os.path.exists(cand) and _has_libass(cand):
            return cand
    return shutil.which("ffmpeg") or "ffmpeg"


FFMPEG = _find_ffmpeg()
FFPROBE = os.environ.get("FFPROBE") or _first(os.path.join(os.path.dirname(FFMPEG), "ffprobe")) \
    or shutil.which("ffprobe") or "ffprobe"

WHISPER = os.environ.get("WHISPER_CLI") or shutil.which("whisper-cli") or _first(
    "/opt/homebrew/bin/whisper-cli",
    os.path.expanduser("~/.local/bin/whisper-cli"),
    os.path.expanduser("~/whisper.cpp/build/bin/whisper-cli"),
    *glob.glob("/opt/whisper.cpp/build/bin/whisper-cli")) or "whisper-cli"

MODEL = os.environ.get("WHISPER_MODEL") or os.path.expanduser("~/.cache/whisper.cpp/ggml-large-v3-turbo-q5_0.bin")

if __name__ == "__main__":
    print("platform", "mac" if IS_MAC else "linux")
    for k in ("FFMPEG", "FFPROBE", "WHISPER", "MODEL"):
        print("%-8s %s" % (k, globals()[k]))
