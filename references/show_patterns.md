# Show patterns: a vocabulary for directing light shows

This is a library of techniques that synchronized Christmas shows use: what to do at each
kind of moment in the music, how to compose the whole yard, and tricks for each kind of
prop. Each pattern says how to build it with this skill's plan keys (`plan_format.md`) and
which **dials** change its character.

**This is vocabulary, not a script.** The person you're working with is the director. These
patterns are here to (a) turn their vision into lights, and (b) suggest options when
they don't have a clear picture yet. A show built only from this page, with default
settings, will look like every other show. Use the patterns to *carry out* an idea that
came from the director or from the song itself.

## Contents

1. Start from the director, not from this page
2. Patterns by moment in the music
3. Composing the whole yard
4. Prop by prop
5. Transitions
6. Signature moves: one per song
7. Mistakes that read badly from the street
8. Keeping shows from looking alike
9. Where these came from

## 1. Start from the director, not from this page

Before choosing any pattern, find the show's **idea**. Do it in this order:

1. **What the director said.** Their words for this song always come first, along with
   their standing preferences (`creative_direction.md`). If they said "keep it calm" or
   "nothing blue", that beats any pattern here.
2. **What the song gives you.** Listen to the analysis and the lyrics for:
   - a **story or image**: a train, a sleigh ride, a silent night, a toy shop, a snowball fight;
   - **standout sounds**: bells, sleigh bells, a whistle, a choir entry, a guitar solo, a key change;
   - its **shape**: where it builds, where it drops, where it breathes, how it ends.
3. **What the yard can do.** Which props are strongest (`lor_plan.py targets`): a mega tree
   is a screen, arches are a rhythm section, a roofline is a frame.

If the director has no clear vision, **ask two or three short questions** before
drafting, and offer choices rather than open questions:
- "Should this one feel *cosy*, *magical*, *funny* or *big and loud*?"
- "Is there a picture you see for it? (a sleigh flying over, snow falling on a village,
  presents exploding...)"
- "Anything that must happen? (the tree flashes on the last note, the arches race on the
  chorus...)"

If they say "you choose", **pitch two different concepts in one line each** and let them
pick, for example: *"A: a midnight sleigh ride: dark blue and white, the sleigh crosses the
tree, the arches gallop on the sleigh bells. B: a toy shop coming alive: red and gold, the
nutcracker marches on the drum, presents burst at the chorus."* Build the one they choose.
Two pitches make sure the director is choosing, not just accepting what they're given.

