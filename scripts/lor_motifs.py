#!/usr/bin/env python3
"""lor_motifs.py: a catalog of Christmas pixel-art motifs to combine with motions, backdrops,
overlays and colours, timed to the song, at any prop size.

The motifs are vocabulary, not finished scenes. One picture is a combination:

    motif(s)  x  motion  x  enter/exit  x  backdrop  x  overlays  x  colours  x  timing grid

so the same candy cane can tick-spin in gold on the bars of one song and rain down in red and
white on the eighth notes of another. Pick the combination from the director's vision for this
song (references/motif_catalog.md), never from the defaults alone.

    python lor_motifs.py list                                   # motifs, motions, backdrops, overlays
    python lor_motifs.py catalog --size 16x75 --out catalog.png # every motif at this prop size, to look at
    python lor_motifs.py render ornament --motion swing --start 41 --end 49.5 --analysis song.analysis.json \
        --colors "ice blue,white,silver" --backdrop stars --overlay sparkle --out art/ornament.gif
    python lor_motifs.py render candy_cane --count 5 --arrange rain --on 8th --start 60 --end 68 --bpm 120 --out art/rain.gif
    python lor_motifs.py render star,bell,gift --cycle bar --enter zoom --start 90 --end 105 --analysis song.analysis.json --out art/cycle.gif
    python lor_motifs.py render word --text JOY --enter wipe --exit burst --start 120 --end 128 --bpm 96 --out art/joy.gif
    python lor_motifs.py sheet art/ornament.gif --out look.png  # frames sampled by time (same as lor_pixelart sheet)

Motifs are drawn as shapes in their own design units and rendered supersampled in *physical*
space, then reduced to the prop's buffer. That keeps circles round on a mega tree (strands are
spread wider than lights: --aspect, default 2.2 for tall buffers, 1.0 for matrices) at any size.
On a tall buffer the motif sits in the lower part, below the squeezed top.

Every GIF carries a comment naming its recipe, so `lor_plan.py variety` can spot a show that
repeats itself.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FPS = 20
SS = 4                       # supersampling: physical pixels per light (vertically)

COLORS = {
    "red": (255, 20, 10), "green": (0, 200, 40), "blue": (20, 60, 255), "white": (255, 255, 255),
    "warm white": (255, 200, 120), "gold": (255, 176, 0), "yellow": (255, 230, 0),
    "orange": (255, 110, 0), "purple": (150, 20, 200), "magenta": (255, 0, 255), "pink": (255, 70, 140),
    "cyan": (0, 230, 255), "teal": (0, 176, 176), "ice blue": (110, 170, 255), "light blue": (150, 200, 255),
    "silver": (190, 205, 230), "brown": (160, 75, 15), "tan": (215, 150, 80), "skin": (255, 185, 135),
    "pine": (0, 120, 30), "dark green": (0, 105, 20), "navy": (20, 35, 150), "black": (0, 0, 0),
    "cocoa": (190, 85, 15), "cream": (255, 235, 190), "crimson": (200, 0, 20), "lime": (120, 255, 0),
}


def color(v):
    if isinstance(v, (tuple, list)):
        return tuple(int(x) for x in v)
    s = str(v).strip().lower()
    if s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    if s.replace("_", " ") in COLORS:
        return COLORS[s.replace("_", " ")]
    raise SystemExit(f"unknown colour {v!r}: use a name ({', '.join(sorted(COLORS))}) or #rrggbb")


# ----------------------------------------------------------------------------- timing context
@dataclass
class Grid:
    """The song's beats and bars (from lor_audio.py) plus the grid the motion steps on."""
    beats: list
    bars: list
    events: list             # what the motion steps on (--on): beats, bars, 8ths, 16ths or --hits
    energy: tuple = (0.0, ())  # (step seconds, loudness values) from the analysis, for the meter overlay

    def level(self, t):
        step, vals = self.energy
        if not vals or step <= 0:
            return 0.0
        i = min(len(vals) - 1, max(0, int(t / step)))
        return float(vals[i]) / (max(vals) or 1.0)

    @staticmethod
    def build(start, end, analysis=None, bpm=None, on="beat", hits=None):
        energy = (0.0, ())
        if analysis:
            an = json.loads(Path(analysis).read_text())
            beats, bars = list(an["beats"]), list(an.get("downbeats") or an["beats"][::4])
            en = an.get("energy") or {}
            energy = (float(en.get("step", 0)), tuple(en.get("values", ())))
        else:
            gap = 60.0 / (bpm or 120.0)
            beats = list(np.arange(start - 8 * gap, end + 8 * gap, gap))
            bars = beats[::4]
        if hits:
            ev = sorted(hits)
        elif on == "bar":
            ev = bars
        elif on == "2bars":
            ev = bars[::2]
        elif on in ("8th", "half", "16th"):
            n = 2 if on in ("8th", "half") else 4
            ev = [beats[i] + (beats[i + 1] - beats[i]) * j / n for i in range(len(beats) - 1) for j in range(n)]
        else:
            ev = beats
        return Grid(beats, bars, ev, energy)


def _phase(grid, t):
    """(index of the last event at or before t, phase 0..1 to the next one, seconds since it)."""
    i = int(np.searchsorted(grid, t, side="right")) - 1
    if i < 0:
        gap = (grid[1] - grid[0]) if len(grid) > 1 else 0.5
        return -1, 0.0, t - (grid[0] - gap) if grid else 1e9
    nxt = grid[i + 1] if i + 1 < len(grid) else grid[i] + ((grid[i] - grid[i - 1]) if i else 0.5)
    return i, (t - grid[i]) / max(1e-6, nxt - grid[i]), t - grid[i]


@dataclass
class Ctx:
    t: float                 # song time
    u: float                 # seconds since the picture started
    k: float                 # 0..1 progress through the picture
    n: int                   # event index (song-wide, so separate pictures stay in phase)
    p: float                 # 0..1 phase to the next event
    hit: float               # 1 on an event, decaying
    bar: int
    barp: float
    bar_hit: float
    seed: int = 0
    n0: int = 0              # event index when the picture started
    rng: np.random.Generator = field(default=None, repr=False)


def ctx_at(g: Grid, t, start, end, seed=0):
    n, p, since = _phase(g.events, t)
    b, bp, bsince = _phase(g.bars, t)
    return Ctx(t=t, u=t - start, k=min(1.0, max(0.0, (t - start) / max(1e-6, end - start))), n=n, p=p,
               hit=math.exp(-max(0.0, since) / 0.16), bar=b, barp=bp, bar_hit=math.exp(-max(0.0, bsince) / 0.3),
               seed=seed, n0=_phase(g.events, start)[0], rng=np.random.default_rng(seed + max(n, 0) * 7919))


# ----------------------------------------------------------------------------- drawing in design units
class Pen:
    """Draws a motif in its own design units onto an RGBA tile (k pixels per unit)."""

    def __init__(self, img, k, ox, oy):
        self.img, self.k, self.ox, self.oy = img, k, ox, oy
        self.d = ImageDraw.Draw(img)

    def P(self, x, y):
        return (self.ox + x * self.k, self.oy + y * self.k)

    def _fill(self, rgb, a):
        return tuple(int(v) for v in rgb[:3]) + (int(255 * max(0.0, min(1.0, a))),)

    def _draw(self, a, fn):
        if a >= 0.999:
            fn(self.d, 1.0)
        else:                                    # translucent: draw on its own layer, then blend
            lay = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
            fn(ImageDraw.Draw(lay), a)
            self.img.alpha_composite(lay)

    def poly(self, pts, rgb, a=1.0):
        self._draw(a, lambda d, aa: d.polygon([self.P(x, y) for x, y in pts], fill=self._fill(rgb, aa)))

    def ellipse(self, cx, cy, rx, ry, rgb, a=1.0):
        x0, y0 = self.P(cx - rx, cy - ry)
        x1, y1 = self.P(cx + rx, cy + ry)
        self._draw(a, lambda d, aa: d.ellipse([x0, y0, max(x0, x1), max(y0, y1)], fill=self._fill(rgb, aa)))

    def circle(self, cx, cy, r, rgb, a=1.0):
        self.ellipse(cx, cy, r, r, rgb, a)

    def rect(self, x0, y0, x1, y1, rgb, a=1.0):
        p0, p1 = self.P(x0, y0), self.P(x1, y1)
        self._draw(a, lambda d, aa: d.rectangle([p0, (max(p0[0], p1[0]), max(p0[1], p1[1]))], fill=self._fill(rgb, aa)))

    def line(self, pts, w, rgb, a=1.0):
        px = [self.P(x, y) for x, y in pts]
        wpx = max(1, int(round(w * self.k)))

        def go(d, aa):
            d.line(px, fill=self._fill(rgb, aa), width=wpx, joint="curve")
            for q in (px[0], px[-1]):            # round caps
                r = wpx / 2
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=self._fill(rgb, aa))
        self._draw(a, go)

    def star(self, cx, cy, ro, ri, n, rgb, a=1.0, rot=-90.0, squash=1.0):
        pts = []
        for i in range(2 * n):
            r = ro if i % 2 == 0 else ri
            ang = math.radians(rot + i * 180.0 / n)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang) * squash))
        self.poly(pts, rgb, a)

    def erase(self, fn):
        """Cut a hole: fn(pen) draws the hole's shape on a mask (anything drawn becomes transparent)."""
        mask = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        fn(Pen(mask, self.k, self.ox, self.oy))
        a = np.asarray(self.img).copy()
        m = np.asarray(mask)[..., 3] > 0
        a[m] = 0
        self.img.paste(Image.fromarray(a, "RGBA"))

    def clipped(self, draw_fn, mask_fn):
        """Draw draw_fn(pen) only inside the shape mask_fn(pen) draws (e.g. a band on an ornament)."""
        lay = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        mask = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        draw_fn(Pen(lay, self.k, self.ox, self.oy))
        mask_fn(Pen(mask, self.k, self.ox, self.oy))
        a = np.asarray(lay).astype(float)
        a[..., 3] *= np.asarray(mask)[..., 3] / 255.0
        self.img.alpha_composite(Image.fromarray(a.astype(np.uint8), "RGBA"))


