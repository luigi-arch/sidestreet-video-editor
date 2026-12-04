Edit a new SideStreet video. Read CLAUDE.md and rules.md first and follow them; the working example of every step is in work/terror/ (build_edl.py, build_timeline.py, photos.json).

## Inputs
- Camera footage: RAW/<VIDEO FILE>.mp4
- Separate mic recording: RAW/<AUDIO FILE>.wav  (sync it to the camera)
- Script: <PATH TO SCRIPT .docx>
- Style reference: references/Lassana_SideStreet_v1.mp4  (plus <OTHER REFERENCES, if any>)
- Optional: VO pickups in RAW/, photos in RAW/photos/

Name the work folder work/<SHORT-NAME>/ and the export exports/<SHORT-NAME>_v1.mp4.

## The edit
1. Sync the mic to the camera, then transcribe the synced mic.
2. Follow the script line by line. Assume the LAST complete take of each line is the best one.
   Verify every take in isolation (scripts/takes.py) and set cut points from the mic's energy envelope,
   never from Whisper's word times. No clipped first or last words, no dead air, no breath fragments.
3. Check where the presenter looks (scripts/gaze.swift). Trim laptop glances from take edges; cover any
   that happen while he is speaking with B-roll or graphics.
4. Punch-in zooms (1.0 / 1.2 / 1.4) to hide jump cuts.
5. Subtitles in the house style: 1–3 words, spoken word in yellow. Spell names correctly (add them to
   references/vocab.txt); captions must match what is actually said.
6. B-roll: find real photos from news coverage of this story (search the articles, download the images)
   and international posts if the story spread abroad. Credit every one on screen ("Photo: Newsbook").
   Blur extremist flags or anything sensitive.
7. Motion graphics in the reference style wherever they fit the script's overlay notes: name tags,
   stickies, big numbers, paper note cards, timelines, quote cards, maps (flightmap with a plane for
   any journey), full-screen B-roll. Graphics land around the centre of the frame. Never leave a black
   screen with one line of text for more than ~1.5 s — cut back to the speaker or animate something.
   Every transition is ONE clean hard cut on the edit (photo, blur and scene leave on the same frame).
8. Sound design: risers into reveals, booms/hits on big numbers, whooshes, typewriter clicks, pops,
   fly-bys, drones under black scenes — ducked under the voice so no word is ever masked.
9. End on the presenter's sign-off, then the SideStreet end card with a short hold.

## Editorial / legal
- Keep every evidential claim framed as the script frames it ("police testified", "the court heard").
- Follow the script's production notes (what not to say on screen, what to blur, dates to confirm).
- Flag anything the presenter misspoke that changes meaning (e.g. a legal phrase) and ask me how to
  fix it — don't silently caption it differently from what's said.

## Before you send me anything, verify on the FINAL file
- verify_cut.py on the cut: no timestamp gaps, lip sync 0 ms (±1 frame).
- Frame count = duration × 30, audio and video the same length, no dropped graphics frames.
- Final audio vs cut cross-correlation constant (~5 ms) from start to end.
- Transcribe the hook, every scene change and the ending from the final mix — every word audible.
- Frame strips across every hard cut — no stray frames.
- -14 LUFS, true peak below -1 dB.

## Deliver
Full-quality file plus a phone-sized copy (under 30 MB). Then tell me: the takes used, anything
cut or changed from the script, every photo and its credit, what you couldn't find, and anything that
needs a legal check or my decision.
