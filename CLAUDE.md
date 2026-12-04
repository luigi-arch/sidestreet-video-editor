# AI Video Editor

This folder is a video-editing workspace. The user drops footage in `RAW/` and asks for edits.
Claude never loads video into context. It works from transcripts and drives FFmpeg via `scripts/ve.py`.

**Read `rules.md` at the start of every job and follow it.**

## Folders
- `RAW/`: source footage, music, B-roll. **Read-only. Never modify, move or delete.**
- `references/`: style examples, and `vocab.txt` (names/terms for spelling).
- `work/<clip>/`: per-clip working files: `words.json`, `silences.json`, `transcript.md`, `edl.json`.
- `exports/`: finished renders, `.srt` captions, `.edl` timelines.

## Tools (Mac or Linux)
Scripts find their tools through `scripts/tools.py` (Mac Homebrew paths, or Linux PATH / `/opt/whisper.cpp`; env overrides `FFMPEG`, `WHISPER_CLI`, `WHISPER_MODEL`, `CHROME_PATH`). Run `python3 scripts/tools.py` to see what was found. Fonts for the graphics are bundled in `assets/fonts/`.
- `ffmpeg-full` at `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg` (has libass for captions). `ve.py` uses it automatically.
- `whisper-cli` (whisper.cpp, Metal-accelerated) with model `~/.cache/whisper.cpp/ggml-large-v3-turbo-q5_0.bin`.
- Python 3 (macOS system Python) with numpy, Node (puppeteer-core in `scripts/motion`), Google Chrome, and Swift (Xcode Command Line Tools). `./setup.sh --check` confirms everything is in place.

## Pipeline: run phases in order, and stop for the user at the review points

1. **Ingest:** `python3 scripts/ve.py probe RAW/<file>` then `python3 scripts/ve.py transcribe RAW/<file> [--lang en|mt|auto]`
   - Speed is roughly 10x realtime on this Mac. Run it in the background for files longer than about 10 minutes.
2. **Rough cut:** `python3 scripts/ve.py autocut work/<clip>`
   - This writes `edl.json` with dead air already shortened per rules.md. Each `keep` segment has `start`/`end` (source seconds), `words` [first,last index] and `text`.
   - Then read `work/<clip>/transcript.md` and **edit `edl.json` by hand** to remove retakes, false starts and filler-only segments. To split a segment mid-sentence, use word times from `words.json` and cut in the gap between words (`prev.end` to `next.start`), never inside a word.
   - Add `"caption_fixes": {"wrong": "Right"}` to edl.json for misspelled names.
3. **Review point:** `python3 scripts/ve.py render work/<clip>/edl.json --preview`, a fast 720p draft. Show the user:
   - a list of what was cut (time range + text + reason)
   - proper nouns that need a spelling check
   - the before/after duration.
   Wait for approval or changes.
4. **Final:** `python3 scripts/ve.py render work/<clip>/edl.json` (full quality, loudness-normalized).
5. **Captions:** `python3 scripts/ve.py srt work/<clip>/edl.json`. Burn in only if asked: `python3 scripts/ve.py burn exports/<x>.mp4 exports/<x>.srt [--size 16 --margin 60]`.
6. **Music (optional):** `python3 scripts/ve.py music exports/<x>.mp4 RAW/<track> [--db -18]` ducks the music under speech.
7. **Hand-off to an NLE (optional):** `python3 scripts/ve.py timeline work/<clip>/edl.json` writes a CMX3600 `.edl`. In DaVinci Resolve or Premiere: import the timeline, then relink to the RAW file.

## Edit decision list format (`work/<clip>/edl.json`)
```json
{
  "source": "RAW/clip.mp4",
  "output": "exports/clip_tight.mp4",
  "settings": {"loudness": -14, "fps": null, "height": null, "crf": 18},
  "keep": [{"start": 0.0, "end": 3.11, "text": "..."}],
  "caption_fixes": {"Sidestreet": "SideStreet"}
}
```
Segments are joined in time order. Adjacent ones (touching ends) are merged automatically.

