# Show plan format (`lor_plan.py compile`)

A plan is JSON that a person can read: song sections, each with cues, where a cue says
*what* lights do *how*. `lor_plan.py draft` writes one from the song analysis. You then
edit it to follow the creative direction and compile it.

```json
{
  "title": "Carol of the Bells",
  "analysis": "carol.analysis.json",
  "palettes": {"main": ["red", "white"], "accent": ["gold"], "ice": ["ice blue", "white"]},
  "aliases": {
    "windows": ["*Window*"],
    "big_trees": ["LOR Group-RGB Tree 16x50+Star"],
    "arches": ["LOR Group-RGB Arches"],
    "floods": ["*Flood*"]
  },
  "defaults": {"on_overlap": "skip", "length": 0.85},
  "sections": [
    {"start": "0:00", "end": "0:15.3", "label": "intro: soft, building",
     "cues": [
       {"targets": "windows", "type": "fade", "from": 0, "to": 70},
       {"targets": "big_trees", "preset": "twinkle", "colors": "ice", "intensity": [0, 80]}
     ]},
    {"start": "0:15.3", "end": "0:45.3", "label": "verse",
     "cues": [
       {"targets": "arches", "preset": "wash", "colors": "main", "rhythm": "pulse", "every": "beat"},
       {"targets": "windows", "type": "pulse", "rhythm": "chase", "every": "beat", "order": "left_to_right"},
       {"targets": "floods", "type": "on", "colors": ["red", "green"], "rhythm": "alternate", "every": "bar"}
     ]}
  ],
  "accents": [
    {"targets": "windows", "type": "pulse", "min_strength": 1.0, "length": 0.25}
  ]
}
```

## Top level

| key | meaning |
|---|---|
| `analysis` | Path to `lor_audio.py` output, relative to the plan. It supplies the beats, bars and accents. |
| `palettes` | Named colour lists. Built-in names are `classic`, `candy`, `icy`, `warm`, `patriotic`, `halloween` and `party`. `main` is the default for cues that don't name colours. |
| `aliases` | Your names for sets of targets. Values are prop or group names, or globs (`*Arch*`), and an alias may contain other aliases. |
| `defaults` | `on_overlap`: `skip` (default; warns and keeps the earlier effect), `replace` or `error`. `length`: the default lit fraction of each step. |
| `sections` | `{start, end, label, cues[]}`. Times are `m:ss.cc` strings or seconds. |
| `accents` | Cues fired on the song's strongest hits (`min_strength`, default 0.9; analysis strengths run 0–1.5), each lasting `length`. |

## Cue keys

| key | values | notes |
|---|---|---|
| `targets` | alias, name, glob, or a list | Faces are skipped unless `"include_faces": true` (and so is every part a `faces` entry uses). |
| `type` | `on`, `fade`, `pulse` (100→0 each step), `shimmer`, `twinkle` | For **channel** props (AC/traditional, dumb RGB). |
| `preset` | `wash`, `gradient`, `twinkle`, `bars`, `blend_up`, `blend_expand`, `meteors_down`, `meteors_up`, `spiral_left`, `spiral_right`, `lines`, `lines_across`, `ripple`, `garland_up`, `garland_down`, `garland_across`, or a learned one | For **pixel** props and groups. |
| `picture` | path to a PNG/GIF | Pixel props/groups. Embedded as PictureXY and stretched to the prop. Render it at the prop's size (`lor_helper.py inspect`). |
| `colors` | palette name or list | Dumb RGB uses one colour per step, cycling through the list. Motion effects get up to 5. |
| `intensity` | `80` or `[from, to]` | A ramp across each effect. |
| `from` / `to` | 0–100 | For `fade` and `pulse`. |
| `rhythm` | `hold` (default), `pulse`, `chase`, `alternate`, `random` | `hold` is one effect for the whole span. `pulse` hits all targets each step. `chase` lights one target per step, in `order` (`width` lights several at once). `alternate` swaps between odd and even targets. `random` lights a `share` of the targets each step. |
| `every` | `beat`, `half`, `bar`, `2bars`, or `"0.5s"` | Step size, from the analysis grid. |
| `length` | `0.85` (fraction) or `"0.3s"` | How long each step stays lit. |
| `order` | `file`, `left_to_right`, `right_to_left`, `bottom_to_top`, `top_to_bottom` | Uses each prop's position in the layout. |
| `row` | motion row name | Default: the first whole-prop row free at that time. |
| `start` / `end` | times | Override the section span for this cue. |
| `on_overlap` | `skip`, `replace`, `error` | Per cue. |