# ----------------------------------------------------------------------------- the motif catalog
MOTIFS: dict = {}


def motif(name, box, colors, desc, tags=()):
    """Register a motif. box = (width, height) in its design units; colors = {role: default}."""
    def deco(fn):
        MOTIFS[name] = {"fn": fn, "box": box, "colors": colors, "desc": desc, "tags": tuple(tags)}
        return fn
    return deco


def mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def dim(a, f):
    return tuple(int(v * f) for v in a)


@motif("star", (10, 10), {"star": "gold", "core": "white"},
       "Five-point star; the core flares and four glints flash on each event.", ("sky", "sacred", "topper", "peak"))
def m_star(p, c, pal):
    p.star(5, 5.4, 5.0, 2.1, 5, pal["star"])
    p.star(5, 5.4, 2.6 + 0.6 * c.hit, 1.1 + 0.3 * c.hit, 5, mix(pal["star"], pal["core"], 0.7))
    p.circle(5, 5.4, 0.7 + 0.5 * c.hit, pal["core"])
    if c.hit > 0.2:
        for ang in (45, 135, 225, 315):
            r = 5.4 * c.hit
            p.line([(5, 5.4), (5 + r * math.cos(math.radians(ang)), 5.4 + r * math.sin(math.radians(ang)))],
                   0.35, pal["core"], c.hit)


@motif("bethlehem", (10, 16), {"star": "white", "rays": "gold"},
       "Star of Bethlehem: a bright four-point star with a long ray falling to the ground.", ("sacred", "sky", "quiet"))
def m_bethlehem(p, c, pal):
    glow = 0.75 + 0.25 * math.sin(c.u * 2.2)
    p.poly([(4.6, 4.5), (5.4, 4.5), (5.15, 16), (4.85, 16)], pal["rays"], 0.8 * glow)
    p.poly([(5, 4.5), (6.8, 13), (3.2, 13)], pal["rays"], 0.22 * glow)
    p.star(5, 4, 4.0, 0.8, 4, pal["rays"], glow, rot=-90)
    p.star(5, 4, 2.6, 0.6, 4, pal["star"], 1.0, rot=-45)
    p.circle(5, 4, 1.0, pal["star"])


def _cane_path(steps=60):
    pts = [(6.0, 15.0), (6.0, 4.0)]
    for i in range(1, steps + 1):                        # the hook: over the top and down the left
        ang = math.pi * i / steps
        pts.append((4.0 + 2.0 * math.cos(ang), 4.0 - 2.0 * math.sin(ang)))
    pts.append((2.0, 6.0))
    return pts


@motif("candy_cane", (8, 16), {"stripe": "red", "cane": "white"},
       "Striped candy cane; the stripes roll along it (barber-pole) a little on each event.", ("sweet", "playful"))
def m_candy_cane(p, c, pal):
    path = _cane_path()
    p.line(path, 2.0, pal["cane"])
    seg, acc, on = 1.3, 0.0, (c.n + c.p * 0.3) * 0.65
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L / 0.25))
        for j in range(n):
            s = acc + L * j / n
            if int((s / seg) + on) % 2 == 0:
                f0, f1 = j / n, (j + 1) / n
                p.line([(x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0), (x0 + (x1 - x0) * f1, y0 + (y1 - y0) * f1)],
                       2.0, pal["stripe"])
        acc += L


@motif("ornament", (10, 12), {"ball": "red", "band": "gold", "cap": "silver", "shine": "white"},
       "Glass ornament with a zigzag band; the shine glints on each event.", ("tree", "classic", "peak"))
def m_ornament(p, c, pal):
    p.line([(4.4, 1.6), (5, 0.3), (5.6, 1.6)], 0.35, pal["cap"])
    p.rect(3.9, 1.3, 6.1, 2.6, pal["cap"])
    ball = (5, 7.0, 4.8, 4.8)
    p.ellipse(*ball, pal["ball"])

    def band(q):
        q.rect(0, 6.1, 10, 7.9, pal["band"])
        zz = [(x * 0.5, 5.2 if x % 2 else 4.5) for x in range(21)]
        q.line(zz, 0.4, pal["band"])
        q.line([(x, 9.5 - (y - 4.5)) for x, y in zz], 0.4, pal["band"])
    p.clipped(band, lambda q: q.ellipse(*ball, (255, 255, 255)))
    p.ellipse(3.3, 4.6, 1.0, 1.5, pal["shine"], 0.35 + 0.6 * c.hit)


@motif("bell", (10, 12), {"bell": "gold", "bow": "red", "leaf": "green", "clapper": "white"},
       "Bell with a holly bow; the clapper swings across with the events (pair with swing).", ("sound", "classic"))
def m_bell(p, c, pal):
    prof = [(4.2, 3.0), (5.8, 3.0), (6.9, 4.2), (7.3, 7.3), (8.0, 9.4), (9.2, 10.2), (0.8, 10.2), (2.0, 9.4),
            (2.7, 7.3), (3.1, 4.2)]
    p.poly(prof, pal["bell"])
    p.rect(0.8, 9.7, 9.2, 10.4, mix(pal["bell"], (255, 255, 255), 0.4))
    p.poly([(3.6, 4.5), (4.2, 4.0), (3.8, 8.6), (3.2, 8.8)], mix(pal["bell"], (255, 255, 255), 0.5), 0.6)
    sw = math.sin(math.pi * (c.n + c.p)) * 1.4
    p.circle(5 + sw, 11.0, 0.9, pal["clapper"])
    p.poly([(5, 2.6), (2.6, 1.0), (2.8, 3.6)], pal["bow"])
    p.poly([(5, 2.6), (7.4, 1.0), (7.2, 3.6)], pal["bow"])
    p.circle(5, 2.6, 0.7, pal["bow"])
    p.poly([(4.6, 2.2), (1.5, 0.2), (2.4, 2.4)], pal["leaf"])
    p.poly([(5.4, 2.2), (8.5, 0.2), (7.6, 2.4)], pal["leaf"])


@motif("wreath", (10, 11), {"leaf": "green", "berry": "red", "bow": "red", "lights": "warm white"},
       "Evergreen wreath with berries and a bow; its little lights chase around on the events.", ("door", "classic"))
def m_wreath(p, c, pal):
    for i in range(28):
        ang = 2 * math.pi * i / 28
        r = 3.6 + 0.5 * math.sin(i * 2.3)
        p.circle(5 + r * math.cos(ang), 5 + r * math.sin(ang), 1.25,
                 mix(pal["leaf"], dim(pal["leaf"], 0.55), (i * 0.37) % 1))
    for i in range(10):
        ang = 2 * math.pi * i / 10 + 0.2
        lit = (i - c.n) % 3 == 0
        p.circle(5 + 3.8 * math.cos(ang), 5 + 3.8 * math.sin(ang), 0.45, pal["lights"], 1.0 if lit else 0.35)
    for ang in (2.2, 2.45, 0.6, 0.85, 4.0):
        p.circle(5 + 3.4 * math.cos(ang), 5 + 3.4 * math.sin(ang), 0.55, pal["berry"])
    p.poly([(5, 9.0), (2.8, 7.6), (2.9, 10.2)], pal["bow"])
    p.poly([(5, 9.0), (7.2, 7.6), (7.1, 10.2)], pal["bow"])
    p.poly([(4.8, 9.2), (3.6, 11), (4.4, 11)], pal["bow"])
    p.poly([(5.2, 9.2), (6.4, 11), (5.6, 11)], pal["bow"])
    p.circle(5, 9.0, 0.7, pal["bow"])


@motif("gift", (10, 10), {"box": "red", "ribbon": "gold", "lid": "red"},
       "Wrapped present with ribbon and bow; the lid lifts on the events (pair with shake, exit burst).",
       ("gift", "peak", "playful"))
def m_gift(p, c, pal):
    lift = 0.7 * c.hit
    p.rect(1.2, 4.2, 8.8, 10, pal["box"])
    p.rect(4.3, 4.2, 5.7, 10, pal["ribbon"])
    p.rect(0.7, 2.6 - lift, 9.3, 4.4 - lift, mix(pal["lid"], (255, 255, 255), 0.15))
    p.rect(4.3, 2.6 - lift, 5.7, 4.4 - lift, pal["ribbon"])
    p.ellipse(3.3, 1.6 - lift, 1.6, 1.0, pal["ribbon"])
    p.ellipse(6.7, 1.6 - lift, 1.6, 1.0, pal["ribbon"])
    p.erase(lambda q: (q.ellipse(3.4, 1.6 - lift, 0.6, 0.35, (1, 1, 1)), q.ellipse(6.6, 1.6 - lift, 0.6, 0.35, (1, 1, 1))))
    p.circle(5, 2.2 - lift, 0.7, pal["ribbon"])


@motif("gingerbread", (9, 12), {"cookie": "cocoa", "icing": "white", "buttons": "red"},
       "Gingerbread person with icing trim and buttons; the eyes blink now and then.", ("sweet", "playful", "character"))
def m_gingerbread(p, c, pal):
    ck = pal["cookie"]
    p.circle(4.5, 2.4, 2.2, ck)
    p.line([(4.5, 4), (4.5, 8)], 3.6, ck)
    p.line([(1.0, 4.6), (4.5, 5.0), (8.0, 4.6)], 1.7, ck)
    p.line([(4.0, 7.5), (2.1, 11.2)], 1.8, ck)
    p.line([(5.0, 7.5), (6.9, 11.2)], 1.8, ck)
    ic = pal["icing"]
    for x0 in (1.0, 8.0):
        p.line([(x0 - 0.2, 4.0), (x0 + 0.2, 4.6), (x0 - 0.2, 5.2)], 0.3, ic)
    p.line([(1.5, 10.4), (2.3, 10.8), (2.9, 10.6)], 0.3, ic)
    p.line([(6.1, 10.6), (6.7, 10.8), (7.5, 10.4)], 0.3, ic)
    blink = (c.u % 3.1) < 0.15
    for x in (3.7, 5.3):
        if blink:
            p.line([(x - 0.35, 2.0), (x + 0.35, 2.0)], 0.25, ic)
        else:
            p.circle(x, 2.0, 0.38, ic)
    p.line([(3.6, 3.2), (4.5, 3.7), (5.4, 3.2)], 0.28, ic)
    for y in (5.4, 6.6):
        p.circle(4.5, y, 0.45, pal["buttons"])