## Large files
- Transcription extracts a 16 kHz mono WAV first, so file size barely matters.
- Rendering seeks directly to each kept segment, so a 20-minute 4K file is fine. Always use `--preview` before final.
- Don't `cat` words.json for long videos (it's huge). Read `transcript.md`, then look up specific word indices.

## Full SideStreet edit (separate mic, graphics, captions)
Worked example: `work/terror/` (build_edl.py, build_timeline.py). Steps:
1. **Sync the mic:** `python3 scripts/sync_audio.py "RAW/video.mp4" RAW/mic.wav work/<clip>/synced.wav`. This cross-correlates the mic with the camera audio, checks drift, and writes a mic track aligned to the video.
2. **Transcribe the mic:** `python3 scripts/ve.py transcribe RAW/video.mp4 --audio work/<clip>/synced.wav --name <clip>`.
3. **Pick takes:** take the last complete take of each script line. Verify with `python3 scripts/takes.py work/<clip>/takes.json`, which snaps to real silences and re-transcribes each take on its own. Full-file Whisper word times are only approximate, so don't cut on them directly.
4. **Build the EDL:** add `"audio": "work/<clip>/synced.wav"` and set `zoom`/`focus` per segment for punch-ins. Render with `ve.py render`.
5. **Re-transcribe the cut** (`ve.py transcribe exports/<cut>.mp4 --name <clip>_cut`). Captions and graphics are keyed to these output-time word timings.
6. **Graphics and captions:** write `work/<clip>/timeline.json` with a `build_timeline.py` like the terror one (components: sticky, tag, kicker, bignum, quote, list, cards, timeline, photo, fullphoto, flightmap, arc, black, image, captions). Render it with `node scripts/motion/render.js work/<clip>/timeline.json work/<clip>/overlay`. The engine is `scripts/motion/engine.html`, rendered by headless Chrome.
7. **Composite:** `python3 scripts/compose.py work/<clip>/timeline.json exports/<cut>.mp4 work/<clip>/overlay exports/<final>.mp4`. This blurs the A-roll under cards, synthesises the SFX from `scripts/sfx.py`, and mixes audio and video in separate passes.
   For review, add `--stills 3,10,20 sheet.jpg` to get a contact sheet instead of a video.

House style (from `references/Lassana_SideStreet_v1.mp4`): bold white captions of 1–3 words with the spoken word in yellow `#FDC71A`; small spaced-out monospace kickers; paper note cards with yellow monospace tags; yellow name tags; big number + italic serif word in yellow; black full-screen beats; end card at `assets/endcard.png`.

Whisper tip: always use `-mc 0` (already set in ve.py). Without it, Whisper loops on repeated retakes.

**Lip sync, hard-won rules:**
- `ve.py render` snaps pieces to the frame grid, renders exactly N frames per piece, and pads audio to the identical length. That gives continuous 30 fps timestamps.
- Timestamp gaps make many players and Instagram drift, even when ffprobe/timestamp-based checks look fine.
- iPhone HEVC is open-GOP: seeking straight to a cut point drops the first few frames, so the picture comes in late. ve.py seeks 2 s early and trims in the filter.
- Don't renumber timestamps (`setpts=N/...`) after an `overlay=enable=` chain; it truncates the output. compose.py relies on `-fps_mode cfr -r 30` instead.
- Always run `python3 scripts/verify_cut.py <cut.mp4> <source.mp4> <synced.wav> <edl.json>`. It checks for timestamp gaps, then reads frames by index (what players show) against the mic. Expect 0 ms; ±1 frame is the measurement limit.

