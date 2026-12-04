# Builds work/terror/timeline.json: captions + motion graphics + news photos + sound design.
# Every time is anchored to a spoken phrase in the cut (work/terror_cut/words.json), so the
# graphics follow the edit automatically when takes change. Layouts are centre-anchored (cy).
import json
import os
import re

CW = json.load(open("work/terror_cut/words.json"))
W, DUR = CW["words"], round(CW["meta"]["duration"], 3)
PHOTOS = json.load(open("work/terror/photos.json")) if os.path.exists("work/terror/photos.json") else {}
norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower())
NW = [norm(w["w"]) for w in W]


def at(phrase, nth=0, end=False):
    p = [norm(x) for x in phrase.split()]
    hits = [i for i in range(len(NW) - len(p) + 1) if NW[i:i + len(p)] == p]
    if len(hits) <= nth:
        raise SystemExit("phrase not found in cut: %r" % phrase)
    i = hits[nth]
    return round(W[i + len(p) - 1]["end"] if end else W[i]["start"], 3)


# ---------------------------------------------------------------- captions
FIX = {"zabbar": "Żabbar", "zabar": "Żabbar", "matarday's": "Mater Dei's", "spitheri": "Spiteri", "center": "centre",
       "traveling": "travelling", "counterterrorism": "counter-terrorism", "november": "November",
       "sidestreet": "SideStreet"}
words, i = [], 0
while i < len(W):
    w = dict(W[i])
    core = re.sub(r"[.,?!]+$", "", w["w"])
    punct = w["w"][len(core):]
    if core.lower() == "side" and i + 1 < len(W) and W[i + 1]["w"].lower().startswith("street"):
        punct, core = W[i + 1]["w"][6:], "SideStreet"
        i += 1
    core = FIX.get(core.lower(), core)
    if re.fullmatch(r"(?i)s?p[a-z]*t[a-z]*eri", core):     # Whisper spells the name a new way each time
        core = "Spiteri"
    if words and words[-1]["w"][-1:] in ".?!" and core[:1].islower():
        core = core[0].upper() + core[1:]
    w["w"] = core + punct
    words.append(w)
    i += 1
words[-1]["w"] = words[-1]["w"].rstrip(".,!") + "."
groups, cur = [], []
for j, w in enumerate(words):
    cur.append(w)
    nxt = words[j + 1] if j + 1 < len(words) else None
    if (nxt is None or len(cur) >= 3 or w["w"][-1:] in ".,?!" or len(" ".join(x["w"] for x in cur + [nxt])) > 20
            or nxt["start"] - w["end"] > 0.5):
        groups.append(cur)
        cur = []
G = []
for k, g in enumerate(groups):
    nxt = groups[k + 1][0]["start"] if k + 1 < len(groups) else DUR
    G.append({"t0": round(g[0]["start"], 3), "t1": round(min(nxt, g[-1]["end"] + 0.35), 3),
              "words": [{"w": x["w"], "t": round(x["start"], 3)} for x in g]})

# ---------------------------------------------------------------- anchors
a = {
    "terror": at("ISIS terror plot"), "q_end": at("in Malta", end=True),
    "eight": at("Eight people"), "one": at("and one is"),
    "but": at("But what the court"), "specific": at("more specific", end=True),
    "a21": at("A 21-year-old"), "years": at("in years", end=True),
    "name": at("His name is"), "may": at("In May"), "maltese": at("a Maltese man"), "syria": at("to Syria"),
    "poi": at("then became a person") - 0.45, "oct": at("On the 27th"), "arrested": at("was arrested"),
    "others1": at("several others", end=True), "sowhat": at("So what is he"), "four": at("Four things"),
    "c1": at("Recruiting or"), "c2": at("giving or receiving"), "c3": at("traveling for"), "c4": at("and making or"),
    "none": at("None of those"), "pleaded": at("He pleaded not"), "bail": at("ask for bail", end=True),
    "then": at("Then last week"), "bigger": at("got bigger", end=True),
    "police": at("The police testified"), "notebooks": at("notebooks"), "recruit": at("recruitment tactics"),
    "youtube": at("the YouTube history"), "court": at("The court also heard"), "seven": at("seven other"),
    "named": at("They have not named"), "named_end": at("who they are", end=True),
    "untested": at("hasn't been tested"), "innocent": at("he's presumed"), "guilty": at("found guilty", end=True),
    "updated": at("keep you updated", end=True),
    "case": at("The case continues"), "follow": at("Follow"), "ss_end": at("Follow Sidestreet", end=True),
}
edl = json.load(open("work/terror/edl.json"))
t, pos = 0.0, {}
for k in edl["keep"]:
    d = (round(k["end"] * 30) - round(k["start"] * 30)) / 30
    pos.setdefault(k["id"], [t, t + d]); pos[k["id"]][1] = t + d
    t += d