@motif("snowflake", (10, 10), {"flake": "ice blue", "tips": "white"},
       "Six-arm snowflake; the tips sparkle on the events (pair with tick or spin).", ("snow", "cold", "winter"))
def m_snowflake(p, c, pal):
    for a in range(6):
        ang = math.radians(a * 60 - 90)
        ca, sa = math.cos(ang), math.sin(ang)

        def P(r, off=0.0):
            return (5 + r * ca - off * sa, 5 + r * sa + off * ca)
        p.line([P(0.5), P(4.6)], 0.55, pal["flake"])
        for r, L in ((2.2, 1.3), (3.4, 1.0)):
            p.line([P(r - 0.1), P(r + L * 0.7, L * 0.75)], 0.4, pal["flake"])
            p.line([P(r - 0.1), P(r + L * 0.7, -L * 0.75)], 0.4, pal["flake"])
        p.circle(*P(4.6), 0.45 + 0.35 * c.hit, pal["tips"])
    p.star(5, 5, 1.4, 0.7, 6, pal["tips"])


@motif("candle", (6, 14), {"wax": "red", "flame": "gold", "core": "white", "drip": "white"},
       "Candle with a living flame that flickers and leans; brightens on the events.", ("sacred", "quiet", "warm"))
def m_candle(p, c, pal):
    p.rect(1.6, 6.0, 4.4, 14, pal["wax"])
    p.poly([(1.6, 6.0), (4.4, 6.0), (4.4, 7.0), (3.9, 8.4), (3.5, 7.0), (2.6, 7.2), (2.2, 9.0), (1.6, 7.4)],
           pal["drip"], 0.9)
    p.line([(3.0, 6.0), (3.0, 5.0)], 0.25, (120, 90, 60))
    fl = 1 + 0.12 * math.sin(c.u * 17) + 0.08 * math.sin(c.u * 29 + 1) + 0.2 * c.hit
    lean = 0.35 * math.sin(c.u * 3.3)
    p.poly([(3.0 + lean * 1.6, 5 - 4.0 * fl), (4.1, 3.8), (3.8, 4.9), (3.0, 5.3), (2.2, 4.9), (1.9, 3.8)], pal["flame"])
    p.ellipse(3.0 + lean * 0.6, 4.0, 0.55, 1.1 * fl, pal["core"])


@motif("stocking", (9, 12), {"sock": "red", "cuff": "white", "toe": "white", "gift": "green"},
       "Stocking with a fur cuff and a present peeking out that bobs on the events.", ("home", "gift"))
def m_stocking(p, c, pal):
    bob = -0.6 * c.hit
    p.rect(3.0, 0.6 + bob, 6.0, 3.0 + bob, pal["gift"])
    p.rect(4.3, 0.6 + bob, 4.8, 3.0 + bob, (255, 220, 60))
    p.poly([(2.0, 2.6), (6.6, 2.6), (6.6, 7.6), (8.6, 9.0), (8.4, 11.6), (4.6, 11.6), (2.0, 8.6)], pal["sock"])
    p.ellipse(6.8, 10.3, 1.9, 1.3, pal["toe"])
    p.ellipse(2.9, 9.1, 1.2, 1.3, pal["toe"])
    p.rect(1.6, 1.4, 7.0, 3.4, pal["cuff"])


@motif("tree", (10, 13), {"tree": "green", "star": "gold", "trunk": "brown", "lights": "red,gold,ice blue,white"},
       "A little Christmas tree whose ornaments change colour on the events; the star glows.", ("tree", "classic", "home"))
def m_tree(p, c, pal):
    p.rect(4.2, 11.0, 5.8, 13, pal["trunk"])
    for y0, w in ((1.8, 2.4), (4.4, 3.6), (7.2, 4.8)):
        p.poly([(5, y0), (5 + w, y0 + 4.0), (5 - w, y0 + 4.0)], pal["tree"])
    lights = pal["lights"] if isinstance(pal["lights"], list) else [pal["lights"]]
    spots = [(5, 4.4), (3.6, 6.2), (6.6, 6.6), (5.0, 8.4), (2.4, 10.4), (4.2, 10.6), (6.2, 10.3), (7.8, 10.5), (3.3, 8.8),
             (6.9, 8.7)]
    for i, (x, y) in enumerate(spots):
        p.circle(x, y, 0.55, lights[(i + max(c.n, 0)) % len(lights)])
    p.star(5, 1.6, 1.7 + 0.3 * c.hit, 0.7, 5, pal["star"])


@motif("santa_hat", (11, 9), {"hat": "red", "fur": "white"},
       "Santa's hat flopping over; the pom-pom bounces on the events.", ("santa", "playful"))
def m_santa_hat(p, c, pal):
    flop = 0.8 * math.sin(math.pi * (c.n + c.p))
    tip = (9.0 + flop * 0.4, 3.2 + abs(flop) * 0.6)
    p.poly([(1.2, 7.4), (2.8, 3.0), (5.0, 1.0), (7.6, 1.2), tip, (8.0, 4.4), (9.4, 7.4)], pal["hat"])
    p.rect(0.6, 6.8, 10.0, 8.8, pal["fur"])
    p.circle(tip[0], tip[1] + 0.6, 1.2, pal["fur"])


@motif("reindeer", (12, 13), {"fur": "brown", "antler": "tan", "nose": "red", "eyes": "white"},
       "Reindeer face with antlers; its nose glows on the events.", ("santa", "character", "playful"))
def m_reindeer(p, c, pal):
    for s in (-1, 1):
        x = 6 + s * 1.8
        p.line([(x, 4.2), (x + s * 1.4, 1.6), (x + s * 2.6, 0.3)], 0.6, pal["antler"])
        p.line([(x + s * 1.4, 1.6), (x + s * 3.6, 1.8)], 0.5, pal["antler"])
        p.line([(x + s * 0.9, 2.6), (x + s * 0.2, 0.6)], 0.5, pal["antler"])
        p.ellipse(6 + s * 3.6, 5.0, 1.4, 0.7, pal["fur"])
    p.ellipse(6, 7.2, 3.0, 3.6, pal["fur"])
    p.ellipse(6, 10.0, 2.2, 1.9, mix(pal["fur"], (255, 220, 170), 0.35))
    for s in (-1, 1):
        p.circle(6 + s * 1.3, 6.3, 0.6, pal["eyes"])
    glow = 0.45 + 0.55 * max(c.hit, 0.0)
    p.circle(6, 10.6, 1.6 * (0.9 + 0.25 * c.hit), pal["nose"], 0.35 * glow)
    p.circle(6, 10.6, 1.0, pal["nose"], 0.6 + 0.4 * glow)


@motif("sleigh", (18, 9), {"sleigh": "red", "runner": "gold", "sack": "cocoa", "gifts": "green"},
       "Santa's sleigh with a full sack, side view (pair with across).", ("santa", "travel", "wide"))
def m_sleigh(p, c, pal):
    p.ellipse(10.0, 2.6, 3.0, 2.4, pal["sack"])
    p.rect(6.2, 2.4, 8.2, 4.6, pal["gifts"])
    p.rect(12.4, 3.0, 14.0, 4.6, (255, 220, 60))
    p.poly([(3.0, 3.4), (15.8, 4.2), (15.0, 7.0), (5.0, 7.0), (2.4, 4.8)], pal["sleigh"])
    p.line([(4.0, 4.4), (14.5, 5.0)], 0.35, pal["runner"])
    p.line([(1.0, 8.4), (16.2, 8.4), (17.4, 7.2), (17.0, 6.0)], 0.55, pal["runner"])
    p.line([(6, 7.0), (6, 8.4)], 0.4, pal["runner"])
    p.line([(13, 7.0), (13, 8.4)], 0.4, pal["runner"])
    p.line([(1.0, 8.4), (0.6, 7.6)], 0.55, pal["runner"])


@motif("snowman", (9, 15), {"snow": "white", "hat": "red", "scarf": "green", "nose": "orange"},
       "A whole snowman with a scarf and hat; the scarf flutters (coal eyes and buttons are unlit holes).",
       ("snow", "character", "winter"))
def m_snowman(p, c, pal):
    s = pal["snow"]
    p.circle(4.5, 11.8, 3.2, s)
    p.circle(4.5, 7.0, 2.4, s)
    p.circle(4.5, 3.6, 1.8, s)
    p.erase(lambda q: [q.circle(x, y, r, (1, 1, 1)) for x, y, r in
                       ((3.8, 3.2, 0.3), (5.2, 3.2, 0.3), (4.5, 6.6, 0.32), (4.5, 7.8, 0.32), (4.5, 10.8, 0.36))])
    p.poly([(4.5, 3.7), (6.6, 4.1), (4.5, 4.3)], pal["nose"])
    flut = math.sin(c.u * 6) * 0.4
    p.rect(2.4, 5.0, 6.6, 5.8, pal["scarf"])
    p.poly([(5.6, 5.4), (6.6, 5.4), (7.4 + flut, 7.8), (6.4 + flut, 8.0)], pal["scarf"])
    p.rect(2.2, 1.9, 6.8, 2.5, pal["hat"])
    p.rect(3.1, 0.0, 5.9, 2.1, pal["hat"])
    p.line([(1.9, 7.0), (0.3, 5.2)], 0.35, (150, 90, 40))
    p.line([(7.1, 7.0), (8.7, 5.6)], 0.35, (150, 90, 40))


