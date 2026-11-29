# Job: picture (picture on the tree or matrix)

A picture or animation drawn at a pixel prop's exact size, timed to the song. Only for houses
with a pixel tree or a matrix (`house.json` profile: "trees", "matrices", with sizes). Steps:
Pick the picture → **See it first** (stop) → Put it in the show.

`job.json` "asks" has the prop ("prop"), what it should show ("what") and when ("when").
Read `references/pixel_art.md` first (canvas, the squeezed top, aspect, what lands), then
`references/motif_catalog.md`.

**Motif catalog** (any pixel prop, any size): 26 Christmas motifs (star, ornament, candy cane,
sleigh, reindeer, nutcracker, angel, words like JOY...) combined with a motion, an entrance and
exit, a backdrop, overlays, this song's colours and a timing grid. Choose the combination from
the director's idea; draw a new motif for the song with `--extra` when the catalog doesn't have
its image (`references/example_motif.py`).

```bash
python $S/lor_motifs.py list
python $S/lor_motifs.py catalog --size 16x75 --out look.png          # every motif at the prop's size
python $S/lor_motifs.py render ornament --motion swing --colors "ice blue,white,silver" --backdrop stars \
    --overlay sparkle --exit burst --start 41.0 --end 51.5 --analysis song.analysis.json --size 16x75 --out art/ornament.gif
python $S/lor_motifs.py sheet art/ornament.gif --out look.png
```

**Story scenes** from past shows, timed to the song: the Polar Express show (train, cocoa,
fireworks) and the rock-and-roll Santa show (Santa in shades, guitar, piano, toy sack, chimney,
hat tip; `references/shows/santa_claus_is_back_in_town/`):

```bash
python $S/lor_pixelart.py scenes
python $S/lor_pixelart.py render snowman --start 41.0 --end 51.5 --analysis song.analysis.json --size 16x75 --out art/snowman.gif
python $S/lor_pixelart.py sheet art/snowman.gif --out look.png
```

Otherwise, draw your own:

1. Find the size: the profile, or `lor_helper.py inspect --filter matrix`, reports **width ×
   height**. LOR names matrices rows × columns, so "RGB Matrix 20x40" is 40 wide and 20 tall.
2. Render at exactly that size. Black means off, and saturated colours on black read best. Use
   `lor_helper.py render-ascii spec.json out.gif` (character-grid sprites with a palette and
   frames: `references/example_sprite.json`), your own Pillow script, or
   `lor_helper.py fit-image photo.jpg out.png --size 40x20 --mode cover --colors 16`.
3. Look at it: `lor_helper.py preview out.gif look.png`.

**See it first (stop).** Show the user the preview sheet and wait for a yes.

**Put it in the show.** Copy the sequence to the file `job.json` "out" names, then
`lor_helper.py add-picture-effect "out/<new>.loredit" --prop "<tree, matrix or group>" --image
out.gif --start ... --end ...`, or use a `"picture"` cue in a plan. Images are embedded in the
sequence (PictureXY, 100/100 = stretched to the prop). The first time a picture goes in, ask
the user to confirm it shows in S6 (`references/fidelity.md`). Then `pack`.