L, BLUR, BLACK, SFX = [], [], [], []
add = L.append
sfx = lambda t, kind, **kw: SFX.append(dict({"t": round(t, 3), "kind": kind}, **kw))
CY = 860          # visual centre for cards/photos (captions sit lower, at 1330)


def photo(key, t0, t1, cy=CY, **kw):
    p = PHOTOS.get(key)
    if not p:
        return False
    add(dict({"type": "photo", "t0": t0, "t1": t1, "cy": cy, "src": p["file"], "credit": p["credit"], "tag": p.get("tag"),
              "ar": p.get("ar", 0.66), "pos": p.get("pos", "50% 50%"), "w": p.get("w", 860),
              "blurRects": p.get("blurRects", []), "origin": p.get("origin", "50% 40%")}, **kw))
    sfx(t0 + 0.1, "whoosh", gain=0.7)
    return True


# 1. HOOK: "Is there an ISIS terror plot in Malta?" over the real international posts
intl = [k for k in ("intl1", "intl2", "intl3") if k in PHOTOS]
hook_end = a["eight"] - 0.05
sfx(0.0, "boom", gain=0.7)
if intl:
    add({"type": "kicker", "t0": a["terror"] - 0.1, "t1": hook_end, "cy": 300, "text": "How it was posted abroad"})
    step = min(0.45, (a["q_end"] - a["terror"]) / max(1, len(intl)))
    for n, key in enumerate(intl):
        photo(key, a["terror"] + n * step, hook_end, cy=(CY - 150, CY + 170, CY)[n], rot=(-3, 2.5, -1.5)[n], dx=(-40, 70, 0)[n])
else:
    add({"type": "quote", "t0": a["terror"], "t1": hook_end, "cy": CY, "tagText": "International accounts",
         "text": "“ISIS terror plot”", "size": 68, "w": 900, "rot": 1.5})
    sfx(a["terror"], "whoosh", gain=0.7)
BLUR.append((a["terror"] - 0.15, hook_end + 0.05))
# "Eight people have been arrested and one is facing terrorism charges."
sfx(a["eight"] - 0.02, "riser", dur=1.2, gain=0.45)
sfx(a["eight"] - 0.12, "boom")
add({"type": "bignum", "t0": a["eight"], "t1": a["but"] - 0.05, "cy": CY, "kicker": "In the same investigation",
     "num": "8", "word": "arrested", "sub": "1 charged with terrorism offences", "subT": a["one"]})
sfx(a["one"], "pop")
BLUR.append((a["eight"] - 0.05, a["but"]))
# "But what the court heard is much more specific."
add({"type": "quote", "t0": a["but"], "t1": a["specific"] + 0.3, "cy": CY, "tagText": "What the court heard",
     "text": "“ISIS terror plot”", "size": 68, "w": 900, "strikeT": a["but"] + 0.35,
     "stamp": "More specific", "stampT": a["specific"] - 0.45, "rot": 1.5})
