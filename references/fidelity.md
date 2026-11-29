# What's verified in S6, and what isn't yet

Details and sources are in `schema_examples.md`.

- **Verified against LOR's own files:** file structure; new-sequence structure (matches an
  LOR store sequence prop-for-prop and row-for-row); channel and motion settings strings;
  layout geometry over the house photo; round-trip byte identity.
- **Unverified:** the Picture/PictureXY option string, because no LOR sample used one. The
  first time a picture goes in, ask the user to open the sequence in S6 and confirm it shows.
  If it doesn't, have them place one PictureXY by hand and run
  `lor_helper.py learn-template SEQ --prop X --row Y --at <time>`, which saves S6's exact
  string to `references/templates.json` for every future use. Use the same command to
  capture any motion effect the user likes (`--save-as name`), so plans can use it as a
  preset.

## What the viewer shows

- **Exact:** timing, which props and rows are lit, channel effects, dumb-RGB colours,
  intensity ramps, row regions, group spreading.
- **Close:** PictureXY, colour wash, countdown.
- **Approximate:** other motion effects (bars, spirals, meteors, ...) are lookalikes in the
  right colours and direction, not LOR's renderer.

## xLights files (shows to go by)

`lor_goby.py` reads xLights sequences (`.xsq`), their layout (`xlights_rgbeffects.xml`) and
"Package Sequence" zips. The element and attribute names were checked against real xLights
files (Tesla's public light-show examples, xLights 2022.24). Prop kinds come from the
layout's `DisplayAs`; tree and matrix sizes from `parm1`-`parm3` are estimates. Effect
settings (speeds, directions) are not translated into S6 settings: a show to go by gives the
look and the moves, and you build them with this skill's own effects.