Write the chosen idea at the top of the beat sheet in one sentence ("A snowy village
falls asleep, then wakes up for the party"). Every pattern you pick should serve it.

## 2. Patterns by moment in the music

Use `lor_audio.py` sections, energy and accents to find these moments, then confirm them by
ear and against the lyrics.

### Intro and opening

| pattern | how (plan keys) | dials |
|---|---|---|
| **Out of darkness**: start dark (or very dim) and bring props in one family at a time as instruments enter | a cue per family with its own `start`; `fade` `from 0 to 60`; motion props `intensity [0, 80]` | order of entry (follows the instruments), time between entries |
| **The single light**: one prop alone (the star, one window, a candle picture) before anything else | one target, `hold`, low intensity; picture `candle` or `bethlehem` | which prop, its colour |
| **Count-in**: props light on the four count-in beats, building | `rhythm: chase`, `every: beat` (one cue per beat with a larger `width` each time), or `ramp [20, 100]` | direction (left to right, bottom up) |
| **Curtain up**: a wipe reveals the yard on the first downbeat | `rhythm: wave`, `sweep` about one bar, `order: left_to_right` | sweep length, direction |

### Verse (steady, story-telling)

| pattern | how | dials |
|---|---|---|
| **Pulse and hold**: one family keeps the beat, everything else holds a calm colour | one cue `rhythm: pulse` `every: beat`; others `hold` at 50 to 70 % | which family keeps time, how bright the bed is |
| **Follow the voice**: the lead family moves with the vocal phrases, not the drums | `marks` taken from the phrase starts; `every: <mark set>` | which props "sing" |
| **Call and response**: the left side answers the right, phrase by phrase | two cues with `start`/`end` per phrase, or `rhythm: alternate` `every: bar` | split (left/right, front/back, high/low) |
| **A gentle story picture** on the tree with a slow payoff | picture cue (`pixel_art.md`, `motif_catalog.md`) | the image and its payoff |

### Pre-chorus and build

| pattern | how | dials |
|---|---|---|
| **Speed-up**: a chase goes from beats to eighths to sixteenths | split into cues `every: beat` then `8th` then `16th` (phase is song-wide, so it stays in step) | where each doubling lands |
| **Rising fill**: props or rows fill from the bottom up across the build | `preset: blend_up` or `garland_up`, `ramp [30, 100]` | colour of the fill, speed |
| **Gathering**: more props join every bar until the whole yard is in | one cue per family with staggered `start` on bar lines | order (outside in, back to front) |
| **The breath**: everything drops out on the beat before the chorus | end the build cues a beat early; nothing in the gap | length of the gap (one beat to one bar) |

### Chorus, drop, peak

| pattern | how | dials |
|---|---|---|
| **Everything on, together**: the whole yard on a shared look | all families `pulse` or `wash` on the same palette | the palette (the song's brightest), how much moves |
| **Hit the hits**: big flashes only on the strongest accents | top-level `accents` with `min_strength` 1.0 or more, short `length` | which props flash (rooflines and the tree read best) |
| **Bursts**: fireworks or a present bursting on the tree exactly on the hit | `preset: fireworks`; `lor_pixelart.py render fireworks --hits`; motifs `--exit burst` | burst colours, timing |
| **Whole-house wave**: a colour wave rolls across the yard on each bar | `rhythm: wave`, `sweep: 1.4`, `every: bar`, `order: left_to_right` | direction, colour per wave (`cycle_colors`) |
| **Return with a twist**: the second chorus is chorus 1 plus one new element (a new colour, a faster chase, a new picture) | copy the chorus cues; change one thing | what changes (never nothing) |

### Breakdown, bridge, dialogue

| pattern | how | dials |
|---|---|---|
| **Strip back**: two families, slow looks, about 60 % (never black; see `creative_direction.md`) | `hold`, `twinkle`, `intensity 60` | which two families, slow motion speed |
| **Spotlight solo**: the prop that matches the solo instrument carries it alone (the tree for a guitar solo, the bells for a bell break) | one target with `every: <mark set of the notes>` | which prop is the "instrument" |
| **Slow to a stop**: a chase whose steps spread out until it stops | a mark set with growing gaps (`plan_format.md`, speed changes) | how long the slowdown takes |

### Key change, final chorus

| pattern | how | dials |
|---|---|---|
| **New colour for the new key**: the palette shifts up (red/green to gold/white) on the key change | a new palette for the last sections | the new palette |
| **Bring back everything**: the motifs of the show return together, one last time | reuse the show's own pictures and moves, faster or brighter | what returns |

### Ending

| pattern | how | dials |
|---|---|---|
| **Last note flash**: one full white or palette flash on the final hit, then out | a short `pulse` on everything at the last accent | colour, how long it fades |
| **Fade to the star**: props go out one family at a time; the star or tree top stays last | staggered `fade` `from 100 to 0`; picture ends on the star | order of leaving |
| **Something leaves**: a sleigh or a taillight climbs away up the tree | motifs `--motion climb` or `across`; `lor_pixelart.py render taillight` | what leaves, direction |
| **Button**: the yard ends on the same look it started with (a frame for the show) | reuse the intro cue | which look |

### Instrument and sound mapping (any section)

A widely used approach is to treat props like sections of an orchestra: give each family
a *job* tied to a sound, and keep that job all song so the audience learns it.

| sound | props that suit it | how |
|---|---|---|
| kick drum / downbeats | floods, rooflines, bushes | `pulse` on `beat` or `bar` |
| snare / claps | windows, mini trees | `pulse` on the backbeat (a mark set of beats 2 and 4) |
| hi-hats / shakers / sleigh bells | twinkle on stakes or mini trees; fast chases | `twinkle`, or `chase` on `8th`/`16th` |
| bells, glockenspiel | stars, snowflakes, a bell picture | `every: <mark set of bell hits>` |
| bass line | arches (a bouncing chase) | `chase` along each arch on the bass notes |
| lead vocal | the tree or matrix (a picture, or `--overlay meter`), or the windows | follow phrases, not beats |
| choir / strings / pads | slow washes on big groups | `hold` with `intensity` ramps |
| brass hits, stabs | rooflines and the tree, all at once | `accents` |

## 3. Composing the whole yard

- **Contrast beats complexity.** Quiet parts sparse, loud parts full. Darkness is part of
  the palette: not every light has to be on, and a dark gap before a hit makes the hit.
- **One focal point at a time.** The eye goes to the brightest, fastest thing. When the
  tree tells a story, keep the rest of the yard calm and supporting.
- **Depth.** Brighter, busier props in front; softer, slower ones behind (the house
  outline as a frame, the yard props as the action).
- **Symmetry and mirroring.** Mirror the left and right of the yard on big moments (chase
  from the centre out, or from both ends in) and break the symmetry in verses.
- **Group by job, not by location.** Families (all arches, all mini trees) do one job
  together. Location gives you direction (left to right, front to back).
- **Movement means something.** Every chase goes somewhere for a reason: toward the tree on
  a build, outward on a burst, in the direction the sleigh flies.
- **Watch from the street.** Judge it from where the audience stands (the viewer's house
  photo), not from the sequencer grid.

## 4. Prop by prop

**Mega tree / matrix (the screen).** Pictures carry the story (`pixel_art.md`,
`motif_catalog.md`). Between pictures, the classics: spirals (`spiral_left` and
`spiral_right`, both directions layered on two rows for a lattice), `meteors_down` for
falling snow or sparks, `blend_up` for building energy, `ripple` from the centre on a hit,
`bars` for a barber pole. xLights' **Shockwave** (a ring that expands on each timing mark)
and **Fan/Galaxy** (blades or spiral arms rotating) are popular on trees: here, a picture
with `--overlay ripple` gives the shockwave, and a motif with `--motion spin` or a
`peppermint` gives a rotating fan. A **level meter** that follows the music
(`lor_motifs.py ... --overlay meter --analysis`, from the song's loudness) is a
crowd-pleaser for a solo or a whistle.

**Arches.** Natural rhythm keepers: chase *along* each arch on the beat (a bouncing ball),
or *across* the set of arches (one arch per beat) with `rhythm: chase` and
`order: left_to_right`. Alternate colours on alternate arches. A set of arches makes a
great **tunnel**: chase toward the house on a build.

**Rooflines and outlines.** They frame the house: keep them involved and acting together
(`creative_direction.md`). Moving trim (`blend_left`/`blend_right`, train tracks with
`bars` and black gaps) beats blinking trim. Accents on rooflines (a white flash on the
biggest hits) read from far away. Check the wiring direction before choosing a direction word.

**Mini trees, bushes, stakes.** The rhythm section: alternate left and right on the beat,
chase across in eighths during builds, all flash on punches. Random twinkle (`rhythm: random`,
`share 0.3`) for sleigh bells and shakers.

**Snowflakes, spinners, stars.** Spin their arms with `rhythm: spin` and `rows` (one arm
per step); a propeller (opposite arms) or a flipping star (alternate arms) for variety.
Keep every flake in phase (song-wide phase does this). Flakes that light *one at a time*
across the yard make a good "travelling" look.

**Floods.** Wash the house in the section's colour; they set the mood cheaply. Change them
on section boundaries, not on beats.

**Windows.** Small stages: a chase across windows reads like a choir line; windows lit one
by one tell "the house wakes up".

**Singing faces** sing the lead vocal: mouth shapes lined up with the lyrics on face props, or
a singing character on the tree (`references/singing_faces.md`). Use one as a featured
moment (the chorus, a spoken intro), and let the yard answer it.

## 5. Transitions

- **Crossfade** looks on alternating rows with about a bar of overlap (`plan_format.md`).
- **Cut on the downbeat** for big changes: the change *is* the hit.
- **Wipe** the new look across the yard with `rhythm: wave` as the section changes.
- **Hand off**: the old look shrinks to one prop while the new one starts elsewhere.
- **Blackout gap**: one beat of darkness before a chorus. Use it once or twice per song.
- Pictures: one effect per picture (never split), and fade the neighbours around it.

## 6. Signature moves: one per song

What people remember is usually one moment that belongs to that song. Find it in the music
and build something just for it. Examples of the *kind* of thing (don't reuse these as-is):
- every "hot hot" turns the trim red and makes flames leap up the tree;
- the sleigh bells drive a random twinkle that stops dead when the bells stop;
- the whistle's loudness drives a level meter on the tree (`--overlay meter`);
- the choir's entry is the only moment all year that every light is white;
- the drum fill rolls a chase around the house exactly in time with the drum hits.

Use `marks` for the exact moments (from the audio, measured onsets, or the lyrics), and
keep the move for its moments only so it stays special.

## 7. Mistakes that read badly from the street

- Maximum brightness and fast movement for the whole song: nothing stands out, and it's tiring.
- Changing the look on every beat: it reads as noise. Change looks on bars; pulse on beats.
- Random flashing with no musical reason.
- Everything chasing at high speed at once ("too much chasing").
- Long blackouts in quiet parts (they read as "the show broke").
- One trick for the whole song, however good it is.
- Rooflines chopped into sections that blink against each other.
- Pictures with fine detail near the squeezed top of a tree, or too slow to recognise.
- Directions that fight the wiring (a "left" that moves right on one roofline and left on another).
- A purchased-sequence look: effects that ignore this yard's geometry. Always look at the
  viewer from the street view.

## 8. Keeping shows from looking alike

Before handing over, check the show against these:

1. **The idea is this song's.** The one-sentence concept names something in *this* song
   (its story, a sound, a lyric). If it could describe any song, rethink it.
2. **At least one signature move** built for this song (section 6).
3. **At least one picture made for this song**: a recoloured, re-timed or newly drawn
   motif (`motif_catalog.md`, `--extra`), not only stock scenes at default settings.
4. **Turn two dials on every borrowed pattern**: colour, speed, direction, timing grid,
   which props, entry order. A pattern used as-is is a template.
5. **Palette from the song**, not a default: a cold song in ice blue and white, a toy-shop
   song in red and gold, a sacred song in warm white and gold.
6. **Across a playlist**, each song gets its own lead prop, palette and signature move.
   Run `lor_plan.py variety plan.json --against other_song/plan.json`.
7. **Run `lor_plan.py variety plan.json`** and read its notes. They are prompts, not
   rules: if the director asked for something, keep it.

## Past shows

Write-ups of shows built with this skill, with what the director liked and what didn't
read, are in `references/shows/` (for example the rock-and-roll Santa show,
`shows/santa_claus_is_back_in_town/`). Use them for ideas and lessons, not as templates.

## 9. Where these came from

Gathered November 2026 from web research and this project's own shows:

- **Our own shows:** the Polar Express / Hot Chocolate medley feedback (`creative_direction.md`,
  `pixel_art.md`) is the source of the train-track trim, the spinning snowflakes, "never dark
  in quiet parts" and the picture rules. The "Santa Claus Is Back In Town" show
  (`shows/santa_claus_is_back_in_town/`) gave the swaying house, flashes as one move across
  the house, matching the tree picture to the instrument you hear, and "don't echo the cone".
- **xLights manual** (effect pages for Shockwave, Galaxy, Fan, Curtain, Morph, Marquee,
  VU Meter and others; manual.xlights.org): which effects suit mega trees, matrices,
  arches and whole-house groups; Shockwave and VU Meter can fire on a timing track; Curtain
  can mask another effect to reveal it; two spirals in opposite directions layered on a
  mega tree.
- **Light-O-Rama and hobby forums** (forums.lightorama.com, auschristmaslighting.com):
  follow the vocals when a song has them and the beat when it doesn't; check that a simple
  bars effect travels the right way on the real tree before trusting a sequence.
- **Hobby guides** (several beginner guides to pixel shows): contrast between calm and
  energetic sections, strategic darkness, brighter props in front and softer ones behind,
  watching from the street, grouping props by job instead of location, and props mapped to
  instruments (kick to rooflines, hi-hats to windows, rising synths to the tree).
- **Famous displays** (Carson Williams' 2004 "Wizards in Winter" display, 88 LOR channels;
  Richard Holdman's "Amazing Grace" display): public write-ups give channel counts and
  history, not techniques, so nothing here is copied from them.
- The rest (count-ins, call and response, the breath before the chorus, key-change palette
  shifts, endings) is common practice in synchronized shows and music staging, written
  here in this skill's terms.