sfx(a["but"], "whoosh", gain=0.6); sfx(a["but"] + 0.35, "swipe"); sfx(a["specific"] - 0.45, "stamp")
BLUR.append((a["but"] - 0.05, a["specific"] + 0.35))

# 2. Who he is
add({"type": "sticky", "t0": a["a21"] + 0.3, "t1": a["years"] + 0.2, "cy": 1040, "kicker": "21 · from Żabbar",
     "text": "Front desk,", "it": "Mater Dei emergency department", "rot": -2.5})
sfx(a["a21"] + 0.3, "whoosh", gain=0.6)
m0 = pos["may"][0]; s7 = pos["seven"][0]
# photo and blur leave together, exactly on the cut back to the speaker (no stacked fades)
if photo("accused", a["name"], m0, cy=CY, rot=-1.5, hard=True):
    BLUR.append((a["name"] - 0.05, m0))
else:
    add({"type": "tag", "t0": a["name"], "t1": m0, "y": 1080, "text": "Daniel Spiteri", "sub": "21 · Żabbar"})

# 3. "In May, police counter-terrorism got a tip..." on camera, then the flight map from "about a Maltese man"
map0 = at("about a Maltese") - 0.04
add({"type": "tag", "t0": a["may"] + 0.15, "t1": map0, "y": 1080, "text": "May 2026", "sub": "Tip-off to counter-terror police", "rot": -2, "hard": True})
sfx(a["may"] + 0.15, "pop")
d0, d1 = a["maltese"] + 0.25, a["syria"] + 0.45
FULL_MAP = {"type": "flightmap", "t0": map0, "t1": pos["poi"][0], "cy": 1060, "d0": d0, "d1": d1,
            "from": {"name": "MALTA", "lat": 35.9, "lon": 14.5}, "to": {"name": "SYRIA", "lat": 33.5, "lon": 36.3},
            "distance": "≈ 2,000 KM", "zoomIn": 1.7, "zoomOut": 0.74,
            "cities": [["ROME", 41.9, 12.5], ["TUNIS", 36.8, 10.2], ["TRIPOLI", 32.9, 13.2], ["ATHENS", 38.0, 23.7],
                       ["ISTANBUL", 41.0, 29.0], ["CAIRO", 30.0, 31.2], ["NICOSIA", 35.2, 33.4], ["BEIRUT", 33.9, 35.5]]}
sfx(map0, "boom", gain=0.6); sfx(map0, "drone", t1=pos["poi"][0])
add({"type": "sticky", "t0": a["maltese"], "t1": pos["poi"][0], "cy": 360, "kicker": "to counter-terrorism police",
     "text": "A Maltese man,", "it": "allegedly travelling to Syria", "rot": -2, "hard": True})
sfx(a["maltese"], "whoosh", gain=0.5)
sfx(d0, "flyby", dur=d1 - d0 + 0.3, gain=0.8); sfx(d1, "pop"); sfx(d1 + 0.15, "whoosh", gain=0.5)
add({"type": "tag", "t0": pos["poi"][0] + 0.3, "t1": pos["arrest"][0], "y": 1080, "text": "Person of interest", "rot": 2})
sfx(pos["poi"][0] + 0.3, "pop")

# 4. Timeline
add({"type": "timeline", "t0": a["oct"], "t1": a["sowhat"] - 0.1, "cy": CY, "kicker": "The timeline",
     "items": [{"t": a["oct"] + 0.05, "date": "May", "label": "Tip-off"},
               {"t": a["oct"] + 0.4, "date": "23 Oct", "label": "Search warrant"},
               {"t": a["oct"] + 0.9, "date": "27 Oct", "label": "Arrest", "hiT": a["arrested"]},
               {"t": a["others1"] - 0.6, "date": "30 Oct", "label": "In court", "hiT": a["others1"] - 0.6}]})
sfx(a["oct"] + 0.1, "whoosh", gain=0.6)
for t in (a["oct"] + 0.05, a["oct"] + 0.4, a["oct"] + 0.9, a["others1"] - 0.6):
    sfx(t, "tick")
