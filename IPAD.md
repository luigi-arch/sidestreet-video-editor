# Editing from an iPad

On an iPad, the editing runs in a **Claude Code cloud session**: a temporary Linux computer that
Anthropic runs for you. You drive it from the Claude app, and the iPad itself does nothing heavy.
The toolkit, the rules and the result are the same as on a Mac.

## Before you start: what's different

- **Footage goes to the cloud.** On a Mac nothing leaves the computer. On an iPad, the footage passes
  through Dropbox or Google Drive and is processed in Anthropic's cloud. For sensitive or embargoed
  stories, decide first whether that's acceptable.
- **It's slower.** The cloud machine has 4 processors and no Apple graphics chip. Expect each round of a
  70–90 second video to take roughly 2–3× as long as on a Mac.
- **Sessions are temporary.** Working files disappear once a session ends or is cleaned up, so download
  the finished video as soon as it's ready. Footage stays safe in your Dropbox or Drive.
- **There's no upload or download button for big files in the app.** Footage comes in through a share
  link, and the finished video goes out through GitHub (a private repo only; see below).
- **Laptop-glance detection is approximate.** The Linux detector agrees with the Mac's about 9 times in
  10. Check the frame strips Claude shows you for stray glances.

## One-time setup (about 15 minutes, can be done in Safari on the iPad)

### 1. Make your own **private** copy of the toolkit
The public repo is for sharing the toolkit. Your copy holds the finished videos you download, so it
must be private.
1. Open **github.com/new/import** in Safari (sign in to GitHub).
2. Old repository URL: `https://github.com/luigi-arch/sidestreet-video-editor`
3. Name it, e.g. `sidestreet-video-work`, and choose **Private**. Then select **Begin import**.

### 2. Connect it to Claude
1. Open **claude.ai/code** in Safari, or the Code tab in the Claude app.
2. Connect GitHub if asked, and give the Claude GitHub app access to your new private repo.

### 3. Create a cloud environment for video
At claude.ai/code, add a new environment (for example "Video editing"):
- **Network access:** choose **Limited**, keep **Allow package managers** ticked, and add these
  **Allowed domains**, one per line:
  ```
  dropbox.com
  *.dropbox.com
  *.dropboxusercontent.com
  drive.google.com
  drive.usercontent.google.com
  huggingface.co
  *.huggingface.co
  *.hf.co
  ```
  Leave out the Dropbox or Google lines if you only use one of them.
- **Setup script:** paste this single line. It installs FFmpeg, Whisper, the speech model and the face
  tracker once, and the result is reused for about a week:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/luigi-arch/sidestreet-video-editor/main/scripts/cloud_setup.sh | bash -s -- --system
  ```

The repo also has a session-start hook that finishes setup automatically each time: the graphics
renderer, the reference videos and the folders. You don't need to run anything.

## Making a video

1. **Upload the footage** (camera `.mp4`, mic `.wav`, any voice-over pickups) to Dropbox or Google Drive.
   Share each file as **"Anyone with the link"** and copy the links.
   For Google Drive, share the individual files, not a folder.
2. In the Claude app, start a **new Code session** on your private repo, using the **Video editing**
   environment.
3. Paste `NEW_VIDEO_PROMPT.md` (filled in), and add at the top:
   ```text
   I'm on an iPad (cloud session). First download the footage into RAW/ with scripts/fetch.py:
   camera: <link>
   mic: <link>
   script: <link or paste the script text below>
   When a version is ready, deliver it with scripts/deliver.py and give me the link.
   ```
4. Claude works through the edit just as on a Mac. When a version is ready, it gives you a GitHub link.
   Open it in Safari, tap the **download** button, and save the file to **Files**.
5. Give notes in the same session. Keep the session going until the video is final.

## After publishing
- Delete the delivery branches in your private repo (GitHub → Branches), and the footage from
  Dropbox or Drive, if it shouldn't be kept.
- If Claude improved the toolkit during the edit (scripts, rules), ask it to open a pull request to
  `luigi-arch/sidestreet-video-editor` so everyone gets the fix.

## If something goes wrong
- **"Download failed" / "got a web page instead of a file":** the share link isn't public, or the host
  isn't in the environment's allowed domains (step 3).
- **Whisper or the model is missing:** check the environment's setup script line, then start a new
  session. You can also ask Claude to run `bash scripts/cloud_setup.sh --force`.
- **"Refusing: repo is PUBLIC":** you're in the public toolkit repo. Work in your private copy (step 1).
- **The session was reset and files are gone:** start again from the footage links; the edit decisions
  in your notes make it quick to redo.
