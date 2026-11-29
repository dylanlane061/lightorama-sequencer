# Adding to or editing an existing sequence

For fixes and small changes to a show (a `fix-notes`, `change` or `s6-different` job),
especially one with no `plan.json`. Copy the sequence to the new file the job names first,
then edit the copy.

```bash
python $S/lor_helper.py inspect show.loredit --summary [--filter matrix]
python $S/lor_helper.py add-motion-effect show.loredit --prop "LOR Group-RGB Arches" --preset bars --colors red white --start 30s --end 38s
python $S/lor_helper.py add-effect show.loredit --prop "Mini Tree 1" --prop "Mini Tree 2" --type fade --start 1:02 --end 1:04
python $S/lor_helper.py add-effect show.loredit --prop "Garage Flood" --type fade --color red --to-color green --start 0 --end 5s
```

- Motion effects go on pixel props **or groups**. One effect on a group covers every member,
  as LOR's own sequences do. Prefer an existing empty row (`inspect --summary` lists "free"
  rows); `--new-row` works but is untested in S6.
- Channel effects (`on`, `fade`, `shimmer`, `twinkle`) go on traditional and dumb-RGB props.
  Channels are created as needed, the way S6 does it.
- Use `--snap Beats` (or `Bars` or `Sections`) after `lor_audio --write-grids`.
- Use `--dry-run` first for anything big, and `--on-overlap replace` only when the user wants
  the old effect gone.
- To copy a stretch of the user's own show (same layout) to another time, or into another
  show: `lor_goby.py lift` (see `jobs/go-by.md`).
