# Job: change (change something)

Wishes without notes: "more sparkle in the chorus", "a bigger finish". Steps: **Two or three
ideas** (stop) → Change → Preview.

1. Open the show (`show/*.loredit`, and `show/plan.json` if it's there). Find where each wish
   applies: the song's sections (`lor_audio.py analyze` if there's no analysis yet) and the
   props involved (`lor_plan.py targets`).
2. **Two or three ideas (stop).** Propose two or three concrete changes, each with times and
   props ("From 1:05 to 1:30 the mega tree twinkles white over the red spiral, and the arches
   chase on every beat"). Make only the ones the user agrees to.
   `lor_bundle.py step B --done ideas --set agreed="..."`.
3. **Change.** With a plan: edit it and recompile. Without one: copy the sequence to the new
   file `job.json` "out" names and edit it (`references/editing.md`). Keep everything the
   wishes don't touch.
4. **Preview.** Validate, build the preview with the next `--version`, look at snapshots of
   the changed parts, put the `.loredit`, preview and `plan.json` in `out/`, and `pack`.