@motif("holly", (12, 8), {"leaf": "green", "berry": "red"},
       "A sprig of holly: two spiky leaves and three berries that pulse on the events.", ("classic", "border", "quiet"))
def m_holly(p, c, pal):
    for s in (-1, 1):
        pts = []
        for i in range(9):
            f = i / 8
            x = 6 + s * (0.6 + f * 5.2)
            y = 4.6 - math.sin(f * math.pi) * 0.2 - f * 1.6
            pts.append((x, y - (1.5 if i % 2 else 0.9) * math.sin(f * math.pi)))
        bottom = [(6 + s * (0.6 + f * 5.2), 4.6 - f * 1.6 + (1.5 if i % 2 else 0.9) * math.sin(f * math.pi))
                  for i, f in ((i, i / 8) for i in range(8, -1, -1))]
        p.poly(pts + bottom, pal["leaf"])
        p.line([(6, 4.6), (6 + s * 5.4, 3.0)], 0.2, dim(pal["leaf"], 0.45))
    for x, y in ((5.2, 5.2), (6.8, 5.2), (6.0, 6.5)):
        p.circle(x, y, 0.95 + 0.25 * c.hit, pal["berry"])


@motif("mitten", (8, 11), {"mitten": "red", "cuff": "white", "pattern": "white"},
       "A knitted mitten with a snowflake pattern; it waves with sway.", ("winter", "cosy"))
def m_mitten(p, c, pal):
    p.ellipse(4.4, 4.6, 3.0, 4.2, pal["mitten"])
    p.rect(1.4, 4.6, 7.4, 8.6, pal["mitten"])
    p.ellipse(1.4, 5.6, 1.1, 2.2, pal["mitten"])
    p.rect(1.0, 8.2, 7.8, 10.8, pal["cuff"])
    for x in (2.8, 4.4, 6.0):
        p.star(x, 5.4, 0.7, 0.25, 4, pal["pattern"], 0.85)


@motif("angel", (12, 13), {"robe": "white", "wings": "ice blue", "halo": "gold", "face": "skin"},
       "An angel with a halo; the wings beat gently and lift on the events.", ("sacred", "quiet"))
def m_angel(p, c, pal):
    flap = 0.6 * math.sin(c.u * 2.6) + 0.8 * c.hit
    for s in (-1, 1):
        p.poly([(6 + s * 0.6, 5.0), (6 + s * 5.6, 2.6 - flap), (6 + s * 5.2, 6.0 - flap * 0.5), (6 + s * 3.2, 9.2)],
               pal["wings"], 0.9)
    p.poly([(6, 4.0), (9.2, 13), (2.8, 13)], pal["robe"])
    p.circle(6, 3.2, 1.4, pal["face"])
    p.ellipse(6, 1.0, 1.8, 0.55, pal["halo"])
    p.erase(lambda q: q.ellipse(6, 1.0, 1.1, 0.22, (1, 1, 1)))


@motif("nutcracker", (7, 16), {"hat": "navy", "coat": "red", "trim": "gold", "face": "skin", "beard": "white",
                               "legs": "navy"},
       "A nutcracker soldier standing to attention; his jaw drops on the events.", ("ballet", "character", "march"))
def m_nutcracker(p, c, pal):
    p.rect(1.8, 0.2, 5.2, 4.0, pal["hat"])
    p.rect(1.6, 3.4, 5.4, 4.0, pal["trim"])
    p.rect(3.2, 0.6, 3.8, 3.4, pal["trim"])
    p.rect(2.2, 4.0, 4.8, 6.4, pal["face"])
    p.erase(lambda q: (q.circle(2.9, 4.8, 0.2, (1, 1, 1)), q.circle(4.1, 4.8, 0.2, (1, 1, 1))))
    jaw = 0.7 * c.hit
    p.rect(2.0, 5.6 + jaw, 5.0, 7.2 + jaw, pal["beard"])
    p.rect(1.6, 7.0, 5.4, 11.4, pal["coat"])
    p.line([(1.0, 7.4), (0.6, 11.0)], 0.9, pal["coat"])
    p.line([(6.0, 7.4), (6.4, 11.0)], 0.9, pal["coat"])
    for y in (7.9, 9.0, 10.1):
        p.circle(3.5, y, 0.35, pal["trim"])
    p.rect(1.6, 10.8, 5.4, 11.4, pal["trim"])
    p.rect(1.9, 11.4, 3.2, 15.2, pal["legs"])
    p.rect(3.8, 11.4, 5.1, 15.2, pal["legs"])
    p.rect(1.6, 15.0, 3.4, 16, (60, 60, 80))
    p.rect(3.6, 15.0, 5.4, 16, (60, 60, 80))


@motif("drum", (12, 11), {"drum": "red", "cord": "gold", "head": "white", "sticks": "tan"},
       "A drum with crossed cords; the sticks strike and the head flashes on every event.", ("sound", "march"))
def m_drum(p, c, pal):
    p.rect(1.6, 5.4, 10.4, 10.0, pal["drum"])
    p.ellipse(6, 10.0, 4.4, 1.0, pal["drum"])
    p.ellipse(6, 5.4, 4.4, 1.1, mix(pal["head"], (255, 255, 255), 0.0), 0.75 + 0.25 * c.hit)
    zz = [(1.6 + i * 1.1, 6.2 if i % 2 == 0 else 9.6) for i in range(9)]
    p.line(zz, 0.35, pal["cord"])
    p.rect(1.4, 5.8, 10.6, 6.3, pal["cord"])
    p.rect(1.4, 9.4, 10.6, 9.9, pal["cord"])
    up = 1.0 - c.hit                                     # sticks rest high and strike on the event
    for s in (-1, 1):
        tip = (6 + s * 1.4, 5.2 - up * 2.2)
        p.line([(6 + s * 5.4, 1.0 + up * 0.4), tip], 0.4, pal["sticks"])
        p.circle(*tip, 0.45, pal["sticks"])
    if c.hit > 0.3:
        p.ellipse(6, 5.4, 3.0 * c.hit, 0.6 * c.hit, (255, 255, 255), c.hit)


@motif("peppermint", (10, 10), {"candy": "white", "swirl": "red"},
       "Round peppermint with a curved swirl that turns slowly (or tick it on the beats).", ("sweet", "playful"))
def m_peppermint(p, c, pal):
    p.circle(5, 5, 4.6, pal["candy"])
    rot = c.u * 0.8
    for i in range(6):
        a0 = rot + i * math.pi / 3
        pts = [(5, 5)]
        for j in range(9):
            f = j / 8
            a = a0 + f * 0.5 + f * f * 0.5
            pts.append((5 + 4.6 * f * math.cos(a), 5 + 4.6 * f * math.sin(a)))
        for j in range(8, -1, -1):
            f = j / 8
            a = a0 + 0.42 + f * 0.5 + f * f * 0.5
            pts.append((5 + 4.6 * f * math.cos(a), 5 + 4.6 * f * math.sin(a)))
        p.poly(pts, pal["swirl"])
    p.circle(5, 5, 0.6, pal["candy"])


@motif("moon", (9, 10), {"moon": "warm white"},
       "A crescent moon for night scenes (pair with stars backdrop, float).", ("sky", "quiet", "night"))
def m_moon(p, c, pal):
    p.circle(4.8, 5, 4.4, pal["moon"])
    p.erase(lambda q: q.circle(6.8, 3.9, 3.9, (1, 1, 1)))


@motif("penguin", (9, 12), {"body": "navy", "belly": "white", "beak": "orange", "scarf": "red"},
       "A penguin in a scarf (its dark coat is dim blue, since black is off); flippers flap on events.",
       ("winter", "character", "playful"))
def m_penguin(p, c, pal):
    p.ellipse(4.5, 7.0, 3.6, 4.8, pal["body"])
    p.circle(4.5, 2.6, 2.3, pal["body"])
    p.ellipse(4.5, 7.8, 2.4, 3.7, pal["belly"])
    p.circle(3.7, 2.4, 0.4, pal["belly"])
    p.circle(5.3, 2.4, 0.4, pal["belly"])
    p.poly([(3.9, 3.3), (5.1, 3.3), (4.5, 4.3)], pal["beak"])
    flap = 0.8 * c.hit
    for s in (-1, 1):
        p.poly([(4.5 + s * 3.0, 5.5), (4.5 + s * (4.3 + flap), 9.8 - flap * 1.5), (4.5 + s * 3.2, 9.0)], pal["body"])
    p.rect(2.4, 4.4, 6.6, 5.2, pal["scarf"])
    p.ellipse(3.0, 11.8, 1.2, 0.45, pal["beak"])
    p.ellipse(6.0, 11.8, 1.2, 0.45, pal["beak"])


@motif("gingerbread_house", (12, 11), {"walls": "cocoa", "roof": "white", "candy": "red,green,gold",
                                       "windows": "gold"},
       "A gingerbread house with icing roof and gumdrops; its windows glow brighter on the events.",
       ("sweet", "home", "warm"))
def m_ginger_house(p, c, pal):
    p.rect(2.0, 5.0, 10.0, 11, pal["walls"])
    p.poly([(6, 0.6), (11.6, 5.6), (0.4, 5.6)], pal["walls"])
    p.line([(0.4, 5.6), (6, 0.6), (11.6, 5.6)], 0.8, pal["roof"])
    for i in range(7):
        x = 1.0 + i * 1.66
        p.ellipse(x, 6.0, 0.55, 0.8, pal["roof"])
    cs = pal["candy"] if isinstance(pal["candy"], list) else [pal["candy"]]
    for i, (x, y) in enumerate(((3.2, 4.0), (6, 1.9), (8.8, 4.0))):
        p.circle(x, y, 0.6, cs[i % len(cs)])
    g = 0.55 + 0.45 * c.hit
    p.rect(2.8, 6.8, 4.6, 8.6, pal["windows"], g)
    p.rect(7.4, 6.8, 9.2, 8.6, pal["windows"], g)
    p.rect(5.1, 7.6, 6.9, 11, mix(pal["walls"], (255, 255, 255), 0.25))
    p.circle(6.5, 9.4, 0.2, pal["roof"])


