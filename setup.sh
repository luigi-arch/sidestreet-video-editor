#!/bin/bash
# One-time setup for the SideStreet video editor on an Apple Silicon Mac.
#   ./setup.sh           install everything that's missing, then check
#   ./setup.sh --check   only check, install nothing
cd "$(dirname "$0")"
MODEL="$HOME/.cache/whisper.cpp/ggml-large-v3-turbo-q5_0.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
FF=/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg

if [[ "$1" != "--check" ]]; then
  echo "== Installing =="
  if [[ "$(uname -m)" != "arm64" ]]; then
    echo "This toolkit expects an Apple Silicon Mac (M1 or later). Stopping."; exit 1
  fi
  if ! command -v brew >/dev/null; then
    echo "Homebrew is missing. Install it from https://brew.sh, then run ./setup.sh again."; exit 1
  fi
  brew install ffmpeg ffmpeg-full whisper-cpp node
  xcode-select -p >/dev/null 2>&1 || { echo "Installing Xcode Command Line Tools (a dialog will open)…"; xcode-select --install; }
  python3 -m pip install --user --quiet numpy
  if [[ ! -f "$MODEL" ]]; then
    echo "Downloading the Whisper speech model (~550 MB)…"
    mkdir -p "$(dirname "$MODEL")"
    curl -L --fail -o "$MODEL" "$MODEL_URL"
  fi
  (cd scripts/motion && npm install --silent)
  mkdir -p RAW exports work
  # Style reference videos live on the repo's GitHub release (too big for git).
  if ! ls references/*.mp4 >/dev/null 2>&1; then
    if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
      echo "Downloading style reference videos from the GitHub release…"
      gh release download style-references --pattern "*.mp4" --dir references || echo "  (couldn't download — see README)"
    else
      echo "Style reference videos not found. Install the GitHub CLI (brew install gh), run 'gh auth login', then ./setup.sh again."
    fi
  fi
fi

echo "== Checking =="
ok=1
check() { if eval "$2" >/dev/null 2>&1; then echo "  ✓ $1"; else echo "  ✗ $1 — $3"; ok=0; fi; }
check "Apple Silicon Mac"            '[[ "$(uname -m)" == "arm64" ]]'                       "this toolkit needs an M-series Mac"
check "FFmpeg (full build)"          "[[ -x $FF ]] && $FF -hide_banner -filters | grep -q ' subtitles '" "run ./setup.sh"
check "Whisper (whisper-cli)"        'command -v whisper-cli'                                 "run ./setup.sh"
check "Whisper model"                "[[ -f \"$MODEL\" ]]"                                    "run ./setup.sh"
check "Python numpy"                 'python3 -c "import numpy"'                              "run ./setup.sh"
check "Node + puppeteer-core"        '[[ -d scripts/motion/node_modules/puppeteer-core ]]'    "run ./setup.sh"
check "Google Chrome"                '[[ -d "/Applications/Google Chrome.app" ]]'             "install Chrome from google.com/chrome"
check "Swift (for gaze detection)"   'command -v swift'                                       "run: xcode-select --install"
check "Folders RAW/ work/ exports/"  '[[ -d RAW && -d work && -d exports ]]'                  "run ./setup.sh"
check "Style reference videos"       'ls references/Lassana_SideStreet_v1.mp4'                "run ./setup.sh (needs gh auth login)"
if [[ $ok == 1 ]]; then echo "All set. Open this folder in Claude Code and paste NEW_VIDEO_PROMPT.md."; else echo "Fix the ✗ items above."; exit 1; fi