sfx(a["arrested"], "hit", gain=0.6)
BLUR.append((a["oct"] - 0.05, a["sowhat"] - 0.05))
sfx(a["sowhat"], "swell", dur=0.9)

# 5. The charges (black scene)
f0 = pos["four"][0]
BLACK.append((f0, pos["none"][0]))
sfx(f0, "riser", dur=1.1, gain=0.45); sfx(f0 + 0.02, "boom", gain=0.8)
sfx(f0, "drone", t1=pos["none"][0])
add({"type": "bignum", "t0": f0 + 0.04, "t1": pos["none"][0], "y": 330, "num": "4", "word": "charges"})
items = [{"t": a["c1"], "text": "Recruiting or encouraging someone to engage in terrorism"},
         {"t": a["c2"], "text": "Giving or receiving training for terrorist activity"},
         {"t": a["c3"], "text": "Travelling for terrorism-related purposes"},
         {"t": a["c4"], "text": "Making or distributing material meant to encourage it"}]
add({"type": "list", "t0": a["four"] + 0.6, "t1": pos["none"][0], "y": 660, "tagText": "What he's charged with", "rot": -1, "items": items})
sfx(a["four"] + 0.7, "whoosh", gain=0.6)
for it in items:
    sfx(it["t"], "type", n=7)

# 6. Plea: law courts photo covers his look-down on "None of those..."
if photo("court", pos["none"][0] - 0.02, a["bail"] + 0.2, cy=CY - 60, rot=-1.5):
    BLUR.append((pos["none"][0] - 0.05, a["bail"] + 0.25))
add({"type": "tag", "t0": a["pleaded"], "t1": a["bail"] + 0.2, "y": 1180 if PHOTOS.get("court") else 1080,
     "text": "Pleaded not guilty", "sub": "No bail requested", "rot": -2})
sfx(a["pleaded"], "pop")
sfx(a["then"], "swell", dur=0.9)
add({"type": "tag", "t0": a["then"], "t1": a["police"] - 0.08, "y": 1080, "text": "10 November", "sub": "Court sitting", "rot": 2})
sfx(a["then"], "pop"); sfx(a["bigger"] - 0.1, "hit", gain=0.8)

# 7. Court heard: photo of the sitting, then evidence cards
photo("sitting", a["police"], a["notebooks"] - 0.1, cy=CY, rot=1.2)
add({"type": "kicker", "t0": a["police"], "t1": s7, "cy": 300, "text": "Police testified · the court heard"})
cards = [{"t": a["notebooks"], "tag": "Allegedly found", "text": "Notebooks with alleged bomb-making instructions", "size": 46, "rot": 1.5},
         {"t": a["recruit"], "tag": "Allegedly found", "text": "Recruitment tactics", "size": 46, "w": 640, "rot": -1.5},
         {"t": a["youtube"], "tag": "YouTube history", "text": "Content frequently linked to ISIS recruitment", "size": 46, "rot": 1}]
add({"type": "cards", "t0": a["notebooks"], "t1": s7, "cy": CY, "items": cards})
for c in cards:
    sfx(c["t"], "whoosh", gain=0.5); sfx(c["t"] + 0.1, "type", n=5)
BLUR.append((a["police"] - 0.05, a["named_end"] + 0.3))
s7 = pos["seven"][0]
sfx(s7, "riser", dur=1.0, gain=0.4)
add({"type": "bignum", "t0": s7 + 0.04, "t1": a["named_end"] + 0.3, "cy": CY, "kicker": "The court also heard",
     "num": "7", "word": "others", "sub": "arrested · not named by police", "subT": a["named"]})
sfx(s7 + 0.02, "boom", gain=0.75); sfx(a["named"], "pop")

