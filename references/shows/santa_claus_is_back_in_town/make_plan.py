"""Writes plan.json for 'Santa Claus Is Back In Town' (v2). Run from this folder."""
import json
from pathlib import Path

HERE = Path(__file__).parent
AN = json.loads((HERE / "song.analysis.json").read_text())
END = 149.18
WW = "warm white"
K = "black"

# house geometry (preview x) for whole-house moves
X0, X1 = -0.80, 0.78
SPAN = X1 - X0
LINE_X = {"House L": (-0.80, -0.32), "House R": (-0.31, 0.78)}
POINT_X = {"House 4": -0.77, "House 3": -0.40, "House 2": -0.09, "House 1": 0.25,
           "Window 1": -0.58, "Window 2": 0.08,
           "Snowflake 2": -0.60, "Snowflake 1": -0.39, "Snowflake 5": -0.18, "Snowflake 3": 0.04, "Snowflake 4": 0.30,
           "S-tree 1": 0.20, "S-tree 2": 0.44}
FLASH_ROW = {"House 1": "Effects 02", "House 2": "Effects 02", "House 3": "Effects 02", "House 4": "Effects 02",
             "Window 1": "Effects 02", "Window 2": "Effects 02", "S-tree 1": "Effects 02", "S-tree 2": "Effects 02",
             **{f"Snowflake {i}": "Effects 08" for i in range(1, 6)}}

def sway(colors, every="beat", level=100, ramp=None, start=None, end=None):
    """Train tracks that slide one group-period right, then back left, every step: the house sways.
    House L is wired left->right, House R right->left, verticals top->bottom."""
    c = {"targets": ["House L", "House R"], "preset": "bars", "colors": colors, "rhythm": "pulse", "every": every,
         "length": 1.0, "row": "Effects 01", "intensity": level,
         "options_cycle": {"House L": ["right,10,False,False,1,0", "left,10,False,False,1,0"],
                           "House R": ["left,10,False,False,1,0", "right,10,False,False,1,0"]}}
    v = {"targets": "verticals", "preset": "bars", "colors": colors, "rhythm": "pulse", "every": every,
         "length": 1.0, "row": "Effects 01", "intensity": level,
         "options_cycle": ["right,5,False,False,2,0", "left,5,False,False,2,0"]}
    out = [c, v]
    for x in out:
        if ramp: x["ramp"] = ramp; x.pop("intensity")
        if start is not None: x["start"] = start
        if end is not None: x["end"] = end
    return out

def sweep(t0, way="lr", dur=0.6, color=WW, extras=True):
    """One warm-white flash travelling across the whole display, left to right (or back)."""
    cues = []
    def f_of(x):
        f = (x - X0) / SPAN
        return f if way == "lr" else 1 - f
    for name, (xa, xb) in LINE_X.items():
        fa, fb = sorted((f_of(xa), f_of(xb)))
        a, b = t0 + fa * dur, t0 + fb * dur
        wired_lr = name == "House L"
        phys_lr = way == "lr"
        if wired_lr == phys_lr:   # band runs from pixel 1 toward the last pixel
            opts, pal = "right,1,False,False,8,0", [color, K, K, K, K]
        else:
            opts, pal = "left,1,False,False,8,0", [K, K, K, K, color]
        cues.append({"targets": name, "preset": "bars", "options": opts, "colors": pal, "row": "Effects 02",
                     "start": round(a, 2), "end": round(max(b, a + 0.12), 2), "on_overlap": "replace"})
    if extras:
        for name, x in POINT_X.items():
            a = t0 + f_of(x) * dur
            cues.append({"targets": name, "preset": "wash", "type": "pulse", "colors": [color], "intensity": [100, 0],
                         "row": FLASH_ROW[name], "start": round(a, 2), "end": round(a + 0.35, 2), "on_overlap": "replace"})
    return cues