FONT = {
    "A": ".#.|#.#|###|#.#|#.#", "B": "##.|#.#|##.|#.#|##.", "C": ".##|#..|#..|#..|.##", "D": "##.|#.#|#.#|#.#|##.",
    "E": "###|#..|##.|#..|###", "F": "###|#..|##.|#..|#..", "G": ".##|#..|#.#|#.#|.##", "H": "#.#|#.#|###|#.#|#.#",
    "I": "###|.#.|.#.|.#.|###", "J": "..#|..#|..#|#.#|.#.", "K": "#.#|#.#|##.|#.#|#.#", "L": "#..|#..|#..|#..|###",
    "M": "#...#|##.##|#.#.#|#...#|#...#", "N": "#..#|##.#|#.##|#..#|#..#", "O": ".##.|#..#|#..#|#..#|.##.", "P": "##.|#.#|##.|#..|#..",
    "Q": ".#.|#.#|#.#|##.|.##", "R": "##.|#.#|##.|#.#|#.#", "S": ".##|#..|.#.|..#|##.", "T": "###|.#.|.#.|.#.|.#.",
    "U": "#.#|#.#|#.#|#.#|###", "V": "#.#|#.#|#.#|#.#|.#.", "W": "#...#|#...#|#.#.#|##.##|#...#", "X": "#.#|#.#|.#.|#.#|#.#",
    "Y": "#.#|#.#|.#.|.#.|.#.", "Z": "###|..#|.#.|#..|###", "!": ".#.|.#.|.#.|...|.#.", " ": "...|...|...|...|...",
    "0": "###|#.#|#.#|#.#|###", "1": ".#.|##.|.#.|.#.|###", "2": "##.|..#|.#.|#..|###", "3": "##.|..#|.#.|..#|##.",
    "4": "#.#|#.#|###|..#|..#", "5": "###|#..|##.|..#|##.", "6": ".##|#..|###|#.#|###", "7": "###|..#|.#.|.#.|.#.",
    "8": "###|#.#|###|#.#|###", "9": "###|#.#|###|..#|##.", "*": "#.#|.#.|###|.#.|#.#", "-": "...|...|###|...|...",
}
WORD = {"text": "JOY", "stack": True, "type_on": False}
WORD_XS = 1.7                # stacked letters are drawn wider than tall cells, so they fill a tree's strands


def _glyph(ch):
    rows = FONT.get(ch, FONT[" "]).split("|")
    return rows, len(rows[0])


def word_box():
    widths = [_glyph(ch)[1] for ch in WORD["text"].upper()] or [3]
    if WORD["stack"]:
        return (max(widths) * WORD_XS, 6 * len(widths) - 1)
    return (sum(widths) + len(widths) - 1, 5)


@motif("word", word_box, {"letters": "red", "shadow": "gold"},
       "A short word in chunky pixel letters (--text, e.g. JOY, NOEL, PEACE, HO HO HO): stacked on a tall prop, "
       "in a row on a wide one. --type-on lights one letter per event.", ("text", "peak"))
def m_word(p, c, pal):
    bw = word_box()[0]
    cursor = 0
    for i, ch in enumerate(WORD["text"].upper()):
        rows, gw = _glyph(ch)
        xs = WORD_XS if WORD["stack"] else 1.0
        ox, oy = ((bw - gw * xs) / 2, 6 * i) if WORD["stack"] else (cursor, 0)
        cursor += gw + 1
        lit = 1.0 if not WORD.get("type_on") or i <= c.n - c.n0 else 0.0
        col = pal["letters"]
        if isinstance(col, list):
            col = col[i % len(col)]
        for y, row in enumerate(rows):
            for x, ch2 in enumerate(row):
                if ch2 == "#":
                    p.rect(ox + x * xs, oy + y, ox + (x + 1.02) * xs, oy + y + 1.02, col, lit)


# ----------------------------------------------------------------------------- motions
# Each motion returns a transform for one instance: dx, dy (in motif heights), sx, sy, angle (deg), alpha, pivot.
def _ease(x):
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, x)))


MOTIONS = {
    "hold": ("Stays put, breathing very slightly. Lets the motif's own animation carry it.",
             lambda c, o: dict(alpha=0.92 + 0.08 * math.sin(c.u * 2.0))),
    "pulse": ("Swells a little on each event.", lambda c, o: dict(sx=1 + 0.12 * c.hit, sy=1 + 0.12 * c.hit)),
    "bounce": ("Hops on each event and squashes as it lands.",
               lambda c, o: dict(dy=-0.22 * math.sin(math.pi * c.p), sx=1 + 0.08 * c.hit, sy=1 - 0.08 * c.hit)),
    "sway": ("Rocks left and right from its base, arriving at each side on an event.",
             lambda c, o: dict(angle=o["amp"] * math.cos(math.pi * (c.n + _ease(c.p))), pivot="bottom")),
    "swing": ("Swings from a point above it like a bell or a hanging ornament, harder as the picture goes on.",
              lambda c, o: dict(angle=o["amp"] * (0.5 + 0.8 * c.k) * math.cos(math.pi * (c.n + _ease(c.p))),
                                pivot="top")),
    "spin": ("Turns smoothly, one turn per bar.", lambda c, o: dict(angle=-360.0 * (c.bar + c.barp))),
    "tick": ("Turns one step on each event (60 degrees: a snowflake shows the same spoke every step).",
             lambda c, o: dict(angle=-o["step"] * (c.n + _ease(min(1.0, c.p * 3))))),
    "shake": ("Jitters on each event, harder as it goes: a present about to burst.",
              lambda c, o: dict(angle=(c.rng.uniform(-1, 1) * 10 * (0.3 + c.k)) * c.hit,
                                dx=c.rng.uniform(-1, 1) * 0.05 * (0.3 + c.k) * c.hit)),
    "flash": ("Bright on each event, dimmer between (60 %).", lambda c, o: dict(alpha=0.6 + 0.4 * c.hit)),
    "across": ("Travels across the prop from one side to the other over the whole picture, bobbing on events.",
               lambda c, o: dict(dx=o["dir"] * (-0.5 + c.k) * o["travel"], dy=-0.06 * math.sin(math.pi * c.p))),
    "float": ("Drifts slowly up and down and side to side, unhurried.",
              lambda c, o: dict(dy=0.06 * math.sin(c.u * 1.3), dx=0.04 * math.sin(c.u * 0.7), angle=3 * math.sin(c.u * 0.9))),
    "flip": ("Turns over like a card on each event (best with --on bar).",
             lambda c, o: dict(sx=math.cos(math.pi * _ease(min(1.0, c.p * 4))) if c.n >= 0 else 1.0)),
    "climb": ("Rises from the base to the top over the picture, shrinking into the distance.",
              lambda c, o: dict(dy=-o["rise"] * _ease(c.k), sx=1 - 0.6 * c.k, sy=1 - 0.6 * c.k)),
    "zoom": ("Grows on each event and settles back, like a heartbeat.",
             lambda c, o: dict(sx=1 + 0.25 * c.hit ** 2, sy=1 + 0.25 * c.hit ** 2, alpha=0.8 + 0.2 * c.hit)),
}

ENTERS = ("cut", "fade", "zoom", "drop", "rise", "wipe", "sparkle", "spin")
EXITS = ("none", "fade", "zoom", "drop", "rise", "wipe", "sparkle", "burst")


def transition(kind, f, entering):
    """f = 0..1 through the transition (entering: 0 = hidden, 1 = fully in)."""
    if kind in ("cut", "none") or f >= 1:
        return {}
    e = _ease(f)
    if kind == "fade":
        return dict(alpha=e)
    if kind == "zoom":
        s = (1 - (1 - f) ** 3) * (1 + 0.15 * math.sin(math.pi * f)) if entering else e
        return dict(sx=s, sy=s, alpha=min(1.0, f * 3))
    if kind == "spin":
        return dict(sx=e, sy=e, angle=-360 * (1 - e))
    if kind == "drop":
        if entering:
            bounce = abs(math.cos(f * math.pi * 1.5)) * (1 - f) if f > 0.66 else 0
            return dict(dy=-(1.6 * (1 - min(1.0, f / 0.66)) ** 2 + 0.25 * bounce))
        return dict(dy=1.8 * (1 - e) ** 2)
    if kind == "rise":
        return dict(dy=1.8 * (1 - e) ** 2) if entering else dict(dy=-1.8 * (1 - e) ** 2)
    if kind == "wipe":
        return dict(wipe=e)
    if kind == "sparkle":
        return dict(sparkle=e)
    if kind == "burst":
        return dict(burst=1 - f)
    return {}


# ----------------------------------------------------------------------------- backdrops and overlays (buffer resolution)
def bd_none(w, h, c, pal, st):
    return np.zeros((h, w, 3))


def bd_night(w, h, c, pal, st):
    y = np.linspace(0, 1, h)[:, None, None]
    return np.broadcast_to(np.array([0, 3, 14]) + np.array([0, 8, 34]) * y, (h, w, 3)).copy()


