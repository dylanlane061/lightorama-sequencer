"""Example: a one-off motif drawn for one song ("Silver Bells": city sidewalks, lamp-lit streets).

The catalog in scripts/lor_motifs.py is shared vocabulary. When a song has imagery the catalog
lacks, draw a motif for that song in a file like this and pass it with --extra. It then works
with every motion, backdrop, overlay, colour override and timing option:

    python scripts/lor_motifs.py render lamp_post --extra references/example_motif.py \
        --motion hold --backdrop snow --overlay glow --start 30 --end 41 --analysis song.analysis.json --out art/lamp.gif
    python scripts/lor_motifs.py catalog --extra references/example_motif.py --only lamp_post,bell --out look.png

How to draw:
- box=(width, height) is your design grid. Draw in those units; the renderer keeps them in
  proportion on any prop (a tree's strands are about 2.2x wider apart than its lights).
- Pen methods: poly, ellipse, circle, rect, line (width in units), star, erase (cut a hole:
  unlit pixels read as dark details), clipped (draw only inside a shape).
- colours come from named roles, so --colors can recolour them per song.
- c is the timing context: c.u seconds since the picture started, c.k progress 0..1,
  c.hit (1 on each event, decaying), c.n event number, c.p phase to the next event,
  c.bar / c.barp / c.bar_hit for bars. Use them for a small payoff (a glow that swells on
  the beat, snow that piles up as c.k grows).
- Keep shapes bold: details under one unit vanish on a 16-strand tree. Look at it with
  `catalog --size 16x75` before using it.
"""
import math

from lor_motifs import motif


@motif("lamp_post", (8, 16), {"post": "silver", "lamp": "warm white", "snow": "white", "wreath": "green"},
       "A street lamp with a wreath; the lamp glows brighter on the events and snow gathers on its cap.",
       ("city", "night", "warm", "quiet"))
def lamp_post(p, c, pal):
    p.rect(3.5, 5.5, 4.5, 15.2, pal["post"])                        # the post
    p.rect(2.4, 14.8, 5.6, 16, pal["post"])                         # its foot
    p.rect(2.6, 1.6, 5.4, 5.6, pal["post"])                         # lantern frame (add --overlay glow for a halo)
    glow = 0.6 + 0.4 * c.hit + 0.08 * math.sin(c.u * 7)
    p.rect(3.0, 2.1, 5.0, 5.1, pal["lamp"], min(1.0, glow))          # the light itself
    p.poly([(2.0, 1.8), (4, 0.4), (6.0, 1.8)], pal["post"])          # roof
    pile = 0.2 + 0.7 * c.k                                           # snow piles up on the roof
    p.ellipse(4, 0.9 - pile * 0.3, 2.2, pile, pal["snow"])
    p.circle(4, 8.6, 1.5, pal["wreath"])
    p.erase(lambda q: q.circle(4, 8.6, 0.7, (1, 1, 1)))
    p.circle(4, 9.9, 0.4, (255, 20, 10))
