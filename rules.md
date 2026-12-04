# Edit rules

Claude reads this before every edit. Change anything here; it's your house style.

## Pacing
- Tight, social pacing: about **0.07 s** of air before the first word of a take and **0.12 s** after the last.
- Pauses inside a take longer than **0.32 s** get shortened to about **0.2 s**.
- Every cut lands in silence: never mid-word, never on a breath or lip-smack fragment.
- Find cut points from the mic's energy envelope, not Whisper word times (they can be 0.5 s out).
- Remove moments where the presenter looks down at the laptop between lines. If he looks down while
  speaking, cover it with B-roll or a graphic.
- A short silent beat (~0.3 s) is allowed only where a big reveal hits (black scene, big number).

## Takes and the script
- Follow the script line by line. If a line is said more than once, keep **only the last complete take**,
  unless it's clearly flawed (stumble, wrong word, eyes off camera).
- Cut false starts, "no, no", asides to the crew and filler-only bits.
- If the presenter misspeaks something that changes the meaning (names, dates, legal phrases such as
  "presumed innocent"), **flag it and ask**. Don't caption it differently from what's said. Fix it with a
  pickup or VO.
- Never cut content just to make the video shorter. When unsure, keep it and flag it.

## Output specs
- **1080 × 1920, 30 fps**, H.264 MP4, AAC 192k.
- Loudness **-14 LUFS** integrated, true peak below **-1 dBTP**.
- Also export a phone-sized copy under 30 MB for sharing.

## Captions
- House style: **1–3 words** at a time, bold white, the spoken word highlighted in yellow `#FDC71A`.
- Captions show what is actually said. Remove "um"/"uh" from captions.
- Spell names and places exactly as in `references/vocab.txt`. Whisper misspells names every time (Spiteri,
  Żabbar, Mater Dei, SideStreet), so fix them.
- **Flag every proper noun** whose spelling you aren't sure of.

## Graphics and B-roll
- Style follows `references/Lassana_SideStreet_v1.mp4`: name tags, sticky notes, paper note cards,
  big number + italic serif word, monospace kickers, black full-screen beats, full-screen photo B-roll.
- Graphics land around the centre of the frame, never floating near the top.
- No black screen with a single line of text for more than ~1.5 s: cut back to the speaker or animate.
- Every transition is **one clean hard cut** on the edit; don't stack several fades.
- News photos and posts: real coverage of the story, **credited on screen** ("Photo: Newsbook").
  Blur extremist flags and anything sensitive. Note when the same person's photo appears repeatedly.

## Sound design
- Risers into reveals, booms/hits on big numbers, whooshes on cards and photos, typewriter clicks on
  note cards, pops on tags, fly-bys on maps, a low drone under black scenes.
- SFX always duck under the voice. No effect may mask a word; check this on the final mix.

## Background music
- If a track is supplied: about **-18 dB**, ducked under speech, with a 2 s fade-out at the end.

## Ending
- End on the presenter's sign-off ("Follow SideStreet…") in full, then the SideStreet end card with
  about a 1.3 s hold.

## Editorial and legal (news pieces)
- Keep evidential claims framed as the script frames them ("police testified", "the court heard").
- Follow the script's production notes: words to avoid on screen, what to blur, dates to confirm.

## Review
- Verify the final file before sending: lip sync, no timestamp gaps, no dropped graphics frames,
  every word audible over the SFX, clean cuts (see CLAUDE.md).
- With each version, list the takes used, changes from the script, photo credits, and anything that
  needs a legal check or a decision.
- Never modify or delete anything in `RAW/`.
