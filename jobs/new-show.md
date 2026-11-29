# Job: new-show (make a new show)

A whole show from the house's layout, a song and what the user wants. Steps (stops are where
you wait for the user's OK): **Your idea** (stop) → **What it'll borrow** (stop, only when the
bundle has shows to go by) → **Tempo check** (stop) → Build → Preview.

From the app, `job.json` "asks" holds the brief: feel, colours (and colours to never use),
props to feature, big moments, must-haves and things to avoid. `house/house.json` has the
layout, the house profile and what the user likes. That's the director's brief: build from
it. Where it's blank or says "surprise me", pitch two one-line concepts with the tempo report
and let them pick.

```bash
S=path/to/lightorama-sequencer/scripts
B="Song - for ChatGPT"                        # the unpacked bundle (lor_bundle.py open)
python $S/lor_new.py from-preview "$B/house/layout.lorprev" --audio "$B/show/song.mp3" --out base.loredit   # the layout file house.json names
python $S/lor_audio.py analyze "$B/show/song.mp3" --out song.analysis.json --write-grids base.loredit
python $S/lor_plan.py targets base.loredit
python $S/lor_plan.py draft base.loredit --analysis song.analysis.json --out plan.json --palette red,white,gold
#   ... edit plan.json to match the direction (below) ...
python $S/lor_plan.py compile plan.json --base base.loredit --out "$B/out/Song.loredit"
python $S/lor_helper.py validate "$B/out/Song.loredit"
python $S/lor_show.py build "$B/out/Song.loredit" --audio "$B/show/song.mp3" --out "$B/out/Song preview.html" --version v1
python $S/lor_show.py snapshots "$B/out/Song preview.html" --every 6s --out frames   # then view frames/contact_sheet.png
cp plan.json "$B/out/plan.json"; python $S/lor_bundle.py pack "$B"
```

1. **Your idea (stop).** Read what the user likes first: `house.json` "likes", or
   `references/creative_direction.md` if they haven't said (purpose in every movement,
   things moving together, the tree as the main screen, traditional colours). **The user is
   the director.** Find the show's idea with them (`references/show_patterns.md`, section 1):
   their words come first, then what the song gives you (story, standout sounds, shape). If
   they have no clear vision, ask two or three short either/or questions, or pitch two
   different one-line concepts and let them pick. Then write a **beat sheet** (the idea in
   one sentence on top, then one block per scene: time, music, story, and what the tree, trim,
   snowflakes and other props do) and get the go-ahead before building.
   `lor_bundle.py step B --done idea --set idea="..."`.
2. **What it'll borrow (stop, only with shows to go by).** Study each one (`jobs/go-by.md`)
   and say back, one line per show, what you'll take from it, and what you won't because the
   user doesn't want it. Wait for their OK. Record it: `--done go-by --set borrow="..."`.
3. **Tempo check (stop).** After `analyze`, report the tempo and the section list (times,
   labels, energy). The analysis is an estimate, and the user can correct a section time or
   the tempo before you build on it. It was tested on a click track (beats within 20 ms, all
   section changes found), but real songs vary. `--done tempo --set tempo=112`.
4. **Build: turn the direction into the plan.** The draft is a reasonable baseline: quiet
   sections sparse, peaks full, looks changing on bars, pulses on beats. Make it *this* song:
   - Colours: `palettes`, per section if the mood shifts. Never a colour they said to avoid.
   - Which families lead each section: the `targets` of each cue.
   - Energy: calm sections use `hold` and lower levels; peaks use `pulse` or `chase` on beats.
   - Signature moments: a **picture on the tree in nearly every scene** (`jobs/picture.md`),
     one **signature move** built for this song (a shout, a whistle, a drum fill: `marks`),
     `accents` on the big hits.
   - What you agreed to borrow from shows to go by, rebuilt on this song's beats and this
     house's props (`jobs/go-by.md`).
   - Borrow from `references/show_patterns.md` (patterns for each moment in the music, the
     whole yard, each kind of prop, transitions). It's vocabulary for the director's idea, not
     a template: turn at least two dials (colour, speed, direction, grid, props) on anything
     you borrow, and give each song its own palette, lead prop and at least one picture.
   - A **singing face** only when the director asks for one: `jobs/sing.md`. Otherwise faces
     stay dark.
   - Respect requests like "keep the tree on the whole song" or "nothing blue" exactly.
   Full format and design tips: `references/plan_format.md`.
5. **Compile, validate, look (Preview).** View `frames/contact_sheet.png` (each frame lists its
   time and how much of the yard is lit). Check that each section looks different from its
   neighbours, that the peaks are fuller and brighter than the verses, and that nothing
   important stays dark. Skipped-overlap warnings are normal; repeated `matches nothing`
   warnings mean an alias is wrong. Run `lor_plan.py variety plan.json` (add `--against` the
   other songs' plans in the same playlist) and act on what it flags, unless the director
   asked for it. Build the preview with `--version v1` and `--scenes scenes.json` (scene names
   from the beat sheet) so review notes say where they are.
6. **Hand over.** Into `out/`: the `.loredit` named as `job.json` "out" says, the preview
   `.html` and `plan.json`; then `pack`. Tell them to copy the song into
   `Documents\Light-O-Rama\Audio`, where S6 looks for it by file name. Re-running compile after
   plan edits is cheap, so offer changes.

**Starting from an existing sequence** for the same layout, with its setup kept (rows,
groups): `lor_new.py from-sequence old.loredit --audio new.mp3 --out base.loredit` removes all
effects and keeps the structure. The old show is then a show to go by, not a template.
