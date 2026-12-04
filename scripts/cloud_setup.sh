#!/bin/bash
# Setup for Claude Code cloud sessions (Ubuntu 24.04), used when editing from an iPad. Idempotent:
# every step is skipped if it's already done. Does nothing on a Mac (use ./setup.sh there).
#
# Runs in two places (see IPAD.md):
#   1. The cloud environment's "Setup script" (cached for ~7 days, so heavy installs happen once):
#        curl -fsSL https://raw.githubusercontent.com/luigi-arch/sidestreet-video-editor/main/scripts/cloud_setup.sh | bash -s -- --system
#   2. The repo's SessionStart hook (.claude/settings.json) on every session: quick per-session steps,
#      and it also installs anything the cached setup didn't.
set -u
MODE="${1:-}"
if [[ "$(uname -s)" != "Linux" ]]; then exit 0; fi
if [[ "${CLAUDE_CODE_REMOTE:-}" != "true" && "$MODE" != "--system" && "$MODE" != "--force" ]]; then exit 0; fi

log() { echo "[cloud_setup] $*" >&2; }
SUDO=""; if [[ "$(id -u)" != "0" ]] && command -v sudo >/dev/null; then SUDO="sudo"; fi
MODEL="$HOME/.cache/whisper.cpp/ggml-large-v3-turbo-q5_0.bin"
REPO_RAW="https://github.com/luigi-arch/sidestreet-video-editor/releases/download"

# ---- system tools (cached when run as the environment setup script) -------------------------------
if ! command -v ffmpeg >/dev/null || ! ffmpeg -hide_banner -filters 2>/dev/null | grep -q ' subtitles '; then
  log "installing ffmpeg + build tools (apt)"
  $SUDO apt-get update -qq && DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq ffmpeg cmake build-essential git curl >/dev/null
fi

if ! command -v whisper-cli >/dev/null; then
  log "building whisper.cpp (a few minutes, once)"
  W=/opt/whisper.cpp
  [[ -d $W ]] || $SUDO git clone -q --depth 1 https://github.com/ggml-org/whisper.cpp $W
  $SUDO cmake -S $W -B $W/build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF >/dev/null \
    && $SUDO cmake --build $W/build -j"$(nproc)" --target whisper-cli >/dev/null \
    && $SUDO ln -sf $W/build/bin/whisper-cli /usr/local/bin/whisper-cli \
    || log "whisper.cpp build FAILED"
fi

if [[ ! -s "$MODEL" ]]; then
  log "downloading the Whisper model (~550 MB)"
  mkdir -p "$(dirname "$MODEL")"
  # 1st choice: this repo's release (allowed by the default cloud network); 2nd: Hugging Face (needs allowlisting)
  curl -fsSL -o "$MODEL" "$REPO_RAW/models/ggml-large-v3-turbo-q5_0.bin" \
    || curl -fsSL -o "$MODEL" "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin" \
    || { rm -f "$MODEL"; log "model download FAILED (see IPAD.md, network access)"; }
fi

PY_OK=$(python3 -c "import numpy, cv2, mediapipe; print(1)" 2>/dev/null)
if [[ "$PY_OK" != "1" ]]; then
  log "installing Python packages (numpy, MediaPipe, OpenCV)"
  python3 -m pip install -q --break-system-packages "numpy<2" "mediapipe==0.10.21" opencv-python-headless 2>/dev/null \
    || python3 -m pip install -q --user --break-system-packages "numpy<2" "mediapipe==0.10.21" opencv-python-headless \
    || log "pip install FAILED"
fi

[[ "$MODE" == "--system" ]] && { log "system setup done"; exit 0; }

# ---- per-session steps (repo checkout) ------------------------------------------------------------
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$ROOT" || exit 0
mkdir -p RAW exports work
if [[ ! -d scripts/motion/node_modules/puppeteer-core ]]; then
  log "npm install (graphics renderer)"
  (cd scripts/motion && npm install --silent --no-audit --no-fund >/dev/null 2>&1) || log "npm install FAILED"
fi
for f in Lassana_SideStreet_v1.mp4 1105_broll_subs.mp4; do
  [[ -s "references/$f" ]] || curl -fsSL -o "references/$f" "$REPO_RAW/style-references/$f" || rm -f "references/$f"
done
python3 scripts/tools.py >&2 2>/dev/null || true
log "ready"
exit 0