def burst(t0, dur=0.55, color=WW):
    """A flash that starts at both roof peaks and spreads out; the verticals drop as it reaches them."""
    cues = [{"targets": ["House L", "House R"], "preset": "bars", "options": "H_expand,1,False,False,8,0",
             "colors": [color, K, K, K, K], "row": "Effects 02", "start": t0, "end": round(t0 + dur, 2), "on_overlap": "replace"}]
    cues.append({"targets": "verticals", "preset": "bars", "options": "right,1,False,False,8,0", "colors": [color, K, K, K, K],
                 "row": "Effects 02", "start": round(t0 + dur * 0.45, 2), "end": round(t0 + dur * 0.45 + 0.4, 2), "on_overlap": "replace"})
    cues.append({"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": [color], "intensity": [100, 0],
                 "row": "Effects 02", "start": round(t0 + dur * 0.3, 2), "end": round(t0 + dur * 0.3 + 0.4, 2), "on_overlap": "replace"})
    return cues

def all_at_once(t0, dur=0.8, fade_to=0):
    """The whole outline and everything with it, flashing together (only the three biggest moments)."""
    return [
        {"targets": ["House L", "House R"], "preset": "wash", "colors": [WW], "intensity": [100, fade_to], "row": "Effects 03",
         "start": t0, "end": round(t0 + dur, 2), "on_overlap": "replace"},
        {"targets": ["verticals", "Window 1", "Window 2", "S-tree 1", "S-tree 2"], "preset": "wash", "colors": [WW],
         "intensity": [100, fade_to], "rows_by_target": FLASH_ROW, "start": t0, "end": round(t0 + dur, 2), "on_overlap": "replace"},
        {"targets": "flakes", "preset": "wash", "colors": [WW], "intensity": [100, fade_to], "row": "Effects 08",
         "start": t0, "end": round(t0 + dur, 2), "on_overlap": "replace"},
        {"targets": ["strand_tree", "bushes", "floods"], "type": "fade", "from": 100, "to": fade_to,
         "start": t0, "end": round(t0 + dur, 2), "on_overlap": "replace"},
    ]

ARMS = ["Arm 1", "Arm 2", "Arm 3", "Arm 4", "Arm 5", "Arm 6"]
PROP = [["Arm 1", "Arm 4"], ["Arm 2", "Arm 5"], ["Arm 3", "Arm 6"]]
STAR = [["Arm 1", "Arm 3", "Arm 5"], ["Arm 2", "Arm 4", "Arm 6"]]

def spin(colors, every="beat", rows=ARMS, targets="flakes", level=100, **kw):
    c = {"targets": targets, "preset": "wash", "colors": colors, "rhythm": "spin", "rows": rows, "every": every,
         "length": 0.9, "intensity": level}
    c.update(kw)
    return c

def pic(path, a, b):
    return {"targets": "Pixel Tree 1", "picture": f"art/{path}", "row": "Effects 03", "start": a, "end": b}

S = []   # sections

# 1  Intro: spotlight search
S.append({"start": 0.0, "end": 9.05, "label": "1 Intro: spotlight search, house waking up", "cues": [
    pic("01_spotlight.gif", 0.0, 9.0),
    *sway(["red", K, "red", K], every="bar", ramp=[15, 45]),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": [WW], "intensity": [0, 35], "row": "Effects 01"},
    {"targets": "strand_tree", "type": "fade", "from": 0, "to": 30},
    {"targets": "floods", "type": "fade", "from": 0, "to": 25, "start": 4.0},
]})

# 2  Verse 1: Santa arrives
S.append({"start": 9.05, "end": 41.89, "label": "2 Verse 1: Santa arrives, the house sways", "cues": [
    pic("02_santa.gif", 9.0, 41.89),
    *sway(["red", K, WW, K]),
    spin(["red", WW], level=90),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": ["red"], "intensity": 50, "row": "Effects 01"},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "twinkle", "colors": [WW, "red"], "intensity": 70, "row": "Effects 01"},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "beat", "width": 2, "order": "file"},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat"},
    {"targets": "floods", "type": "on", "rhythm": "alternate", "every": "bar", "length": 1.0, "intensity": 70},
    *sweep(9.05, "lr", dur=0.7),
    *sweep(25.45, "rl"),
]})

