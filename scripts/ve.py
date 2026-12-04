#!/usr/bin/env python3
"""ve.py - small video-editing toolkit that Claude drives from the command line.

Every command works on files on disk; nothing is uploaded anywhere.

  python3 scripts/ve.py probe      RAW/clip.mp4
  python3 scripts/ve.py transcribe RAW/clip.mp4 [--lang en]
  python3 scripts/ve.py autocut    work/clip            -> work/clip/edl.json
  python3 scripts/ve.py render     work/clip/edl.json [--preview]
  python3 scripts/ve.py srt        work/clip/edl.json  -> exports/<name>.srt
  python3 scripts/ve.py burn       exports/x.mp4 exports/x.srt
  python3 scripts/ve.py music      exports/x.mp4 RAW/music.mp3 [--db -20]
  python3 scripts/ve.py loudnorm   exports/x.mp4
  python3 scripts/ve.py timeline   work/clip/edl.json  -> exports/<name>.edl (CMX3600 for Resolve/Premiere)

Times are always in seconds of the SOURCE file unless stated otherwise.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools import FFMPEG, FFPROBE, WHISPER, MODEL  # noqa: E402  (Mac or Linux)

# Defaults; rules.md is the human-readable source of truth, edl.json can override per job.
DEFAULTS = {
    "max_pause": 1.0,       # silences longer than this get shortened...
    "keep_pause": 0.3,      # ...down to this much air
    "lead_in": 0.15,        # air kept before the first word
    "tail_out": 0.4,        # air kept after the last word
    "silence_db": -35,      # silencedetect noise floor
    "loudness": -14.0,      # LUFS target
    "true_peak": -1.0,
    "crf": 18,
    "preset": "medium",
}


def run(cmd, capture=False, quiet=True):
    if not quiet:
        print("+", " ".join(cmd), file=sys.stderr)
    r = subprocess.run(cmd, stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                       stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-4000:])
        sys.exit("command failed: " + cmd[0])
    return r


def rel(p):
    return os.path.relpath(p, ROOT)


def probe(path):
    r = run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], capture=True)
    d = json.loads(r.stdout)
    info = {"path": rel(path), "duration": float(d["format"].get("duration", 0)),
            "size_mb": round(int(d["format"].get("size", 0)) / 1e6, 1)}
    for s in d["streams"]:
        if s["codec_type"] == "video" and "width" not in info:
            num, den = (s.get("avg_frame_rate") or s.get("r_frame_rate") or "30/1").split("/")
            w, h = s["width"], s["height"]
            # Cameras often store a portrait shot as landscape + a rotation tag. ffmpeg auto-rotates
            # when decoding, so report the size as displayed.
            rot = next((int(sd.get("rotation", 0)) for sd in s.get("side_data_list", []) if "rotation" in sd),
                       int(s.get("tags", {}).get("rotate", 0) or 0))
            if abs(rot) % 180 == 90:
                w, h = h, w
            info.update(width=w, height=h, vcodec=s["codec_name"],
                        fps=round(float(num) / float(den or 1), 3))
        elif s["codec_type"] == "audio" and "acodec" not in info:
            info.update(acodec=s["codec_name"], sample_rate=int(s.get("sample_rate", 48000)),
                        channels=s.get("channels"))
    return info


def workdir_for(src):
    name = os.path.splitext(os.path.basename(src))[0]
    d = os.path.join(ROOT, "work", name)
    os.makedirs(d, exist_ok=True)
    return d, name


def detect_silences(audio, db, min_d):
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", audio, "-af",
             "silencedetect=noise=%sdB:d=%s" % (db, min_d), "-f", "null", "-"], capture=True)
    out, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            out.append([round(start, 3), round(float(m.group(1)), 3)])
            start = None
    return out


# ---------------------------------------------------------------- transcribe
def cmd_transcribe(a):
    src = os.path.abspath(a.source)
    wd, name = workdir_for(src)
    if a.name:
        name = a.name
        wd = os.path.join(ROOT, "work", name)
        os.makedirs(wd, exist_ok=True)
    info = probe(src)
    print("source:", json.dumps(info))
    wav = os.path.join(wd, "audio16k.wav")
    # --audio: a separate (already synced) mic track to transcribe instead of the camera audio
    audio_src = os.path.abspath(a.audio) if a.audio else src
    run([FFMPEG, "-y", "-hide_banner", "-i", audio_src, "-vn", "-ac", "1", "-ar", "16000", wav])

    # Only names/terms go in the prompt. A prompt full of fillers ("um, uh") wrecks timestamps.
    prompt = ""
    vocab = os.path.join(ROOT, "references", "vocab.txt")
    if os.path.exists(vocab):
        words = [w.strip() for w in open(vocab) if w.strip() and not w.startswith("#")]
        if words:
            prompt = ", ".join(words) + "."
    base = os.path.join(wd, "whisper")
    print("transcribing (this takes roughly 1/10 of the video length on Apple Silicon)...")
    run([WHISPER, "-m", MODEL, "-f", wav, "-l", a.lang, "-ml", "1", "-sow", "-oj", "-of", base,
         "-np", "-mc", "0", "--dtw", "large.v3.turbo"] + (["--prompt", prompt] if prompt else []))
    raw = json.load(open(base + ".json"))

    words = []
    for seg in raw["transcription"]:
        t = seg["text"].strip()
        if not t:
            continue
        words.append({"w": t, "start": seg["offsets"]["from"] / 1000.0, "end": seg["offsets"]["to"] / 1000.0})

    sil = detect_silences(wav, a.silence_db, 0.25)
    # Whisper tends to stretch a word's end into the following silence; trim it back.
    for w in words:
        for s0, s1 in sil:
            if w["start"] + 0.05 < s0 < w["end"]:
                w["end"] = s0
            if w["start"] < s1 < w["end"] - 0.05 and s0 <= w["start"]:
                w["start"] = s1
        w["start"], w["end"] = round(w["start"], 3), round(max(w["end"], w["start"] + 0.02), 3)
    for i, w in enumerate(words):
        w["i"] = i

    meta = {"source": rel(src), "name": name, "duration": info["duration"], "fps": info.get("fps"),
            "width": info.get("width"), "height": info.get("height"), "lang": a.lang,
            "audio": rel(audio_src) if a.audio else None}
    json.dump({"meta": meta, "words": words}, open(os.path.join(wd, "words.json"), "w"), indent=0)
    json.dump(sil, open(os.path.join(wd, "silences.json"), "w"))
    write_readable(wd, meta, words, sil)
    print("wrote", rel(wd) + "/{words.json, silences.json, transcript.md}")
    print("words:", len(words), " silences >=0.25s:", len(sil))


def write_readable(wd, meta, words, sil):
    def fmt(t):
        return "%d:%05.2f" % (int(t // 60), t % 60)

    lines, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt["start"] - w["end"]) if nxt else 99
        if gap >= 0.45 or (w["w"][-1:] in ".?!" and len(cur) >= 4) or len(cur) >= 18:
            lines.append((cur, gap if nxt else None))
            cur = []
    out = ["# Transcript: %s" % meta["source"],
           "duration %s | %s words | times are source seconds | #N = word index in words.json" %
           (fmt(meta["duration"]), len(words)), ""]
    if words and words[0]["start"] > 0.5:
        out.append("    -- %.1fs before first word" % words[0]["start"])
    for ws, gap in lines:
        out.append("[%s - %s] #%d-%d  %s" % (fmt(ws[0]["start"]), fmt(ws[-1]["end"]), ws[0]["i"], ws[-1]["i"],
                                             " ".join(x["w"] for x in ws)))
        if gap is not None and gap >= 0.45:
            out.append("    -- pause %.1fs" % gap)
    open(os.path.join(wd, "transcript.md"), "w").write("\n".join(out) + "\n")


# ------------------------------------------------------------------- autocut
def cmd_autocut(a):
    wd = os.path.abspath(a.workdir)
    data = json.load(open(os.path.join(wd, "words.json")))
    meta, words = data["meta"], data["words"]
    p = dict(DEFAULTS)
    for k in ("max_pause", "keep_pause"):
        if getattr(a, k) is not None:
            p[k] = getattr(a, k)
    if not words:
        sys.exit("no words in transcript")

    # Group words into runs separated by pauses; long pauses are shortened to keep_pause.
    segs, start = [], max(0.0, words[0]["start"] - p["lead_in"])
    first = 0
    for i, w in enumerate(words):
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt["start"] - w["end"]) if nxt else None
        sentence_end = w["w"][-1:] in ".?!"
        if nxt is None:
            end = min(meta["duration"], w["end"] + p["tail_out"])
        elif gap > p["max_pause"]:
            end = w["end"] + p["keep_pause"] / 2
        elif sentence_end and gap >= 0.25:
            end = (w["end"] + nxt["start"]) / 2      # split point only, no time removed
        else:
            continue
        segs.append({"start": round(start, 3), "end": round(end, 3), "words": [first, i],
                     "text": " ".join(x["w"] for x in words[first:i + 1])})
        if nxt is not None:
            start = nxt["start"] - p["keep_pause"] / 2 if gap > p["max_pause"] else end
            first = i + 1

    out_name = meta["name"]
    edl = {"source": meta["source"], "audio": meta.get("audio"), "output": "exports/%s_tight.mp4" % out_name,
           "settings": {"loudness": p["loudness"], "fps": None, "height": None},
           "keep": segs}
    path = os.path.join(wd, "edl.json")
    json.dump(edl, open(path, "w"), indent=1)
    kept = sum(s["end"] - s["start"] for s in segs)
    print("wrote %s: %d segments, %.1fs -> %.1fs (removed %.1fs of dead air)" %
          (rel(path), len(segs), meta["duration"], kept, meta["duration"] - kept))
    print("Next: delete/trim segments that are retakes or false starts, then render.")


# -------------------------------------------------------------------- render
def merged_keeps_opts(keeps):
    # keep EDL order (takes can be re-ordered, e.g. a hook filmed last); merge only touching neighbours
    ks = [dict(k, start=float(k["start"]), end=float(k["end"])) for k in keeps]
    out = []
    for k in ks:
        if k["end"] - k["start"] < 0.04:
            continue
        p = out[-1] if out else None
        if p and 0 <= k["start"] - p["end"] < 0.02 and k.get("zoom", 1.0) == p.get("zoom", 1.0) \
                and k.get("focus") == p.get("focus") and k.get("source") == p.get("source") \
                and k.get("audio_src") == p.get("audio_src"):
            p["end"] = max(p["end"], k["end"])
        else:
            out.append(k)
    return out


def merged_keeps(keeps):
    ks = sorted(([float(k["start"]), float(k["end"])] for k in keeps), key=lambda x: x[0])
    out = []
    for s, e in ks:
        if e - s < 0.04:
            continue
        if out and s - out[-1][1] < 0.02:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def loudnorm_filter(path, target, tp, extra_af=""):
    """Two-pass EBU R128: measure, then apply linear normalisation."""
    pre = (extra_af + ",") if extra_af else ""
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
             pre + "loudnorm=I=%s:TP=%s:LRA=11:print_format=json" % (target, tp), "-f", "null", "-"], capture=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return pre + "loudnorm=I=%s:TP=%s:LRA=11" % (target, tp)
    j = json.loads(m.group(0))
    if j["input_i"] in ("-inf", "inf"):
        return extra_af or "anull"
    return pre + ("loudnorm=I=%s:TP=%s:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:"
                  "measured_thresh=%s:offset=%s:linear=true" %
                  (target, tp, j["input_i"], j["input_tp"], j["input_lra"], j["input_thresh"], j["target_offset"]))


def cmd_render(a):
    edl_path = os.path.abspath(a.edl)
    edl = json.load(open(edl_path))
    src = os.path.join(ROOT, edl["source"])
    info = probe(src)
    st = edl.get("settings", {})
    keeps = merged_keeps(edl["keep"])
    if not keeps:
        sys.exit("edl has no keep segments")

    out = os.path.join(ROOT, a.output or edl["output"])
    if a.preview:
        out = re.sub(r"(\.\w+)$", r"_preview\1", out)
    os.makedirs(os.path.dirname(out), exist_ok=True)

    # Output frame size. Per-segment "zoom" (e.g. 1.15) punches in by cropping, centred on
    # "focus": [x, y] as fractions of the frame (default centre). Hides jump cuts.
    W, H = info.get("width"), info.get("height")
    if st.get("height"):
        W, H = int(round(W * st["height"] / H / 2) * 2), st["height"]
    if a.preview:
        W, H = int(round(W * 720 / H / 2) * 2), 720
    fps = st.get("fps")

    def vf_for(k):
        z = float(k.get("zoom", 1.0))
        f = []
        if z > 1.001:
            fx, fy = k.get("focus", [0.5, 0.5])
            f.append("crop=w=iw/%.4f:h=ih/%.4f:x=(iw-iw/%.4f)*%.4f:y=(ih-ih/%.4f)*%.4f" % (z, z, z, fx, z, fy))
        if z > 1.001 or H != info.get("height"):
            f.append("scale=%d:%d:flags=lanczos" % (W, H))
        if fps:
            f.append("fps=%s" % fps)
        return f
    vcodec = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "28"] if a.preview else
              ["-c:v", "libx264", "-preset", st.get("preset", DEFAULTS["preset"]),
               "-crf", str(st.get("crf", DEFAULTS["crf"]))])
    audio = os.path.join(ROOT, edl["audio"]) if edl.get("audio") else None
    has_audio = bool(audio) or "acodec" in info
    # keep per-segment options (zoom/focus) through the merge: only merge segments with equal zoom
    keeps = merged_keeps_opts(edl["keep"])

    tmp = tempfile.mkdtemp(prefix="ve_", dir=os.path.join(ROOT, "work"))
    try:
        listfile = os.path.join(tmp, "list.txt")
        with open(listfile, "w") as lf:
            grid = float(fps or info.get("fps") or 30)
            for n, k in enumerate(keeps):
                # Snap to the source frame grid so every piece's audio is exactly as long as its
                # video. Otherwise sub-frame slop at each join shifts the sound against the picture.
                f0, f1 = int(round(k["start"] * grid)), int(round(k["end"] * grid))
                nfr = f1 - f0
                s, d = f0 / grid, nfr / grid
                piece = os.path.join(tmp, "p%05d.mkv" % n)
                # Seek PRE seconds early and trim in the filter. Seeking straight to s on iPhone HEVC
                # (open-GOP) silently drops the first few frames after the keyframe, which made the
                # picture start up to 3 frames late against the sound.
                pre = min(2.0, s)
                # Per-piece options: "audio_src" = take this piece's sound from another file (e.g. a VO
                # pickup, times are in that file); "video": "black" = plain frames for B-roll to cover;
                # "mute" = silence (a held beat).
                a_in = os.path.join(ROOT, k["audio_src"]) if k.get("audio_src") else audio
                if k.get("video") == "black":
                    cmd = [FFMPEG, "-y", "-hide_banner", "-f", "lavfi", "-t", "%.6f" % (d + 0.5),
                           "-i", "color=c=black:s=%dx%d:r=%s" % (W, H, grid)]
                    vf = ["tpad=stop_mode=clone:stop=10", "trim=end_frame=%d" % nfr, "setpts=N/(%s*TB)" % grid]
                else:
                    # "source": per-piece video file (multi-clip edits); times are in that file
                    vsrc = os.path.join(ROOT, k["source"]) if k.get("source") else src
                    cmd = [FFMPEG, "-y", "-hide_banner", "-ss", "%.6f" % (s - pre), "-t", "%.6f" % (pre + d + 0.5), "-i", vsrc]
                    # exactly nfr frames with continuous timestamps: pad by cloning if the decoder
                    # comes up short, trim if long, then renumber. No holes for players that assume CFR.
                    vf = ["trim=start=%.6f" % pre, "setpts=PTS-STARTPTS"] + vf_for(k) + [
                          "tpad=stop_mode=clone:stop=10", "trim=end_frame=%d" % nfr, "setpts=N/(%s*TB)" % grid]
                if a_in:
                    cmd += ["-ss", "%.6f" % (s - pre), "-t", "%.6f" % (pre + d + 0.5), "-i", a_in]
                cmd += ["-map", "0:v:0"]
                if has_audio:
                    gain = ",volume=%sdB" % k["gain_db"] if k.get("gain_db") else ""
                    mute = ",volume=0" if k.get("mute") else ""
                    cmd += ["-map", "1:a:0" if a_in else "0:a:0", "-af",
                            "atrim=start=%.6f,asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st=%.4f:d=0.012,"
                            "apad,atrim=end=%.6f%s%s,aresample=48000,aformat=channel_layouts=mono" % (pre, max(0, d - 0.012), d, gain, mute),
                            "-c:a", "pcm_s16le", "-ar", "48000"]
                if vf:
                    cmd += ["-vf", ",".join(vf)]
                cmd += vcodec + ["-pix_fmt", "yuv420p", "-fps_mode", "passthrough", piece]
                run(cmd)
                lf.write("file '%s'\n" % piece)
                print("\rrendered piece %d/%d" % (n + 1, len(keeps)), end="", flush=True)
        print()
        joined = os.path.join(tmp, "joined.mkv")
        run([FFMPEG, "-y", "-hide_banner", "-f", "concat", "-safe", "0", "-i", listfile, "-c", "copy", joined])
        final = [FFMPEG, "-y", "-hide_banner", "-i", joined, "-c:v", "copy", "-fps_mode", "passthrough"]
        if has_audio:
            af = loudnorm_filter(joined, st.get("loudness", DEFAULTS["loudness"]),
                                 st.get("true_peak", DEFAULTS["true_peak"]), st.get("voice_af", ""))
            final += ["-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        final += ["-movflags", "+faststart", out]
        run(final)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    o = probe(out)
    print("wrote %s  (%.1fs, %sx%s, %.1f MB) from %d pieces" %
          (rel(out), o["duration"], o.get("width"), o.get("height"), o["size_mb"], len(keeps)))


# ----------------------------------------------------------------------- srt
def remap(t, keeps):
    """Source time -> output time, or None if t falls in a removed region."""
    acc = 0.0
    for s, e in keeps:
        if s <= t <= e:
            return acc + (t - s)
        acc += e - s
    return None


def srt_time(t):
    ms = int(round(t * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def cmd_srt(a):
    edl_path = os.path.abspath(a.edl)
    edl = json.load(open(edl_path))
    wd = os.path.dirname(edl_path)
    words = json.load(open(os.path.join(wd, "words.json")))["words"]
    keeps = merged_keeps(edl["keep"])
    fixes = edl.get("caption_fixes", {})   # {"wrong": "Right"} spelling corrections

    kept = []
    for w in words:
        mid = (w["start"] + w["end"]) / 2
        os_, oe = remap(max(w["start"], mid - 0.01), keeps), remap(min(w["end"], mid + 0.01), keeps)
        if os_ is None:
            continue
        s, e = remap(w["start"], keeps), remap(w["end"], keeps)
        text = w["w"]
        core = text.strip(".,!?;:")
        if core in fixes:
            text = text.replace(core, fixes[core])
        kept.append({"w": text, "s": s if s is not None else os_, "e": e if e is not None else oe})

    if not a.keep_fillers:
        kept = [w for w in kept if w["w"].lower().strip(".,!?") not in ("um", "uh", "umm", "uhh", "hmm", "er", "ah")]

    cues, cur = [], []
    for w in kept:
        if cur and (len(" ".join(x["w"] for x in cur + [w])) > a.max_chars or w["s"] - cur[-1]["e"] > 0.6
                    or cur[-1]["w"][-1:] in ".?!"):
            cues.append(cur)
            cur = []
        cur.append(w)
    if cur:
        cues.append(cur)

    out = os.path.join(ROOT, a.output or re.sub(r"\.\w+$", ".srt", edl["output"]))
    with open(out, "w") as f:
        for n, c in enumerate(cues, 1):
            text = " ".join(x["w"] for x in c)
            if a.strip_punct:
                text = re.sub(r"[.,](?=\s|$)", "", text)
            if a.upper:
                text = text.upper()
            end = max(c[-1]["e"], c[0]["s"] + 0.3)
            if n < len(cues):
                end = min(end + 0.15, cues[n][0]["s"])
            f.write("%d\n%s --> %s\n%s\n\n" % (n, srt_time(c[0]["s"]), srt_time(end), text))
    print("wrote %s (%d captions)" % (rel(out), len(cues)))


def cmd_burn(a):
    video, srt = os.path.abspath(a.video), os.path.abspath(a.srt)
    out = os.path.abspath(a.output) if a.output else re.sub(r"(\.\w+)$", r"_captions\1", video)
    style = ("FontName=%s,FontSize=%d,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             "BorderStyle=1,Outline=3,Shadow=0,Bold=1,Alignment=2,MarginV=%d" % (a.font, a.size, a.margin))
    esc = srt.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    run([FFMPEG, "-y", "-hide_banner", "-i", video, "-vf", "subtitles='%s':force_style='%s'" % (esc, style),
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "copy", "-movflags", "+faststart", out])
    print("wrote", rel(out))


def cmd_music(a):
    video, music = os.path.abspath(a.video), os.path.abspath(a.music)
    out = os.path.abspath(a.output) if a.output else re.sub(r"(\.\w+)$", r"_music\1", video)
    dur = probe(video)["duration"]
    fc = ("[1:a]aloop=loop=-1:size=2e9,atrim=0:%.3f,volume=%sdB,afade=t=out:st=%.3f:d=2[m];"
          "[0:a]asplit=2[v][sc];"
          "[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];"
          "[v][duck]amix=inputs=2:duration=first:normalize=0[mix]" % (dur, a.db, max(0, dur - 2)))
    tmp = out + ".tmp.mkv"
    run([FFMPEG, "-y", "-hide_banner", "-i", video, "-i", music, "-filter_complex", fc,
         "-map", "0:v", "-map", "[mix]", "-c:v", "copy", "-c:a", "pcm_s16le", tmp])
    af = loudnorm_filter(tmp, DEFAULTS["loudness"], DEFAULTS["true_peak"])
    run([FFMPEG, "-y", "-hide_banner", "-i", tmp, "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", out])
    os.remove(tmp)
    print("wrote", rel(out))


def cmd_loudnorm(a):
    video = os.path.abspath(a.video)
    out = os.path.abspath(a.output) if a.output else re.sub(r"(\.\w+)$", r"_norm\1", video)
    af = loudnorm_filter(video, a.target, DEFAULTS["true_peak"])
    run([FFMPEG, "-y", "-hide_banner", "-i", video, "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", out])
    print("wrote", rel(out))


# ------------------------------------------------------------------ timeline
def cmd_timeline(a):
    """CMX3600 EDL so the cut can be finished in DaVinci Resolve / Premiere."""
    edl = json.load(open(os.path.abspath(a.edl)))
    src = os.path.join(ROOT, edl["source"])
    fps = a.fps or probe(src).get("fps") or 30
    fr = int(round(fps))

    def tc(t):
        f = int(round(t * fps))
        return "%02d:%02d:%02d:%02d" % (f // (fr * 3600), f // (fr * 60) % 60, f // fr % 60, f % fr)

    reel = os.path.splitext(os.path.basename(src))[0][:8].upper().replace(" ", "_") or "AX"
    lines = ["TITLE: %s" % os.path.splitext(os.path.basename(edl["output"]))[0], "FCM: NON-DROP FRAME", ""]
    rec = 0.0
    for n, (s, e) in enumerate(merged_keeps(edl["keep"]), 1):
        d = e - s
        lines.append("%03d  %-8s AA/V  C        %s %s %s %s" % (n, reel, tc(s), tc(e), tc(rec), tc(rec + d)))
        lines.append("* FROM CLIP NAME: %s" % os.path.basename(src))
        lines.append("")
        rec += d
    out = os.path.join(ROOT, re.sub(r"\.\w+$", ".edl", edl["output"]))
    open(out, "w").write("\n".join(lines))
    print("wrote %s (%d events @ %s fps). In Resolve: File > Import > Timeline, then relink to %s" %
          (rel(out), n, fps, edl["source"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("probe"); p.add_argument("source")
    p.set_defaults(fn=lambda a: print(json.dumps(probe(os.path.abspath(a.source)), indent=1)))

    p = sp.add_parser("transcribe"); p.add_argument("source")
    p.add_argument("--lang", default="en", help="language code, or 'auto'")
    p.add_argument("--audio", help="separate synced mic track to transcribe (see sync_audio.py)")
    p.add_argument("--name", help="work folder name (default: source file name)")
    p.add_argument("--silence-db", type=float, default=DEFAULTS["silence_db"])
    p.set_defaults(fn=cmd_transcribe)

    p = sp.add_parser("autocut"); p.add_argument("workdir")
    p.add_argument("--max-pause", type=float); p.add_argument("--keep-pause", type=float)
    p.set_defaults(fn=cmd_autocut)

    p = sp.add_parser("render"); p.add_argument("edl")
    p.add_argument("--preview", action="store_true", help="fast 720p draft")
    p.add_argument("--output")
    p.set_defaults(fn=cmd_render)

    p = sp.add_parser("srt"); p.add_argument("edl")
    p.add_argument("--max-chars", type=int, default=32)
    p.add_argument("--keep-fillers", action="store_true", help="keep um/uh in captions")
    p.add_argument("--upper", action="store_true"); p.add_argument("--strip-punct", action="store_true")
    p.add_argument("--output")
    p.set_defaults(fn=cmd_srt)

    p = sp.add_parser("burn"); p.add_argument("video"); p.add_argument("srt")
    p.add_argument("--font", default="Helvetica Neue"); p.add_argument("--size", type=int, default=16)
    p.add_argument("--margin", type=int, default=60); p.add_argument("--output")
    p.set_defaults(fn=cmd_burn)

    p = sp.add_parser("music"); p.add_argument("video"); p.add_argument("music")
    p.add_argument("--db", type=float, default=-18, help="music level before ducking")
    p.add_argument("--output")
    p.set_defaults(fn=cmd_music)

    p = sp.add_parser("loudnorm"); p.add_argument("video")
    p.add_argument("--target", type=float, default=DEFAULTS["loudness"]); p.add_argument("--output")
    p.set_defaults(fn=cmd_loudnorm)

    p = sp.add_parser("timeline"); p.add_argument("edl"); p.add_argument("--fps", type=float)
    p.set_defaults(fn=cmd_timeline)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
