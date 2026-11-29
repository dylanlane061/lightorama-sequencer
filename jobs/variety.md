# Job: variety (is it repeating itself?)

Checks a show against itself and against the user's other shows, then fixes what the user
agrees to. Steps: Compare → **What to change** (stop) → Change.

1. **Compare.** With a plan: `lor_plan.py variety show/plan.json` (add `--against` the other
   shows' plans in `others/`). It flags neighbouring parts that look the same, one colour all
   song, the same picture twice, too much flashing, and songs in a playlist that look alike.
   Without a plan (a show you didn't build): `lor_goby.py study` the show and each other show,
   and compare their cards (colours, effect mix, how busy each part is, big moments).
2. **What to change (stop).** List what you found in plain words, worst first, each with one
   concrete fix ("The verse and the chorus both use red bars on the arches; make the chorus a
   white twinkle with the arches chasing on the beat"). Make only the fixes the user agrees
   to. Something they asked for on purpose stays.
3. **Change.** Edit the plan and recompile, or edit a copy (`references/editing.md`). Validate,
   build the preview with the next `--version`, look, put the files in `out/` and `pack`.