# 8. VO pickup ("Remember... presumed innocent... 26 November") over full-screen B-roll, then back to camera
vo0, vo1 = pos["vo"]
FULL = []
FULL.append({"type": "fullphoto", "t0": vo0, "t1": a["innocent"] - 0.05, "src": "RAW/photos/03_maltatoday_spiteri_cover.png",
             "pos": "22% 50%", "credit": "Photo: MaltaToday", "k0": [1.05, 0, 0], "k1": [1.16, 20, -30]})
FULL.append({"type": "fullphoto", "t0": a["innocent"] - 0.05, "t1": a["case"] - 0.05, "src": "RAW/photos/02_newsbook_law_courts.jpg",
             "pos": "66% 50%", "credit": "Photo: Miguela Xuereb / Newsbook", "k0": [1.12, 30, 0], "k1": [1.04, -30, 0]})
FULL.append({"type": "fullphoto", "t0": a["case"] - 0.05, "t1": vo1, "src": "RAW/photos/07_independent_law_courts_columns.jpg",
             "pos": "50% 50%", "credit": "Photo: The Malta Independent", "filter": "blur(3px) brightness(0.62)",
             "k0": [1.06, 0, 20], "k1": [1.15, 0, -20]})
sfx(vo0, "whoosh", gain=0.6); sfx(a["innocent"] - 0.05, "whoosh", gain=0.5); sfx(a["case"] - 0.05, "whoosh", gain=0.5)
add({"type": "tag", "t0": a["untested"], "t1": a["innocent"] - 0.05, "y": 1080, "text": "Untested evidence", "sub": "Police testimony", "rot": -2})
add({"type": "tag", "t0": a["innocent"], "t1": a["guilty"] + 0.4, "y": 1080, "text": "Presumed innocent", "sub": "Until proven guilty", "rot": 2})
sfx(a["untested"], "pop"); sfx(a["innocent"], "pop")
add({"type": "bignum", "t0": a["case"] + 0.1, "t1": vo1, "cy": CY, "kicker": "Next sitting", "num": "26", "word": "November"})
sfx(a["case"] + 0.1, "hit", gain=0.7)
# back on camera for "Follow SideStreet, so we'll keep you updated." End card only after the last word.
TAIL = 0.0   # the hold is now part of the cut (silent black 'tail' piece)
end_t = a["updated"] + 0.15
sfx(end_t, "boom", gain=0.6)
add({"type": "image", "t0": end_t, "t1": DUR, "src": "assets/endcard.png"})

# graphics that end exactly on a black-scene cut leave with the cut (no fade over the next shot)
ends = [b1 for _, b1 in BLACK]
for c in L:
    if c.get("t1") is not None and any(abs(c["t1"] - e) < 0.02 for e in ends):
        c["hard"] = True
FULL.insert(0, FULL_MAP)
for f in reversed(FULL):
    L.insert(0, f)
for b0, b1 in BLACK:
    L.insert(0, {"type": "black", "t0": b0, "t1": b1})
cap_y = [[map0, pos["poi"][0], 1480]] + [[b0, b1, 1480] for b0, b1 in BLACK] + [[a["notebooks"], a["court"], 1480], [a["case"] - 0.05, vo1, 1480]]
L.append({"type": "captions", "y": 1330, "yAt": cap_y, "groups": [g for g in G if g["t0"] < end_t]})

BLUR.sort()
mb = []
for b0, b1 in BLUR:
    if mb and b0 <= mb[-1][1] + 0.05:
        mb[-1][1] = max(mb[-1][1], b1)
    else:
        mb.append([round(b0, 3), round(b1, 3)])
json.dump({"fps": 30, "duration": round(DUR + TAIL, 3), "tail": TAIL, "blur": mb, "black": BLACK, "sfx": SFX, "sfx_gain": 0.6, "layers": L},
          open("work/terror/timeline.json", "w"), indent=1)
print(len(L), "layers,", len(G), "caption groups,", len(SFX), "sfx; photos:", [c["src"].split("/")[-1] for c in L if c["type"] == "photo"])
