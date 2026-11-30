---
name: lightorama-sequencer
description: Create, edit and preview Light-O-Rama S6 light shows (.loredit) from a layout (.lorprev), a song and creative direction. Use for a whole new show, fixing review notes, borrowing from shows the user likes (S6 or xLights files, videos), pictures and singing faces on props, reading an LOR layout, previewing a show without S6, and every job the Papa Russ app sends as a zip bundle.
---

# Light-O-Rama S6 show builder

This skill takes a layout, a song and creative direction and produces an S6 sequence that
opens in the LOR Sequencer, plus an HTML preview to check it. The creative choices live in a
**show plan** that a person can read (you write and edit it). Scripts handle everything
fiddly: the S6 XML, timing and safety.

Light-O-Rama (LOR) is a brand of Christmas light controllers. **S6** is version 6 of its
ShowTime software. Shows are built in its **Sequencer**, which saves them as `.loredit`
files and saves layouts (where every light is) as `.lorprev` exports.

The work is split into **jobs** (below). Each job has its own guide in `jobs/`. Read only the
guide for the job at hand, plus the references it names.

## Step 0: set up and self-test (every new environment, before anything else)

```bash
python scripts/selftest.py
```

It checks the Python packages and builds a tiny show from a fake layout and a click-track
song. Report the result to the user in one or two lines.
- **Required:** `lxml`, `pillow` (PIL) and `numpy`. If one is missing, try
  `pip install lxml pillow numpy`. If installing is impossible, tell the user which package
  is missing and stop.
- **ffmpeg** reads mp3/m4a songs. Without it, ask the user for a **WAV** copy of the song.
- **playwright** takes viewer snapshots, which is how you look at your work. If it's
  missing: `pip install playwright` then `python -m playwright install chromium` (it falls
  back to an installed Chrome or Edge). Only if no browser can run at all, use
  `lor_show.py storyboard`.

If your environment can't hand files back through a folder, give the user the outputs as
downloads. Use `-h` on any script for its options.

| script | job |
|---|---|
| `lor_bundle.py` | `open` the zip the app sends, `start` a bundle from loose files, record a `step`, `pack` the zip back to the app |
| `lor_new.py` | new empty sequence for a layout and song (exactly as S6 builds it) |
| `lor_audio.py` | beats, bars, sections, energy and accents; writes timing grids into the sequence |
| `lor_plan.py` | `targets` (what can be lit), `draft`, `compile` (plan → .loredit), `variety` (is the show repeating itself?) |
| `lor_show.py` | `build` an HTML viewer (house photo, lights, song); `snapshots` for you to look at |
| `lor_helper.py` | inspect, validate, and add single effects (pictures, presets, channel effects) |
| `lor_goby.py` | shows to go by: `study` an S6 or xLights show or video stills, `map` their props onto this house, `lift` a move from the user's own show |
| `lor_pixelart.py` | ready-made pixel-art story scenes for a mega tree or grid, timed to the song |
| `lor_motifs.py` | 26 Christmas pixel-art motifs with motions, backdrops, overlays and colours, at any prop size |
| `lor_lipsync.py` | singing faces: voice and lyrics → mouth shapes on face props, or a singing character on a tree or matrix |
| `lor_layout.py` | read a layout; `profile` (what the house has); `draw` all lights over the house photo |

## Hard rules

1. **Never write or rewrite .loredit XML yourself.** Only the scripts touch sequences. They
   back up to `_lor_backups/`, keep untouched parts byte-for-byte, re-parse before saving and
   refuse overlapping effects.
2. **Never edit the user's original files.** Build into new files, named as the job says.
3. **Inspect before you plan.** Prop names, groups, rows and matrix sizes come from the files
   (`lor_plan.py targets`, `lor_helper.py inspect --summary`), never from memory.
4. **Look before you hand over.** Build the viewer and look at snapshots of every section. Say
   plainly what the viewer can't promise (below).