**Compositing traps (all fixed in compose.py; don't undo):**
- Chrome saves fully-opaque graphics frames as RGB PNGs. The format switch makes ffmpeg drop frames at every full-screen transition, so `ensure_rgba()` converts them first.
- Never mix audio in the same ffmpeg run as the overlay graph. The audio timestamps reset and words slid 0.8 s. compose.py does audio mix → video → mux as separate passes.
- Never stretch video inside the overlay graph (tpad). Put an end hold in the EDL instead: a `"video": "black", "mute": true` piece.
- The A-roll mp4 stores millisecond-rounded timestamps, so ffmpeg's overlay paired video frame n with graphics frame n-1 and every hard cut kept the old graphic one frame too long. compose.py reads the A-roll with input `-r 30` (exact n/30 numbering). render.js samples graphics mid-frame and graphics are end-exclusive. Check cuts with frame strips (`select='between(n\,A\,B)',tile`).
- Stack transitions as one hard cut on the edit (photo + blur + scene all leave on the same frame). Several fades inside half a second reads as a glitch.
- Before sending: scan every frame for dropped graphics, check the final audio against the cut with cross-correlation (it should be a constant ~5 ms), and transcribe the problem spots from the FINAL mix to prove no SFX masks a word.

**VO pickups:** an EDL piece with `"audio_src": "RAW/<vo>.wav"` (times in that file) and `"video": "black"`, covered by `fullphoto` B-roll layers in the timeline. Transcribe the VO's takes in isolation. In full-file context Whisper turned off-mic chatter ("No, it's below") into "And".

**Cut boundaries:** use the mic's 10 ms energy envelope at -45 dB (see `work/terror/build_edl.py`), not Whisper word times or `silences.json`. Whisper times can be 0.5 s out, and the old silence snapping swallowed "Four" and left a second of dead air. Takes can be in any order in the EDL, e.g. a hook filmed last; the renderer keeps EDL order.

**Sound design:** `scripts/sfx.py` synthesises risers (built to end on the hit), booms, hits, whooshes, shutters, typewriter clicks, pops, ticks, swipes, stamps, swells and a drone. List the events in the timeline's `sfx` field. `sfx.render()` ducks them under the voice offline with look-ahead, using the cut's audio, so a hit never lands on a soft first word. Place hits in gaps, not on word onsets.

**Maps:** the `flightmap` component is a full-screen dark map with real lat/lon, a grid and reference cities. A plane banks along a curved route with a dashed trail, the camera follows it then pulls back, and it shows a distance label. Pair it with the `flyby` sound effect. Don't leave a black scene with a single line of text on screen for more than about 1.5 s. Cut back to the speaker or animate something.

**International posts:** X needs a login to search. Visegrád24 also posts to Instagram and Facebook, and their public embeds can be screenshotted with puppeteer (see `RAW/photos/intl/credits.json`). Always blur ISIS flags and fighters (`blurRects`).

**Cloud sessions (iPad users, see IPAD.md):** Linux, 4 CPUs, no GPU. `scripts/cloud_setup.sh` installs everything (it runs from the environment setup script and the SessionStart hook in `.claude/settings.json`). Get footage with `python3 scripts/fetch.py "<Dropbox/Drive share link>"` into `RAW/`. Hand finished videos back with `python3 scripts/deliver.py exports/<file>.mp4`: it pushes a phone-sized copy to a `deliveries/<name>` branch and prints the link, and refuses in a public repo. Use `scripts/gaze.py` instead of `gaze.swift` (same CSV, calibrated to the same 20° rule, about 90% agreement), then double-check glances on frame strips. Working files vanish when the session ends, so deliver each version as soon as it passes the checks.

**Laptop glances:** extract frames at 10 fps to `work/<clip>/gaze/` (file number = time × 10), then run `swift scripts/gaze.swift work/<clip>/gaze > work/<clip>/gaze.csv`. A head pitch of 20° or more means he's looking down at the laptop. Trim those frames from take heads and tails, and cover any during speech with photos or graphics.

**News photos (B-roll):** put photos in `RAW/photos/` with `credits.json` listing outlet, credit and article URL. Always show the credit on screen ("Photo: Newsbook"). Map photos to story moments in `work/<clip>/photos.json`. Use `blurRects` for anything that must be hidden, such as extremist flags. Anchor graphics to spoken phrases (`at("phrase")` in build_timeline.py), never to fixed seconds.

## Multi-clip jobs
Transcribe each clip separately. To assemble several clips into one video, render each to `exports/`, then concatenate them with the FFmpeg concat demuxer, re-encoding if their specs differ.
