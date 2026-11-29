# Motif catalog: Christmas pixel art for trees and matrices

`scripts/lor_motifs.py` holds a catalog of common Christmas things drawn as pixel art, plus
the pieces to animate them. Every motif works on any pixel prop: a 16 × 75 mega tree, a
24 × 100 tree, a 40 × 20 matrix, a 60 × 12 sign. The ready-made story scenes in
`lor_pixelart.py` (the train, cocoa, fireworks, and the rock-and-roll Santa pack: see
`pixel_art.md`) are still there. The
catalog adds a vocabulary to build *new* scenes from.

![every motif on a 16 x 75 tree](motif_catalog_tree.png)

(`motif_catalog_matrix.png` shows them on a 40 × 20 matrix. Make your own sheet at the
prop's real size: `lor_motifs.py catalog --size WxH --out look.png`.)

## A picture is a combination, not a stock image

```
motif(s) × motion × enter/exit × backdrop × overlays × colours × timing grid × arrangement
```

| dial | options | what it changes |
|---|---|---|
| **motif** | angel, bell, bethlehem, candle, candy_cane, drum, gift, gingerbread, gingerbread_house, holly, mitten, moon, nutcracker, ornament, penguin, peppermint, reindeer, santa_hat, sleigh, snowflake, snowman, star, stocking, tree, word (`--text`), wreath | the subject. Several separated by commas alternate, or take turns with `--cycle` |
| **motion** | hold, pulse, bounce, sway, swing, spin, tick, shake, flash, across, float, flip, climb, zoom | how it moves |
| **--on** | beat, 8th, 16th, bar, 2bars, or `--hits t1,t2,...` | what the motion and the motif's own animation step on |
| **enter / exit** | cut, fade, zoom, drop, rise, wipe, sparkle, spin / none, fade, zoom, drop, rise, wipe, sparkle, burst | how it arrives and leaves |
| **backdrop** | none, night, stars, snow, aurora, stripes, glow | the world behind it |
| **overlays** | sparkle, ripple, snow, glow, meter | extra life on top |
| **colours** | `--colors red,white` (roles in order) or `--colors ball=ice blue,band=silver` | every motif's parts are named roles, so it can wear this song's palette |
| **arrangement** | `--count N --arrange stack / row / scatter / rain`, `--stagger` | one hero, a column, a crowd, or a downpour |
| **size and place** | `--scale`, `--y` | how big and where |
| **variation** | `--seed` | a different scatter, rain or sparkle pattern |

`lor_motifs.py list` prints every option with a description and each motif's colour roles.

Motifs have small animations of their own, driven by the timing grid: the star flares, the
candle flickers, the drum sticks strike, the reindeer's nose glows, the nutcracker's jaw
drops, the wreath's lights chase, the candy cane's stripes roll, the gift's lid lifts. Pick
a motion that works *with* that (a drum doesn't need to bounce; its sticks already hit).

## How to choose (from the director's vision, not this page)

1. Start from the idea for the song (`show_patterns.md`, section 1) and its imagery: what's
   in the lyrics, the title, the story you agreed on?
2. Pick the motif that *is* that image. If the catalog doesn't have it, **draw it** (below).
   A song about a lamp-lit city deserves a lamp post, not a generic star.
3. Pick a motion that matches the music's feel at that moment: calm (hold, float, sway),
   rhythmic (pulse, bounce, tick, flash), building (swing gets harder, shake), travelling
   (across, climb).
4. Give it this song's colours with `--colors`.
5. Give it a payoff timed to the music: an exit `burst` on the hit, a `--cycle` that changes
   on each bar of the chorus, a `--type-on` word that finishes on the last syllable.
6. Look at it: `lor_motifs.py sheet art/x.gif --out look.png`, then in the viewer.

### Starting points by moment

Twist at least two dials on any of these before using it (see "Keeping shows apart").

| moment | idea | example |
|---|---|---|
| quiet intro, sacred song | a lone light that breathes | `candle --backdrop night`, `bethlehem --enter fade --enter-time 2` |
| verse that tells a story | the story's object, gently alive | `snowman --motion sway --backdrop snow`, `gingerbread_house --backdrop stars` |
| groove on the beat | something that clicks on each beat | `drum` (sticks hit), `nutcracker --motion bounce`, `snowflake --motion tick` |
| sleigh bells / shakers | lots of small things | `snowflake,star --count 8 --arrange rain --on 8th` |
| build | tension that grows | `gift --motion shake` (shakes harder as it goes), `bell --motion swing` (swings harder) |
| the drop / chorus | a burst or a parade | `gift --exit burst`, `star,bell,ornament,tree --cycle bar --overlay ripple` |
| lyric hook | the word itself | `word --text "HO HO HO" --type-on --on beat` |
| solo / whistle | the music made visible | `--overlay meter --analysis song.analysis.json` under any motif |
| travelling music | something crossing | `sleigh --motion across` (wide props), `reindeer --motion climb` |
| ending | something leaving or settling | `star --exit fade --exit-time 3`, `sleigh --motion climb --exit fade` |

### Imagery map: songs and themes to motifs

| theme | motifs |
|---|---|
| Santa, sleighs, reindeer ("Jingle Bells", "Here Comes Santa Claus", "Up on the Housetop") | sleigh, reindeer, santa_hat, gift, stocking, bell |
| sacred ("Silent Night", "O Holy Night", "Joy to the World") | bethlehem, star, angel, candle, word (PEACE, JOY, NOEL) |
| winter and snow ("Let It Snow", "Winter Wonderland", "Frosty") | snowflake, snowman, mitten, penguin, moon, backdrop snow or aurora |
| sweets and toys ("Nutcracker", "Toyland", "Jingle Bell Rock") | nutcracker, drum, candy_cane, peppermint, gingerbread, gingerbread_house |
| home and hearth ("Have Yourself a Merry Little Christmas", "I'll Be Home") | wreath, stocking, tree, candle, gingerbread_house, backdrop glow |
| bells ("Carol of the Bells", "Silver Bells", "Jingle Bells") | bell (swing), drum, star (flash), ripple overlay |
| march and rhythm ("Little Drummer Boy", "Toy Soldiers") | drum, nutcracker, `tick` and `bounce` on the beat |

## Drawing a motif for this song (`--extra`)

When the song's image isn't in the catalog, draw one. It takes a few lines and then gets
every motion, backdrop, overlay, colour and timing option for free. See
`references/example_motif.py` (a lamp post for "Silver Bells"):

```python
from lor_motifs import motif

@motif("lamp_post", (8, 16), {"post": "silver", "lamp": "warm white"}, "A street lamp ...", ("city", "night"))
def lamp_post(p, c, pal):
    p.rect(3.5, 5.5, 4.5, 15.2, pal["post"])
    p.rect(3.0, 2.1, 5.0, 5.1, pal["lamp"], 0.6 + 0.4 * c.hit)   # glows on each beat
```

```bash
python $S/lor_motifs.py catalog --extra art/song_motifs.py --only lamp_post --size 16x75 --out look.png
python $S/lor_motifs.py render lamp_post --extra art/song_motifs.py --backdrop snow --start ... --end ... --out art/lamp.gif
```

Keep a show's own motifs in its folder (`art/song_motifs.py`) and hand the file over with
the show. If a motif proves itself across shows and the user likes it, offer to add it to
the catalog in `lor_motifs.py`.

Drawing rules (they come from what reads on real trees, `pixel_art.md`):
- **Bold shapes, few details.** Anything under one design unit disappears on a 16-strand tree.
- **Don't echo the cone.** Triangles and tall narrow shapes blend into a tree's outline;
  tilt them (the rock Santa show's guitar only read once it was slung diagonally).
- **Saturated colours on black.** Black is off; use `erase` to cut dark details (eyes,
  buttons) out of a lit shape. Dark colours (navy, brown) read as dim, so outline them
  with something brighter.
- **A payoff**: tie one part to `c.hit` (beats) or `c.k` (progress) so the picture does
  something musical.
- Also possible: a hand-drawn character grid (`lor_helper.py render-ascii`,
  `example_sprite.json`) or a photo or drawing (`lor_helper.py fit-image`).

## Sourcing art from elsewhere

All the motifs here are drawn in code for this project, so there are no licences to track.
Pixel art found online (asset stores, itch.io, OpenGameArt) usually comes with a licence,
and many forbid redistribution or need credit. Only bring in outside art when it's the
user's own, public domain, or CC0, and note the source next to the file. Never trace
characters from films, games or brands: draw generic Christmas things instead.

## Keeping shows apart

- **Never ship a catalog motif at its default settings in every show.** Recolour it to the
  song, change its motion and timing, or put it in a new arrangement.
- **One picture per show made for that song** (drawn with `--extra`, or a strongly
  customised combination).
- **Don't reuse a recipe across songs in one playlist** (same motif and motion).
  `lor_plan.py variety plan.json --against other/plan.json` reads the recipe written into
  every GIF and flags repeats.
- When a motif returns within a song, **develop** it: bigger, faster, a new colour, more
  of them. Don't just repeat it.

## Technical notes

- Motifs are drawn in their own design units and rendered supersampled in physical space,
  then reduced to the buffer. On a tree, `--aspect` (default 2.2 for tall buffers) keeps
  them in proportion; matrices default to 1.0. Thin lines are boosted so they stay bright.
- On a tall buffer, a single motif sits in the lower part, below the squeezed top. Words
  use the full height (stacked letters); use `--row` for a word across a wide prop.
- GIFs are 20 fps and made to play from `--start` to `--end`: place them as one
  `"picture"` cue over exactly that span (never split; a split GIF restarts).
- Motion phase is song-wide (taken from the analysis grid), so two pictures stepping on
  the beat stay in step, like the plan's own cues.
- Each GIF stores its recipe in a comment; `lor_plan.py variety` uses it.