def bd_stars(w, h, c, pal, st):
    img = bd_night(w, h, c, pal, st)
    if "stars" not in st:
        r = np.random.default_rng(st["seed"] + 11)
        st["stars"] = [(int(r.integers(0, w)), int(r.integers(0, int(h * 0.8))), r.uniform(0, 6.3), r.uniform(1.5, 4))
                       for _ in range(max(6, w * h // 45))]
    for x, y, ph, sp in st["stars"]:
        img[y, x] = np.maximum(img[y, x], np.array([200, 210, 255]) * (0.25 + 0.35 * (0.5 + 0.5 * math.sin(c.u * sp + ph))))
    return img


def bd_snow(w, h, c, pal, st):
    img = bd_night(w, h, c, pal, st)
    if "flakes" not in st:
        r = np.random.default_rng(st["seed"] + 13)
        st["flakes"] = [(r.uniform(0, w), r.uniform(0, h), r.uniform(4, 10), r.uniform(0, 6.3)) for _ in range(max(8, w * h // 40))]
    for x, y, v, ph in st["flakes"]:
        yy = (y + c.u * v) % h
        xx = (x + math.sin(c.u * 1.3 + ph) * 1.0) % w
        img[int(yy), int(xx)] = np.maximum(img[int(yy), int(xx)], [150, 160, 185])
    return img


def bd_aurora(w, h, c, pal, st):
    img = bd_night(w, h, c, pal, st)
    ys, xs = np.mgrid[0:h, 0:w]
    for k, colr in enumerate(((0, 200, 120), (0, 150, 200))):
        mid = h * (0.25 + 0.12 * k) + h * 0.06 * np.sin(xs * 0.5 + c.u * (0.6 + 0.2 * k) + k)
        band = np.exp(-((ys - mid) / (h * 0.06)) ** 2) * (0.5 + 0.5 * np.sin(xs * 0.9 - c.u * 0.8 + k * 2))
        img += band[..., None] * np.array(colr) * 0.45
    return img


def bd_stripes(w, h, c, pal, st):
    cols = st["stripe_colors"]
    ys, xs = np.mgrid[0:h, 0:w]
    band = ((ys * 0.35 + xs * 1.2 - c.u * 3.0) // 4).astype(int) % len(cols)
    return np.array(cols, float)[band] * 0.18


def bd_glow(w, h, c, pal, st):
    """A warm pool of light at the base (a hearth or a lamp-lit window)."""
    ys, xs = np.mgrid[0:h, 0:w]
    f = np.clip((ys - h * 0.45) / (h * 0.55), 0, 1) ** 1.6 * (0.85 + 0.15 * math.sin(c.u * 3.1))
    return f[..., None] * np.array([255, 120, 30]) * 0.3


BACKDROPS = {
    "none": ("Black: the motif alone (strongest contrast).", bd_none),
    "night": ("A dim night-sky gradient, so the prop never looks switched off.", bd_night),
    "stars": ("Night sky with slowly twinkling stars.", bd_stars),
    "snow": ("Night sky with snow drifting down behind the motif.", bd_snow),
    "aurora": ("Dim northern lights rippling across the upper part.", bd_aurora),
    "stripes": ("Slow diagonal stripes in the first two --stripe-colors (candy shop, wrapping paper).", bd_stripes),
    "glow": ("A warm pool of light at the base, gently flickering (fireside, lamplight).", bd_glow),
}

OVERLAYS = {
    "sparkle": "White glints on the motif on each event.",
    "ripple": "A ring spreads out from the motif on each event (a shockwave; best with --on bar).",
    "snow": "A few flakes falling in front of everything.",
    "glow": "A soft halo around the motif in its own colours.",
    "meter": "A level meter rising from the base with the song's loudness (needs --analysis): solos, whistles.",
}


# ----------------------------------------------------------------------------- rendering
def resolve_palette(name, overrides):
    spec = MOTIFS[name]["colors"]
    pal = {}
    for role, v in spec.items():
        pal[role] = [color(x) for x in v.split(",")] if isinstance(v, str) and "," in v else color(v)
    roles = list(spec)
    for i, v in enumerate(overrides.get("_order", [])):
        if i < len(roles):
            pal[roles[i]] = color(v)
    for role, v in overrides.items():
        if role != "_order" and role in pal:
            pal[role] = [color(x) for x in v.split("+")] if "+" in v else color(v)
    return pal


def parse_colors(s):
    out = {"_order": []}
    if not s:
        return out
    for part in s.split(","):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
        elif part:
            out["_order"].append(part)
    return out


def box_of(name):
    b = MOTIFS[name]["box"]
    return b() if callable(b) else b


def render_tile(name, th_px, c, pal):
    bw, bh = box_of(name)
    k = th_px / bh
    tw, thp = max(2, int(round(bw * k))), max(2, int(round(th_px)))
    pad = int(0.12 * max(tw, thp)) + 2
    img = Image.new("RGBA", (tw + 2 * pad, thp + 2 * pad), (0, 0, 0, 0))
    MOTIFS[name]["fn"](Pen(img, k, pad, pad), c, pal)
    return img


def composite_at(layer, img, x, y):
    x, y = int(round(x)), int(round(y))
    L, T = max(0, -x), max(0, -y)
    R, B = min(img.width, layer.width - x), min(img.height, layer.height - y)
    if R <= L or B <= T:
        return
    layer.alpha_composite(img.crop((L, T, R, B)), dest=(x + L, y + T))


def place(layer, tile, cx, cy, tr, seed):
    sx, sy, ang, alpha = tr.get("sx", 1.0), tr.get("sy", 1.0), tr.get("angle", 0.0), tr.get("alpha", 1.0)
    if alpha <= 0.003 or abs(sx) < 0.02 or sy < 0.02:
        return
    tw, th = tile.size
    pivot_off = {"top": -0.4, "bottom": 0.4}.get(tr.get("pivot"), 0.0) * th   # pad means the box edge sits inside
    img = tile
    if "wipe" in tr or "sparkle" in tr:
        a = np.asarray(img).copy()
        if "wipe" in tr:
            a[: int(th * (1 - tr["wipe"])), :, 3] = 0
        if "sparkle" in tr:
            noise = np.random.default_rng(seed).random((th // SS + 1, tw // SS + 1))
            noise = np.kron(noise, np.ones((SS, SS)))[:th, :tw]
            a[noise > tr["sparkle"], 3] = 0
        img = Image.fromarray(a, "RGBA")
    if sx != 1 or sy != 1:
        img = img.resize((max(1, int(tw * abs(sx))), max(1, int(th * sy))), Image.BILINEAR)
        if sx < 0:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if alpha < 1:
        a = np.asarray(img).copy()
        a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
        img = Image.fromarray(a, "RGBA")
    px, py = cx, cy + pivot_off * sy                     # the pivot point stays put
    vx, vy = 0.0, -pivot_off * sy                         # pivot -> centre
    if ang:
        img = img.rotate(ang, resample=Image.BICUBIC, expand=True)
        th_r = math.radians(ang)
        vx, vy = vx * math.cos(th_r) + vy * math.sin(th_r), -vx * math.sin(th_r) + vy * math.cos(th_r)
    composite_at(layer, img, px + vx - img.width / 2, py + vy - img.height / 2)


def reduce_layer(layer, w, h):
    """Supersampled RGBA -> buffer colour + coverage, keeping thin lines bright and colours saturated."""
    a = np.asarray(layer).astype(float) / 255.0
    prem = (a[..., :3] * a[..., 3:4] * 255).astype(np.uint8)
    small = np.asarray(Image.fromarray(prem, "RGB").resize((w, h), Image.BOX)).astype(float)
    cov = np.asarray(Image.fromarray((a[..., 3] * 255).astype(np.uint8), "L").resize((w, h), Image.BOX)).astype(float) / 255
    col = small / np.maximum(cov[..., None], 1e-3)
    cov2 = 1 - (1 - cov) ** 2.2
    return np.clip(col, 0, 255), cov2


@dataclass
class Job:
    motifs: list
    start: float
    end: float
    size: tuple = (16, 75)
    aspect: float | None = None
    motion: str = "hold"
    amp: float = 12.0
    step: float = 60.0
    direction: int = 1
    enter: str = "cut"
    enter_time: float | None = None
    exit: str = "none"
    exit_time: float | None = None
    backdrop: str = "none"
    overlays: tuple = ()
    colors: dict = field(default_factory=lambda: {"_order": []})
    stripe_colors: tuple = ("red", "white")
    count: int = 1
    arrange: str = "single"
    cycle: str | None = None
    stagger: bool = False
    scale: float = 1.0
    y: float | None = None
    level: float = 100.0
    seed: int = 1
    fps: int = FPS


def layout(job, PW, PH, tall):
    """Instance anchors: list of (cx, cy, height_px, phase_offset)."""
    names = job.motifs
    n = max(1, job.count)
    out = []

    def fit(name, maxw, maxh):
        bw, bh = box_of(name)
        return min(maxh, maxw * bh / bw)
    if job.arrange in ("single",) or n == 1 and job.arrange not in ("rain", "scatter"):
        name = names[0]
        if tall:
            hpx = fit(name, PW * 0.92, PH * (0.96 if name == "word" else 0.6)) * job.scale
            cy = PH * (job.y if job.y is not None else 0.95) - hpx / 2 if job.y is None else PH * job.y
        else:
            hpx = fit(name, PW * 0.9, PH * 0.86) * job.scale
            cy = PH * (job.y if job.y is not None else 0.5)
        out.append((PW / 2, cy, hpx, 0.0))
        return out
    if job.arrange == "stack":
        long_ = PH if tall else PW
        for i in range(n):
            name = names[i % len(names)]
            if tall:
                top = PH * 0.22
                slot = (PH * 0.97 - top) / n
                hpx = fit(name, PW * 0.9, slot * 0.9) * job.scale
                out.append((PW / 2, top + slot * (i + 0.5), hpx, i * 0.37 if job.stagger else 0.0))
            else:
                slot = long_ / n
                hpx = fit(name, slot * 0.9, PH * 0.86) * job.scale
                out.append((slot * (i + 0.5), PH / 2, hpx, i * 0.37 if job.stagger else 0.0))
        return out
    if job.arrange == "row":
        slot = PW / n
        for i in range(n):
            name = names[i % len(names)]
            hpx = fit(name, slot * 0.9, PH * (0.3 if tall else 0.8)) * job.scale
            out.append((slot * (i + 0.5), PH * (job.y or (0.85 if tall else 0.5)), hpx, i * 0.37 if job.stagger else 0.0))
        return out
    r = np.random.default_rng(job.seed)
    share = (0.75 / n) ** 0.5                        # each one gets about its share of the free area
    for i in range(n):
        name = names[i % len(names)]
        hpx = fit(name, PW * min(0.5, share * 1.4), PH * (min(0.18, share * 0.6) if tall else min(0.45, share))) * job.scale
        top = PH * (0.3 if tall else 0.1)
        best, best_d = None, -math.inf
        for _ in range(40):                          # keep them from piling on top of each other
            x, y = r.uniform(hpx * 0.4, PW - hpx * 0.4), r.uniform(top + hpx / 2, PH - hpx / 2)
            d = min([math.hypot(x - ox, y - oy) - (hpx + oh) / 2 for ox, oy, oh, _ in out] or [1e9])
            if d > best_d:
                best, best_d = (x, y), d
            if d > hpx * 0.15:
                break
        out.append((best[0], best[1], hpx, r.uniform(0, 1)))
    return out


def render(job: Job, grid: Grid, out_path):
    w, h = job.size
    tall = h >= 2 * w
    aspect = job.aspect or (2.2 if tall else 1.0)
    PW, PH = max(4, int(round(w * aspect * SS))), h * SS
    for m in job.motifs:
        if m not in MOTIFS:
            raise SystemExit(f"unknown motif {m!r}; run `lor_motifs.py list`")
    pals = {m: resolve_palette(m, job.colors) for m in set(job.motifs)}
    if job.motion == "across" and job.scale == 1.0:
        job.scale = 0.6                                  # leave room to travel
    anchors = layout(job, PW, PH, tall)
    st = {"seed": job.seed, "stripe_colors": [color(x) for x in job.stripe_colors]}
    gap = float(np.median(np.diff(grid.events))) if len(grid.events) > 1 else 0.5
    t_in = job.enter_time if job.enter_time is not None else max(0.25, min(1.0, gap))
    t_out = job.exit_time if job.exit_time is not None else max(0.3, min(1.2, gap * 1.5))
    opts = {"amp": job.amp, "step": job.step, "dir": job.direction, "travel": PW / max(1, anchors[0][2]) + 1.2,
            "rise": (PH * 0.75) / max(1, anchors[0][2])}
    cyc = None
    if job.cycle:
        cyc = {"bar": grid.bars, "2bars": grid.bars[::2], "4bars": grid.bars[::4], "beat": grid.beats}.get(job.cycle)
        if cyc is None:
            sec = float(str(job.cycle).rstrip("s"))
            cyc = list(np.arange(job.start, job.end + sec, sec))
    ci0 = max(0, int(np.searchsorted(cyc, job.start + 1e-3, side="right")) - 1) if cyc is not None else 0
    fall = max(1.0, (grid.bars[1] - grid.bars[0]) * 2 if len(grid.bars) > 1 else 4.0)
    n_frames = max(1, int(round((job.end - job.start) * job.fps)))
    frames, particles, burst_started = [], [], False
    rain_x = {}
    for f in range(n_frames):
        t = job.start + f / job.fps
        base = ctx_at(grid, t, job.start, job.end, job.seed)
        layer = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        burst_f = None
        for i, (cx, cy, hpx, ph) in enumerate(anchors):
            if cyc is not None:
                ci = max(0, int(np.searchsorted(cyc, t, side="right")) - 1)
                name = job.motifs[(ci - ci0) % len(job.motifs)]
                step_start = max(job.start, cyc[ci]) if ci < len(cyc) and cyc[ci] <= t else job.start
            else:
                name = job.motifs[i % len(job.motifs)]
                step_start = job.start
            c = ctx_at(grid, t - ph * gap, job.start, job.end, job.seed + i)
            tr = dict(MOTIONS[job.motion][1](c, opts))
            if job.arrange == "rain":
                cyc_t = (t - job.start) / fall + ph
                lap = int(cyc_t)
                if (i, lap) not in rain_x:
                    rain_x[(i, lap)] = np.random.default_rng(job.seed * 31 + i * 7 + lap).uniform(hpx * 0.4, PW - hpx * 0.4)
                fr = cyc_t - lap
                cx = rain_x[(i, lap)]
                cy = -hpx + fr * (PH + 2 * hpx)
            # entering / leaving (for a cycle, each step zooms in quickly)
            if cyc is not None and step_start > job.start + 1e-3 and t - step_start < min(0.3, t_in):
                tr2 = transition(job.enter if job.enter != "cut" else "zoom", (t - step_start) / min(0.3, t_in), True)
            elif t - job.start < t_in:
                tr2 = transition(job.enter, (t - job.start) / t_in, True)
            else:
                tr2 = {}
            if job.exit != "none" and job.end - t < t_out:
                fo = (job.end - t) / t_out
                tr3 = transition(job.exit, fo, False)
                if job.exit == "burst":
                    burst_f = 1 - fo
                    tr3 = dict(alpha=max(0.0, 1 - burst_f * 6))
                tr2 = {**tr2, **{k: (tr2.get(k, 1.0) * v if k in ("sx", "sy", "alpha") else v) for k, v in tr3.items()}}
            for kk, v in tr2.items():
                if kk in ("sx", "sy", "alpha"):
                    tr[kk] = tr.get(kk, 1.0) * v
                elif kk in ("dx", "dy", "angle"):
                    tr[kk] = tr.get(kk, 0.0) + v
                else:
                    tr[kk] = v
            tile = render_tile(name, hpx, c, pals[name])
            place(layer, tile, cx + tr.get("dx", 0.0) * hpx, cy + tr.get("dy", 0.0) * hpx, tr, job.seed + i)
        bg = BACKDROPS[job.backdrop][1](w, h, base, None, st)
        if "meter" in job.overlays:
            lv = grid.level(t)
            first = next(iter(pals[job.motifs[0]].values()))
            mc = np.array(first[0] if isinstance(first, list) else first, float)
            top = h - lv * h * 0.95
            for y in range(h):
                if y >= top:
                    f = (h - y) / h
                    bg[y, :] = np.maximum(bg[y, :], (mc * (1 - f) + np.array([255, 255, 255]) * f) * 0.55)
        col, cov = reduce_layer(layer, w, h)
        img = bg * (1 - cov[..., None]) + col * cov[..., None]
        if "glow" in job.overlays:
            g = Image.fromarray(np.clip(col * cov[..., None], 0, 255).astype(np.uint8), "RGB")
            try:
                g = g.filter(ImageFilter.GaussianBlur(radius=(1.2, 2.4) if tall else 1.6))
            except Exception:  # noqa: BLE001  (older Pillow: one radius only)
                g = g.filter(ImageFilter.GaussianBlur(radius=1.6))
            img = np.maximum(img, np.asarray(g).astype(float) * 0.75)
        if "sparkle" in job.overlays and base.hit > 0.15:
            ys, xs = np.nonzero(cov > 0.5)
            if len(ys):
                pick = base.rng.choice(len(ys), size=max(1, len(ys) // 12), replace=False)
                for j in pick:
                    img[ys[j], xs[j]] = img[ys[j], xs[j]] * (1 - base.hit) + np.array([255, 255, 255]) * base.hit
        if "ripple" in job.overlays and base.n >= 0:
            ys, xs = np.mgrid[0:h, 0:w]
            mcx, mcy = anchors[0][0] / (aspect * SS), anchors[0][1] / SS
            d = np.hypot((xs - mcx) * aspect, ys - mcy)
            since_s = -math.log(max(base.hit, 1e-6)) * 0.16
            radius = since_s * max(w * aspect, h) * 1.4
            ring = np.exp(-((d - radius) / 1.6) ** 2) * max(0.0, 1 - since_s / 0.9)
            first = next(iter(pals[job.motifs[0]].values()))
            rc = np.array(first[0] if isinstance(first, list) else first, float)
            img = np.maximum(img, ring[..., None] * rc)
        if "snow" in job.overlays:
            if "fg" not in st:
                r = np.random.default_rng(job.seed + 17)
                st["fg"] = [(r.uniform(0, w), r.uniform(0, h), r.uniform(6, 12)) for _ in range(max(4, w * h // 120))]
            for x, y, v in st["fg"]:
                yy, xx = int((y + base.u * v) % h), int(x) % w
                img[yy, xx] = np.maximum(img[yy, xx], [235, 240, 255])
        if burst_f is not None:                       # the motif flies apart into sparks
            if not burst_started:
                burst_started = True
                ys, xs = np.nonzero(cov > 0.35)
                rr = np.random.default_rng(job.seed + 99)
                mcx, mcy = anchors[0][0] / (aspect * SS), anchors[0][1] / SS
                for j in rr.choice(len(ys), size=min(len(ys), 160), replace=False) if len(ys) else []:
                    vx = (xs[j] - mcx) * rr.uniform(0.8, 2.2) + rr.uniform(-1.5, 1.5)
                    vy = (ys[j] - mcy) * rr.uniform(0.8, 2.2) - rr.uniform(3, 10)
                    particles.append([float(xs[j]), float(ys[j]), vx, vy, col[ys[j], xs[j]].copy()])
            if burst_f * t_out < 0.11:                  # a flash on the hit itself, on frame one
                img = np.maximum(img, cov[..., None] * np.array([255, 255, 255]) * 0.9)
            dt = 1 / job.fps
            fade = max(0.0, 1 - burst_f) ** 0.6
            for pt in particles:
                pt[0] += pt[2] * dt
                pt[1] += pt[3] * dt
                pt[3] += 22 * dt
                xi, yi = int(round(pt[0])), int(round(pt[1]))
                if 0 <= xi < w and 0 <= yi < h:
                    hot = max(0.0, 1 - burst_f * 3)          # sparks start white-hot and cool to their colour
                    img[yi, xi] = np.maximum(img[yi, xi], (pt[4] * (1 - hot * 0.6) + 255 * hot * 0.6) * fade)
        frames.append(np.clip(img * job.level / 100.0, 0, 255).astype(np.uint8))
    recipe = {"tool": "lor_motifs", "motifs": job.motifs, "motion": job.motion, "enter": job.enter, "exit": job.exit,
              "backdrop": job.backdrop, "overlays": list(job.overlays), "arrange": job.arrange, "count": job.count,
              "cycle": job.cycle, "colors": {k: v for k, v in job.colors.items() if v},
              "text": WORD["text"] if "word" in job.motifs else None,
              "custom": [m for m in job.motifs if m not in BUILTIN]}
    save_gif(frames, out_path, job.fps, recipe)
    return recipe


def save_gif(frames, path, fps, recipe):
    imgs = [Image.fromarray(f, "RGB") for f in frames]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=int(1000 / fps), loop=0, disposal=1,
                 optimize=False, comment=json.dumps(recipe, separators=(",", ":")).encode())
    w, h = imgs[0].size
    print(f"{path}: {len(imgs)} frames x {int(1000 / fps)} ms = {len(imgs) / fps:.1f}s at {w}x{h}  "
          f"[{'+'.join(recipe['motifs'])} / {recipe['motion']}]")


def recipe_of(path):
    """The recipe a lor_motifs/lor_pixelart GIF was made with, or None."""
    try:
        c = Image.open(path).info.get("comment")
        return json.loads(c.decode() if isinstance(c, bytes) else c) if c else None
    except Exception:  # noqa: BLE001
        return None


# ----------------------------------------------------------------------------- catalog sheet
def catalog(size, out, aspect=None, scale=6, names=None):
    from PIL import ImageFont
    w, h = size
    tall = h >= 2 * w
    asp = aspect or (2.2 if tall else 1.0)
    names = names or sorted(MOTIFS)
    cell_w, cell_h = int(w * asp * scale), h * scale
    cols = min(len(names), 9 if tall else 6)
    rows = math.ceil(len(names) / cols)
    sheet = Image.new("RGB", (cols * (cell_w + 10) + 10, rows * (cell_h + 26) + 10), (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    g = Grid.build(0, 4, bpm=120)
    import tempfile
    WORD["stack"] = tall
    for i, name in enumerate(names):
        job = Job(motifs=[name], start=0.0, end=0.05, size=size, aspect=aspect, fps=20, backdrop="none")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "m.gif"
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                render(job, g, p)
            im = Image.open(p).convert("RGB")
        x, y = 10 + (i % cols) * (cell_w + 10), 10 + (i // cols) * (cell_h + 26)
        sheet.paste(im.resize((cell_w, cell_h), Image.NEAREST), (x, y + 16))
        d.text((x, y + 2), name, fill=(230, 230, 230), font=font)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"{out}: {len(names)} motifs at {w}x{h} (shown with strands {asp:.1f}x wider than lights)")


# ----------------------------------------------------------------------------- command line
BUILTIN = set(MOTIFS)         # the shared catalog; motifs added with --extra are a show's own


def load_extra(paths):
    """Run Python files that register more motifs with @motif (a show's own, one-off pictures)."""
    import importlib.util
    sys.modules.setdefault("lor_motifs", sys.modules[__name__])
    for i, path in enumerate(paths or []):
        spec = importlib.util.spec_from_file_location(f"lor_motifs_extra_{i}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="motifs, motions, enters/exits, backdrops, overlays")
    ls.add_argument("--json", action="store_true")
    ca = sub.add_parser("catalog", help="a contact sheet of every motif at one prop size")
    ca.add_argument("--size", default="16x75")
    ca.add_argument("--aspect", type=float)
    ca.add_argument("--only", help="comma-separated motif names")
    ca.add_argument("--out", required=True)
    r = sub.add_parser("render", help="render a motif combination to a GIF timed to the song")
    r.add_argument("motif", help="motif name, or several separated by commas (alternated, or one per --cycle step)")
    r.add_argument("--start", type=float, required=True)
    r.add_argument("--end", type=float, required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--analysis", help="song.analysis.json (beats and bars); else --bpm from --start")
    r.add_argument("--bpm", type=float, default=120.0)
    r.add_argument("--on", default="beat", choices=["beat", "8th", "16th", "bar", "2bars"],
                   help="the grid the motion and the motif's own animation step on")
    r.add_argument("--hits", help="comma-separated song times to step on instead (shouts, hits, chugs)")
    r.add_argument("--size", default="16x75", help="WIDTHxHEIGHT of the prop buffer")
    r.add_argument("--aspect", type=float, help="how much wider a buffer cell is than tall (tree 2.2, matrix 1)")
    r.add_argument("--motion", default="hold", choices=sorted(MOTIONS))
    r.add_argument("--amp", type=float, default=12.0, help="sway/swing angle in degrees")
    r.add_argument("--step", type=float, default=60.0, help="tick: degrees per step")
    r.add_argument("--reverse", action="store_true", help="across: right to left")
    r.add_argument("--enter", default="cut", choices=ENTERS)
    r.add_argument("--enter-time", type=float)
    r.add_argument("--exit", default="none", choices=EXITS)
    r.add_argument("--exit-time", type=float)
    r.add_argument("--backdrop", default="none", choices=sorted(BACKDROPS))
    r.add_argument("--overlay", default="", help="comma list: " + ", ".join(OVERLAYS))
    r.add_argument("--colors", help="new colours for the motif's roles, in order (red,white) or by role (ball=ice blue)")
    r.add_argument("--stripe-colors", default="red,white", help="backdrop stripes")
    r.add_argument("--count", type=int, default=1)
    r.add_argument("--arrange", default="single", choices=["single", "stack", "row", "scatter", "rain"])
    r.add_argument("--stagger", action="store_true", help="instances move out of step (default: all together)")
    r.add_argument("--cycle", help="show the next motif on each bar, 2bars, 4bars, beat or every N s (e.g. 2.5s)")
    r.add_argument("--scale", type=float, default=1.0)
    r.add_argument("--y", type=float, help="vertical centre as a fraction of the height (0 = top)")
    r.add_argument("--text", default="JOY", help="word: the text (A-Z, 0-9, ! * -)")
    r.add_argument("--row", action="store_true", help="word: letters in a row even on a tall prop")
    r.add_argument("--type-on", action="store_true", help="word: one more letter lights on each event")
    r.add_argument("--level", type=float, default=100.0, help="overall brightness %%")
    r.add_argument("--seed", type=int, default=1, help="change for a different scatter, rain or sparkle")
    r.add_argument("--fps", type=int, default=FPS)
    s = sub.add_parser("sheet", help="contact sheet of a GIF sampled by time")
    s.add_argument("gif")
    s.add_argument("--out", required=True)
    s.add_argument("--count", type=int, default=8)
    s.add_argument("--scale", type=int, default=5)
    for sp in (ls, ca, r):
        sp.add_argument("--extra", action="append", help="a .py file that adds motifs with @motif (repeatable)")
    a = ap.parse_args(argv)
    load_extra(getattr(a, "extra", None))

    if a.cmd == "list":
        if a.json:
            print(json.dumps({"motifs": {k: {"desc": v["desc"], "roles": v["colors"], "tags": v["tags"]}
                                         for k, v in MOTIFS.items()},
                              "motions": {k: v[0] for k, v in MOTIONS.items()}, "enters": ENTERS, "exits": EXITS,
                              "backdrops": {k: v[0] for k, v in BACKDROPS.items()}, "overlays": OVERLAYS}, indent=1))
            return
        print("MOTIFS (colour roles in order; override with --colors)")
        for k, v in sorted(MOTIFS.items()):
            print(f"  {k:18} {v['desc']}\n  {'':18} roles: {', '.join(f'{r}={c}' for r, c in v['colors'].items())}"
                  f"   tags: {', '.join(v['tags'])}")
        print("\nMOTIONS (--motion; --on picks the grid they step on)")
        for k, v in MOTIONS.items():
            print(f"  {k:10} {v[0]}")
        print(f"\nENTER  {', '.join(ENTERS)}\nEXIT   {', '.join(EXITS)}")
        print("\nBACKDROPS (--backdrop)")
        for k, v in BACKDROPS.items():
            print(f"  {k:10} {v[0]}")
        print("\nOVERLAYS (--overlay a,b)")
        for k, v in OVERLAYS.items():
            print(f"  {k:10} {v}")
        return
    if a.cmd == "sheet":
        import lor_pixelart
        lor_pixelart.main(["sheet", a.gif, "--out", a.out, "--count", str(a.count), "--scale", str(a.scale)])
        return
    if a.cmd == "catalog":
        w, h = (int(v) for v in a.size.lower().split("x"))
        catalog((w, h), a.out, a.aspect, names=a.only.split(",") if a.only else None)
        return

    w, h = (int(v) for v in a.size.lower().split("x"))
    WORD["text"] = a.text.upper()
    WORD["stack"] = (h >= 2 * w) and not a.row
    WORD["type_on"] = a.type_on
    hits = [float(x) for x in a.hits.split(",")] if a.hits else None
    grid = Grid.build(a.start, a.end, a.analysis, a.bpm, a.on, hits)
    job = Job(motifs=[m.strip() for m in a.motif.split(",") if m.strip()], start=a.start, end=a.end, size=(w, h),
              aspect=a.aspect, motion=a.motion, amp=a.amp, step=a.step, direction=-1 if a.reverse else 1,
              enter=a.enter, enter_time=a.enter_time, exit=a.exit, exit_time=a.exit_time, backdrop=a.backdrop,
              overlays=tuple(x.strip() for x in a.overlay.split(",") if x.strip()), colors=parse_colors(a.colors),
              stripe_colors=tuple(a.stripe_colors.split(",")), count=a.count,
              arrange=a.arrange if (a.count > 1 or a.arrange in ("rain", "scatter")) else "single",
              cycle=a.cycle, stagger=a.stagger, scale=a.scale, y=a.y, level=a.level, seed=a.seed, fps=a.fps)
    for o in job.overlays:
        if o not in OVERLAYS:
            raise SystemExit(f"unknown overlay {o!r}: {', '.join(OVERLAYS)}")
    render(job, grid, a.out)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