5. S6 must have the sequence **closed** while scripts write to it.
6. **The user directs.** Their words for this show come first, then what they like
   (`house/house.json` "likes"), then shows they picked to go by, then
   `references/creative_direction.md` (the starting style when they haven't said). A show
   to go by never overrides something they said they don't want.
7. **Stop where the job says.** Steps marked *stop* in `jobs.json` are where you show the
   user something and wait for their OK. Run everything else without asking.

## How work arrives

**A zip from the Papa Russ app** ("… - for ChatGPT.zip"). The message names the job
("Job: fix my notes"). Run `python scripts/lor_bundle.py open "<the zip>"`: it unpacks the
zip, prints the job, its guide, the stops, the house, what was done before (the show's
bookmark, `show/show.json`), the notes, the shows to go by and anything missing. Follow the
job's guide. As you finish each step, record it (`lor_bundle.py step DIR --done tempo
--note "112 BPM, 6 sections, OK'd"`), so a new chat can pick the show up where you left off.
End by writing the new files into `DIR/out/` and running `lor_bundle.py pack DIR`. Hand the
user that one zip as a download. It's what the app opens.

**No zip** (an older version of the app, or a plain chat). Pick the job from the table and
follow its guide. If the user may want to continue in the app, `lor_bundle.py start DIR
--job <id> --seq ... --song ...` makes the same folder from the attached files, so the
bookmark and `pack` work as usual. Messages from the app before version 1.5 ask for loose
files by name: hand those back as the message asks.

| job | guide | when |
|---|---|---|
| `new-show` | `jobs/new-show.md` | a whole show from the layout, a song and what the user wants. Old message: "… build a new show." |
| `fix-notes` | `jobs/fix-notes.md` | review notes left in the viewer. Old message: "I reviewed my show …" |
| `change` | `jobs/change.md` | wishes without notes ("more sparkle in the chorus") |
| `more-like` | `jobs/more-like.md` | borrow a look or move from another show into this one |
| `variety` | `jobs/variety.md` | is the show repeating itself, or too like the user's other shows? |
| `picture` | `jobs/picture.md` | a picture or animation on a mega tree or matrix. Old message: "Make an animated picture …" |
| `sing` | `jobs/sing.md` | a singing face or a character on the tree. Old message: "Make a character sing …" |
| `s6-different` | `jobs/s6-different.md` | "It looked different in S6" |
| `setup` | `jobs/setup.md` | install or update this skill, run the self-test |

Old message "Start a new show from my old sequence …": a new show for another song is a new
show. Run `new-show`, using `lor_new.py from-sequence old.loredit --audio new.mp3` for an
empty base with the old setup, and the old show as a show to go by (`jobs/go-by.md`).

Shared pieces: `jobs/go-by.md` (studying shows to go by), `references/editing.md` (adding
single effects to a sequence), `references/plan_format.md` (show plans),
`references/show_patterns.md` (techniques), `references/fidelity.md` (what's verified in S6).

## What the viewer can and can't promise

- **Exact:** timing, which props and rows are lit, channel effects, dumb-RGB colours,
  intensity ramps, row regions, group spreading.
- **Close:** PictureXY, colour wash, countdown.
- **Approximate:** other motion effects (bars, spirals, meteors, ...) are lookalikes in the
  right colours and direction, not LOR's renderer.
- The viewer's side panel shows this for every effect. S6 playback is the final check. The
  first time a picture effect goes in, ask the user to confirm it shows in S6
  (`references/fidelity.md`).

## Out of scope (say so rather than improvising)

- Editing the layout itself (props, wiring, universes). The Papa Russ app has a layout editor
  (Profile → Your house → Edit layout, or Draw it on your photo) that writes a `.lorprev` for S6
  to import; point the user there or to S6 Preview Design. Never hand-write `.lorprev` XML.
- Writing xLights files. xLights shows can be studied as shows to go by, not edited.
- Separating several voices singing at once (a choir, a duet sung together).
- Raw DMX channel data, and live playback control.