A cue can have both `type` and `preset`: channel targets use `type` and pixel targets
use `preset`. With only one given, pixel targets get `wash` and channel props get `on`.

## Signature moves (added for the first real show)

| key / value | what it does |
|---|---|
| top-level `"marks": {"chugs": [0.05, 0.23, ...], "hothot": [...]}` | Named lists of times (seconds or `m:ss.cc`) taken from the audio. `"every": "chugs"` steps on exactly those moments: train chugs, vocal shouts, hits. An inline list works too. |
| `"rhythm": "spin", "rows": ["Arm 1", ..., "Arm 6"]` | Each step lights the next motion row on every target. Snowflake arms become turning wheel spokes. `rows` also works with `chase`, `pulse` and the other rhythms. |
| `"ramp": [30, 100]` | Intensity grows (or fades) across the steps of the cue. Use it for "the train gets going" builds. |
| `"rhythm": "wave", "sweep": 1.4, "length": "0.7s", "order": "left_to_right"` | Starts each target when a wave crossing the yard reaches it, by real position. Use it for whole-house swells. |
| `"rows_by_target": {"Pixel Tree 1": "Effects 03", ...}` | A per-target row (for example the top rows, so a wave rides over the base looks). |
| `"cycle_colors": true` | Each step uses the next colour of the palette, for any preset. |
| `"preset": "fireworks"` | Bursts (option string from LOR's own NYE sequence). |
| `"preset": "blend_left"` / `"blend_right"` | Always-lit colour bands travelling along a prop (blended bars; same option form as LOR's observed `up,10,10,0`). |

**Phase is song-wide.** Steps count on the song's beat/bar grid (or the whole mark
list), not from each cue's start. So separate cues stay in unison: snowflakes that join
one at a time still show the same spoke, and a chase that resumes after a break carries on
where the song is.

**Speed changes:** `every` accepts `8th` and `16th` (beat subdivisions on the song-wide
grid) and any named mark set, so a mark set with growing gaps makes something slow to a
stop (snowflake wheels, a chase) while the phase stays shared across props.

**Groups of rows per step:** `rows` entries may be lists, e.g. opposite arms
`[["Arm 1","Arm 4"],["Arm 2","Arm 5"],["Arm 3","Arm 6"]]` (a propeller) or
`[["Arm 1","Arm 3","Arm 5"],["Arm 2","Arm 4","Arm 6"]]` (a star that flips).

**Own option string:** a cue can keep a preset's effect and set `"options"` itself, e.g.
`"preset": "blend_left", "options": "left,10,15,0"`. For bars and blended bars the speed
field is read as cycles x10 across the whole effect (xLights' reading; unverified in S6),
so a long effect with a small number moves slowly.

**Line props run along the string.** A Lines-* prop's effect buffer is one row in wiring
order, so direction words follow the wiring: `left` moves toward the first pixel and
`right` toward the last, and `up`/`down` do nothing on a line. Check where pixel 1 sits
before choosing (for example, a roofline wired right to left needs `right` to travel
right to left). Pictures on a line are one row too, with column 0 at the first pixel.

**Train-track chase (spaced groups):** `"preset": "bars"` with colours
`[c1, "black", c2, "black"]` and options `"<dir>,<repeats>,False,False,<cycles x10>,0"`.
Repeats × 4 bands sets the group size. To change speed without a jump, split the cue
into pieces that each move a whole number of group periods (cycles x10 = 10 × k /
repeats). Each piece then starts where the last one ended. Palette order is kept, so
black slots make the gaps.

**Swaying train tracks (back and forth on the beat):** give a stepped bars cue an
`"options_cycle"`: a list of option strings, or a per-target map, where step k uses entry
k (song-wide phase). Each step must move exactly one whole period so the next step starts
where this one ended: with `repeats` r, cycles x10 = 10 / r (r=10 → `1`, r=5 → `2`). Use
`"rhythm": "pulse", "length": 1.0`. Pick the direction word per prop from its wiring, so
every line moves the same physical way:
```json
{"targets": ["House L", "House R"], "preset": "bars", "colors": ["red", "black", "warm white", "black"],
 "rhythm": "pulse", "every": "beat", "length": 1.0, "row": "Effects 01",
 "options_cycle": {"House L": ["right,10,False,False,1,0", "left,10,False,False,1,0"],
                   "House R": ["left,10,False,False,1,0", "right,10,False,False,1,0"]}}
```

**Whole-house moves (flashes with a purpose):** a flash should travel as one move, never
as sections blinking. A *sweep* is a one-band bars effect per line (`[c, black x4]`,
cycles `8`, reps `1`) timed to the line's share of the house width, plus short washes on
the point props (verticals, windows, snowflakes) as the sweep reaches their x. A *burst*
is `H_expand` with the same palette from the roof peaks. Save "all at once" for the
two or three biggest hits.

**Moving trim instead of blinking trim:** `blend_left` / `blend_right` (blended bars) keep
a prop fully lit while colour bands travel along it. Direction follows each prop's pixel
order, so two rooflines drawn in opposite directions need opposite presets to move the same
way across the house. Check `lor_layout.py draw` or the viewer.

**Crossfades:** to flow from one look into the next on the same prop, alternate two rows
(for example Effects 01 / Effects 02). Overlap each look by about a bar, and ramp the
outgoing one `[100, 0]` and the incoming one `[0, 100]`. A picture (GIF) restarts if split,
so keep it as one effect and fade the other row around it.

**Pixel art on a tree** (full guide: `pixel_art.md`; ready scenes: `scripts/lor_pixelart.py`): a Tree 180 / matrix buffer is strands × lights per strand (for
example 16×75). Draw the GIF at exactly that size, with column = strand and the top row =
the top of the tree, and use a `"picture"` cue. The viewer shows it as the tree will.

**Layering:** put base looks on the first row ("Effects 01" or a snowflake's "All") and
accents (whistles, waves, shout flashes) on later rows. Later rows draw on top. Give
accents `"on_overlap": "replace"` when they must win.

## Design tips that read well on real houses

- **Contrast between sections** matters more than complexity. Keep quiet sections
  sparse: one or two prop families, low intensity, slow looks. Save "everything on"
  for the peaks.
- Use **groups** for pixel looks (one effect sweeps the whole family). Chase across
  separate props with `order: left_to_right`.
- Change the look on **bar** boundaries and pulse on **beats**. Changing on every beat
  reads as noise.
- Use 2–3 colours per section. A palette change is a cheap way to mark a new section.
- Use accents sparingly. White flashes on rooflines at `min_strength` 1.0 or higher
  land well.
- After compiling, look at viewer snapshots across all sections before handing over.
- Run `lor_plan.py variety plan.json` to catch a show that repeats itself (identical
  neighbouring sections, one look everywhere, one palette all song, reused pictures), and
  `--against` the other songs' plans to keep a playlist varied. More patterns to draw on:
  `show_patterns.md`.

## Singing faces (`faces`)

```json
"faces": [{"track": "song.mouth.json", "face": "face.json", "start": "0:12", "end": "2:40"}]
```

Puts a mouth track from `lor_lipsync.py make` on a face's props, using a face map from
`lor_lipsync.py faces` that the user has checked. Keys: `track`, `face` (a path or the map
inline; for a map holding several faces, add `"name"`), `start`/`end` (default: the track's
window), `intensity`, `on_overlap`. Ordinary cues leave every part named in the map alone.
See `references/singing_faces.md`.
