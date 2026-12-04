# SideStreet AI Video Editor

Claude Code edits SideStreet's host-to-camera news videos for you, from raw footage to a finished
vertical video. It:

- syncs the separate mic recording to the camera
- follows the script and keeps the last good take of every line
- cuts out laptop glances and dead air
- adds yellow-highlight subtitles
- finds and credits news photos
- animates motion graphics in the SideStreet style (tags, cards, timelines, maps)
- adds sound design
- checks lip sync and every frame before it hands you the file.

On a Mac, everything runs on your own computer and footage is never uploaded anywhere.
**On an iPad?** It works too, in a Claude Code cloud session: see [IPAD.md](IPAD.md). Note that the footage then goes to the cloud.

---

## What you need

- A **Mac with Apple Silicon** (M1 or later) and about 10 GB of free space.
- **Claude Code**: the Claude desktop app (Code tab), signed in to a Claude account with Claude Code access.
- **Homebrew** ([brew.sh](https://brew.sh)) and **Google Chrome**.

## Set up (once, about 10 minutes)

1. Clone the repo somewhere permanent, e.g. your Desktop:
   ```bash
   cd ~/Desktop && git clone https://github.com/luigi-arch/sidestreet-video-editor.git EDITOR
   ```
2. Run the setup:
   ```bash
   cd ~/Desktop/EDITOR && ./setup.sh
   ```
   This installs FFmpeg, Whisper (speech-to-text), Node and numpy, downloads the speech model (about
   550 MB) and the style reference videos (from the repo's release), and finishes with a checklist.
   Every line should show ✓. Run `./setup.sh --check` any time to re-check without installing.

## Make a video

1. Put the footage into `RAW/`: the camera file (`.mp4`), the separate mic recording (`.wav`), and any
   voice-over pickups.
2. Open Claude Code and choose this folder as the project.
3. Open `NEW_VIDEO_PROMPT.md`, fill in the `<…>` placeholders (file names and the script's path), and
   paste the whole thing into Claude.
4. Claude works through the edit and sends you a full-quality file in `exports/` plus a phone-sized
   copy, with a list of what it did and anything that needs your decision.
5. Give notes in plain words ("at 0:19 the transition glitches", "use the alternate hook"), and Claude
   re-renders. Each round takes about 10–15 minutes of machine time.

A typical 70–90 second video takes 2–4 rounds of notes.

## What's in the folder

| | |
|---|---|
| `NEW_VIDEO_PROMPT.md` | The prompt to start a new video. Fill it in and paste it into Claude. |
| `IPAD.md` | How to edit from an iPad (cloud sessions): setup, getting footage in, downloading the result. |
| `rules.md` | **House style**: pacing, captions, graphics, sound, legal framing. Edit it to change how videos are cut. |
| `CLAUDE.md` | Technical instructions Claude reads automatically: the pipeline, tools, and hard-won fixes for sync and glitches. Leave it unless you know why. |
| `setup.sh` | Installs and checks everything. |
| `RAW/` | Your footage. Claude never changes or deletes anything here. |
| `exports/` | Finished videos. |
| `work/` | Working files per video (transcripts, cut lists, graphics frames). Safe to delete once a video is published. |
| `work/terror/` | The worked example (the Daniel Spiteri video): `build_edl.py` (which takes, where to cut) and `build_timeline.py` (every graphic, caption and sound effect). Claude copies this pattern for new videos. It's reference code; the footage isn't included. |
| `references/` | Style reference videos and `vocab.txt` (names Whisper should spell correctly; add new names per story). |
| `assets/endcard.png` | The SideStreet end card. |
| `scripts/` | The tools Claude drives: cutting, syncing, transcribing, graphics engine, sound effects, checks. |

## Keeping everyone up to date

The toolkit improves with every video: Claude fixes a glitch, adds a graphic type, tightens a rule.
Share those improvements through git so the whole team gets them.

- **Before starting a video:** `git pull` to get the latest toolkit.
- **After a video, if Claude changed the toolkit** (anything in `scripts/`, `rules.md`, `CLAUDE.md`):
  ask Claude to "commit and push the toolkit changes". To see what changed, use `git status`.
  Pushing needs write access to the repo (ask Luigi to add you as a collaborator), or open a pull request.
- **Never committed:** footage, exports and working files. `.gitignore` keeps `RAW/`, `exports/` and
  `work/` (except the worked example) out of git automatically.
- **New style reference videos:** add them to the `style-references` release on GitHub, not to git.

## Good to know

- **You stay the editor.** Claude flags misspoken lines, unclear names and legal questions instead of
  guessing. Read its notes at the end of each round.
- **Legal and editorial checks are yours.** Claude follows the script's framing ("police testified",
  "the court heard") and blurs extremist imagery, but publishing decisions (names, faces, wording on
  screen, dates) need a human check.
- **News photos** are pulled from real coverage and credited on screen ("Photo: Newsbook"), the same way
  past SideStreet videos do it.
- **X (Twitter) posts** can't be searched without a login. If a story needs a specific post, paste its
  link into Claude.
- **Disk space:** each video's `work/` folder can reach 1–2 GB (graphics frames, audio). Delete old ones.
- **If something breaks:** run `./setup.sh --check` first. Otherwise describe the problem to Claude. It
  can read `CLAUDE.md`, which documents every fix made so far.
