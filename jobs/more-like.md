# Job: more-like (make it more like…)

Borrow a look or a move from other shows into a show the user already has. Steps: Study it →
**What to borrow** (stop) → Change → Preview.

`job.json` "asks" has what the user wants from them ("borrow") and, maybe, where in their show
("where"). The shows to go by are in `go-by/` (`jobs/go-by.md`).

1. **Study it.** `lor_goby.py study` each show to go by (and the user's own show, to compare);
   `map --to` the user's show for files from other houses. Find the song sections of the
   user's show (`lor_audio.py analyze` on `show/song.mp3` if there's no analysis).
2. **What to borrow (stop).** Say back, one line per show, what you'll take and where it goes
   in their show ("the tree hits on every drum, from 1:40 to 2:10"), and anything you'll leave
   out because they don't want it. Wait for their OK. `lor_bundle.py step B --done borrow --set
   borrow="..."`.
3. **Change.** With `show/plan.json`: add or change cues and recompile. Without a plan: copy the
   sequence to the file `job.json` "out" names and edit it (`references/editing.md`), or
   `lor_goby.py lift` for a move from the user's own show. Keep everything else as it was.
4. **Preview.** Validate, build the preview with the next `--version`, look at the changed
   parts, put the `.loredit`, preview and `plan.json` in `out/`, and `pack`.
