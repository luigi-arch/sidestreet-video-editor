# Builds work/terror/edl.json from the chosen takes (script order, last good take of each line).
# Boundaries come from the audio's 10 ms energy envelope, not Whisper word times:
#   onsets at -45 dB (skipping breath/lip-smack fragments), endings at -52 dB so soft final
#   consonants ("purposes", "things") are kept. Internal pauses are compressed.
import csv
import json

import numpy as np

ENV = {"mic": np.load("work/terror/env_db.npy"), "vo": np.load("work/vo_env_db.npy")}
ON_DB, OFF_DB, PRE, POST = -45.0, -52.0, 0.07, 0.14
pitch = {int(x['file'][:5]): float(x['pitch']) for x in csv.DictReader(open('work/terror/gaze.csv'))
         if x['pitch'] not in ('', 'nan')}
down = lambda t: pitch.get(int(round(t * 10)), 0) >= 20


def active(db, thr):
    return np.convolve((db > thr).astype(int), np.ones(4, int), mode="same") >= 3


def runs(mask, a, b):
    """[(start, end)] of active runs inside index range [a, b)."""
    out, i0 = [], None
    a, b = max(0, a), min(b, len(mask))
    for i in range(a, b):
        if mask[i] and i0 is None:
            i0 = i
        elif not mask[i] and i0 is not None:
            out.append((i0, i)); i0 = None
    if i0 is not None:
        out.append((i0, b))
    return out


def onset(db, hint):
    """First real speech after hint-0.4: skip runs < 0.25 s that are followed by >= 0.12 s of quiet."""
    m = active(db, ON_DB)
    rs = runs(m, int((hint - 0.4) * 100), int((hint + 1.3) * 100))
    for k, (a, b) in enumerate(rs):
        nxt = rs[k + 1][0] if k + 1 < len(rs) else None
        if (b - a) < 25 and nxt is not None and nxt - b >= 12:
            continue                      # breath / lip smack before the word
        return a / 100
    return hint


def offset(db, hint):
    m = active(db, OFF_DB)
    rs = runs(m, int((hint - 1.3) * 100), int((hint + 0.4) * 100))
    for k in range(len(rs) - 1, -1, -1):
        a, b = rs[k]
        prv = rs[k - 1][1] if k else None
        if (b - a) < 25 and prv is not None and a - prv >= 15:
            continue                      # trailing breath after the last word
        return b / 100
    return hint


def gaps(db, s, e, min_gap=0.32):
    m = active(db, ON_DB)
    rs = runs(m, int(s * 100), int(e * 100))
    return [(rs[i][1] / 100, rs[i + 1][0] / 100) for i in range(len(rs) - 1) if (rs[i + 1][0] - rs[i][1]) / 100 >= min_gap]


T = [  # id, approx start, approx end, zoom, options
    ("q",       495.55, 497.85, 1.0, {"end": 497.90}),     # Is there an ISIS terror plot in Malta? (alternate hook)
    ("eight",   498.00, 501.40, 1.2, {"start": 498.00}),   # Eight people have been arrested and one is facing terrorism charges.
    ("more",    504.25, 506.90, 1.4, {}),                  # But what the court heard is much more specific.
    ("hook1",    67.58,  76.14, 1.0, {}),                  # A 21-year-old from Żabbar ... biggest terrorism case in years.
    ("name",    119.54, 121.56, 1.2, {}),
    ("may",     158.20, 166.05, 1.0, {}),                  # on camera, then the flight-map scene
    ("poi",     170.16, 173.07, 1.2, {}),
    ("arrest",  179.99, 186.69, 1.0, {}),
    ("rehook1", 192.96, 194.67, 1.4, {}),
    ("four",    198.10, 199.10, 1.2, {"beat": 0.30}),      # "Four things" after a beat for the hit
    ("c1",      201.80, 205.09, 1.0, {}),
    ("c2",      225.02, 228.61, 1.0, {}),
    ("c3",      231.34, 233.82, 1.0, {}),
    ("c4",      243.95, 247.35, 1.0, {}),
    ("none",    263.98, 268.46, 1.2, {}),
    ("rehook2", 280.19, 282.56, 1.4, {}),
    ("pol",     381.85, 389.09, 1.0, {}),
    ("rec",     390.71, 392.45, 1.0, {}),
    ("yt",      402.35, 406.94, 1.0, {}),
    ("seven",   418.99, 424.75, 1.2, {"beat": 0.25}),      # ...seven other people... They have not named who they are.
    # VO pickup replaces "Now remember ... proved innocent ... 26th November" (covered by full-screen B-roll)
    ("vo",       62.95,  70.50, 1.0, {"src": "vo", "audio_src": "RAW/VO FIX.wav", "video": "black", "end_max": 70.55}),
    ("cta",     442.82, 445.40, 1.4, {}),                  # Follow SideStreet, so we'll keep you updated.
]
FOCUS = {1.0: [0.5, 0.5], 1.2: [0.74, 0.12], 1.4: [0.64, 0.06]}
keep, report = [], []
for tid, s, e, z, fix in T:
    db = ENV[fix.get("src", "mic")]
    on = onset(db, s)
    s2 = fix.get("start", on - PRE - fix.get("beat", 0.0))
    e2 = min(fix.get("end", offset(db, e) + POST), fix.get("end_max", 1e9))
    if fix.get("src") != "vo":
        for _ in range(3):   # don't linger on a look-down after the last word
            if down(e2 - 0.05) and e2 - 0.05 > offset(db, e) + 0.08 and "end" not in fix:
                e2 -= 0.05
    pts = [s2]
    for a, b in gaps(db, max(s2, on) + 0.05, e2 - 0.1):
        pts += [a + 0.12, b - 0.07]          # keep ~0.19 s of air in internal pauses
    pts.append(e2)
    for i in range(0, len(pts), 2):
        k = {"id": tid, "start": round(pts[i], 3), "end": round(pts[i + 1], 3), "zoom": z, "focus": FOCUS[z]}
        for opt in ("audio_src", "video"):
            if opt in fix:
                k[opt] = fix[opt]
        keep.append(k)
    report.append("%-8s %7.2f-%7.2f  (onset %7.2f)  pieces %d" % (tid, s2, e2, on, len(pts) // 2))
# 1.3 s silent hold at the very end; the SideStreet end card covers it
keep.append({"id": "tail", "start": 10.0, "end": 11.3, "zoom": 1.0, "focus": FOCUS[1.0], "video": "black", "mute": True})
edl = {"source": "RAW/TERRO VIDEO .mp4", "audio": "work/terror/synced.wav",
       "output": "exports/terror_aroll.mp4",
       "settings": {"loudness": -14, "height": 1920, "fps": 30, "crf": 18,
                    "voice_af": "highpass=f=80,acompressor=threshold=-21dB:ratio=3:attack=5:release=120:makeup=2"},
       "keep": keep}
json.dump(edl, open("work/terror/edl.json", "w"), indent=1)
print("\n".join(report))
print(len(keep), "pieces, total %.1fs" % sum(k["end"] - k["start"] for k in keep))
short = [(k["id"], round(k["end"] - k["start"], 2)) for k in keep if k["end"] - k["start"] < 0.3]
print("pieces under 0.3s:", short or "none")