# 3  Turnaround: sleigh bells
S.append({"start": 41.89, "end": 49.39, "label": "3 Turnaround: sleigh bells", "cues": [
    pic("03_bells.gif", 41.89, 49.39),
    *sway([WW, K, WW, K]),
    {"targets": "flakes", "preset": "wash", "colors": [WW], "rhythm": "chase", "every": "beat", "order": "left_to_right",
     "row": "All", "length": 0.9},
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": [WW], "rhythm": "alternate", "every": "beat",
     "row": "Effects 01", "intensity": 60},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "wash", "colors": [WW, "red"], "rhythm": "alternate", "every": "beat",
     "row": "Effects 01", "cycle_colors": True},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "beat", "width": 3, "order": "file"},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat"},
    {"targets": "floods", "type": "on", "rhythm": "alternate", "every": "beat", "intensity": 70},
    *sweep(44.19, "lr"), *sweep(46.30, "rl", dur=0.4), *burst(46.72),
]})

# 4  Verse 2: the guitar
S.append({"start": 49.39, "end": 72.21, "label": "4 Verse 2: Santa's guitar", "cues": [
    pic("04_guitar.gif", 49.39, 72.21),
    *sway(["green", K, WW, K]),
    spin(["green", WW], rows=PROP, level=90),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": ["green"], "intensity": 50, "row": "Effects 01"},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "spiral_left", "colors": ["green", WW], "intensity": 70, "row": "Effects 01"},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "8th", "width": 2, "order": "file"},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat"},
    {"targets": "floods", "type": "on", "rhythm": "alternate", "every": "bar", "length": 1.0, "intensity": 70},
    *sweep(49.62, "lr", dur=0.4), *sweep(50.04, "rl", dur=0.4),
    *burst(57.03),
]})

# 5  Breakdown: Santa lowers his shades and winks
S.append({"start": 72.21, "end": 79.78, "label": "5 Breakdown: shades down, look around, wink", "cues": [
    pic("05_wink.gif", 72.21, 79.72),
    *sway(["red", K, "red", K], every="half", level=55),
    spin([WW], every="half", rows=ARMS, targets="Snowflake 3", level=55),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": [WW], "intensity": 30, "row": "Effects 01"},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "wash", "colors": ["red"], "intensity": 30, "row": "Effects 01"},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "half", "width": 2, "order": "file", "intensity": 50},
    {"targets": "bushes", "type": "on", "intensity": 35},
    {"targets": "Red Flood", "type": "on", "intensity": 30},
    {"targets": "strand_tree", "type": "fade", "from": 0, "to": 100, "start": 78.5, "end": 79.75, "on_overlap": "replace"},
]})

# 6  Kick back in / solo: Santa's sack
stop_hits = [84.82, 86.08, 87.35, 88.61, 89.86, 91.14]
c6 = [
    pic("06_piano.gif", 79.72, 102.33),
    *sway(["red", K, WW, K]),
    spin(["red", WW], every="8th", level=100),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": [WW], "intensity": 55, "row": "Effects 01"},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "wash", "colors": ["red", WW], "rhythm": "alternate", "every": "beat",
     "row": "Effects 01", "cycle_colors": True},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "8th", "width": 3, "order": "file"},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat"},
    {"targets": "floods", "type": "on", "rhythm": "alternate", "every": "bar", "length": 1.0},
    *all_at_once(79.78),
]
for i, t in enumerate(stop_hits):   # stop-hits ping-pong across the house: one big sway
    c6 += sweep(t, "lr" if i % 2 == 0 else "rl", dur=0.55)
    c6.append({"targets": ["strand_tree", "bushes"], "type": "pulse", "start": t, "end": round(t + 0.4, 2), "on_overlap": "replace"})
c6 += burst(92.42)
S.append({"start": 79.78, "end": 102.33, "label": "6 Piano solo: Santa's piano, glissandos ping-pong with the stop-hits", "cues": c6})

# 7  Build: Rudolph
S.append({"start": 102.33, "end": 110.06, "label": "7 Build: Santa squeezes down the chimney, everything speeds up", "cues": [
    pic("07_chimney.gif", 102.33, 110.0),
    *sway(["green", K, "red", K], every="beat", start=102.33, end=106.2, ramp=[60, 80]),
    *sway(["green", K, "red", K], every="8th", start=106.2, end=108.9, ramp=[80, 95]),
    *sway(["green", K, "red", K], every="16th", start=108.9, end=110.06, level=100),
    *[spin(["red", WW], every="8th", targets=f"Snowflake {n}", start=102.33 + j * 1.27) for j, n in enumerate([2, 1, 5, 3, 4])],
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": ["red"], "intensity": [30, 90], "row": "Effects 01"},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "blend_up", "colors": ["red", "green", WW], "intensity": [40, 100], "row": "Effects 01"},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "8th", "width": 2, "order": "file", "end": 107.37},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "16th", "width": 2, "order": "file", "start": 107.37},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat", "end": 107.37},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "8th", "start": 107.37},
    {"targets": "Red Flood", "type": "fade", "from": 20, "to": 100},
]})

# 8  Final verse: Santa head-bangs
c8 = [pic("08_sack.gif", 110.0, 135.37), *all_at_once(110.06)]
bars8 = [b for b in AN["downbeats"] if 110.0 <= b < 135.37]
edges = [110.06] + bars8[2::2] + [135.37]
for j in range(len(edges) - 1):   # tracks swap red / green every two bars
    col = ["red", K, WW, K] if j % 2 == 0 else ["green", K, WW, K]
    c8 += sway(col, start=edges[j], end=edges[j + 1])
c8 += [
    spin(["red", "green", WW], every="8th", rows=STAR, level=100, cycle_colors=True),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": ["red", "green"], "rhythm": "alternate", "every": "bar",
     "row": "Effects 01", "length": 1.0, "cycle_colors": True},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "spiral_right", "colors": ["red", "green", WW], "row": "Effects 01"},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "8th", "width": 3, "order": "file"},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat"},
    {"targets": "floods", "type": "on", "rhythm": "alternate", "every": "beat"},
    *sweep(113.87, "lr"), *sweep(116.40, "rl"), *burst(117.68),
    *sweep(125.27, "lr"), *sweep(130.31, "rl"),
]
S.append({"start": 110.06, "end": 135.37, "label": "8 Final verse: Santa's toy sack bursts open, fastest house", "cues": c8})

# 9  Ending: Santa tips his hat
S.append({"start": 135.37, "end": END, "label": "9 Ending: hat tips on the hits, shades glow out last", "cues": [
    pic("09_hat_tip.gif", 135.37, END),
    *sway(["red", K, WW, K], every="beat", end=142.89),
    *sway(["red", K, WW, K], every="half", start=142.89, end=148.6, ramp=[90, 60]),
    spin(["red", WW], every="beat", end=148.6),
    {"targets": ["Window 1", "Window 2"], "preset": "wash", "colors": [WW], "intensity": 50, "row": "Effects 01", "end": 148.6},
    {"targets": ["S-tree 1", "S-tree 2"], "preset": "twinkle", "colors": [WW], "intensity": 60, "row": "Effects 01", "end": 148.6},
    {"targets": "strand_tree", "type": "on", "rhythm": "chase", "every": "beat", "width": 2, "order": "file", "end": 148.6},
    {"targets": "bushes", "type": "on", "rhythm": "alternate", "every": "beat", "end": 148.6},
    {"targets": "floods", "type": "on", "rhythm": "alternate", "every": "bar", "length": 1.0, "end": 148.6},
    *burst(137.97), *sweep(140.43, "lr"), *sweep(147.91, "rl", dur=0.5),
    *all_at_once(148.68, dur=0.5),
]})

plan = {
    "title": "Santa Claus Is Back In Town",
    "analysis": "song.analysis.json",
    "palettes": {"main": ["red", WW, "green"]},
    "aliases": {
        "verticals": ["House 1", "House 2", "House 3", "House 4"],
        "flakes": ["Snowflake 1", "Snowflake 2", "Snowflake 3", "Snowflake 4", "Snowflake 5"],
        "strand_tree": [f"Unit 2 02.0{i}" for i in range(1, 10)],
        "bushes": ["Unit 1 01.01", "Unit 1 01.02"],
        "floods": ["Red Flood", "Green Flood"],
    },
    "defaults": {"on_overlap": "skip", "length": 0.85},
    "notes": "Generated by make_plan.py. Bulb rows (Unit 2 02.10-16, Unit 1 01.05-16) have nothing assigned and stay dark.",
    "sections": S,
}
(HERE / "plan.json").write_text(json.dumps(plan, indent=1))
print("wrote plan.json:", sum(len(s["cues"]) for s in S), "cues in", len(S), "sections")
