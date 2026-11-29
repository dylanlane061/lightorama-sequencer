# Shows to go by

The user can pick shows they'd like a show to feel like: one of their own, a show file a
friend sent or one they bought, a video, or a link. They apply **to that one show only**: don't
carry what you learn from them into other shows or into what the user likes.

They are in the bundle's `go-by/` folder, listed in `go-by/go-by.json`:

```json
[{"n": 1, "kind": "show", "name": "Hot Chocolate medley", "file": "1 Hot Chocolate v4.loredit", "notes": "The arch chase in the chorus"},
 {"n": 2, "kind": "file", "name": "Wizards in Winter (Mike's house)", "file": "2 Wizards in Winter.xsq", "notes": "The tree hits on every drum"},
 {"n": 3, "kind": "video", "name": "Neighbor's Carol of the Bells", "folder": "3 stills", "notes": "0:45 the whole house goes white"},
 {"n": 4, "kind": "link", "name": "Best light show 2025", "url": "https://...", "notes": "1:20 the tree spirals up, red then white"}]
```

The user's **notes** say what they like about each one. They matter most: study the parts
they point to.

## What you get from each

| kind | how much | how |
|---|---|---|
| `show`: their own show | exact | `lor_goby.py study` for the whole style; the same house, so a move can be copied as it is with `lor_goby.py lift` and fitted to the new song |
| `file`: someone else's S6 `.loredit` or xLights `.xsq` / package zip | close | `study`, then `map --to base.loredit` pairs their props with this house's by kind (their tree → this tree, 14 arches → 8). What this house doesn't have is left out |
| `video`: stills the app pulled from a video | a feel | `study go-by/3\ stills --sheet look.png`, then **look at the sheet**: colours, how much lights up, what lights up together, big moments. Not the exact effects |
| `link` | their words | Assistants can't play a video from a link. Go by the notes alone; don't pretend you watched it |

```bash
python $S/lor_goby.py study "go-by/2 Wizards in Winter.xsq" --out wiz.style.json
python $S/lor_goby.py map "go-by/2 Wizards in Winter.xsq" --to base.loredit
python $S/lor_goby.py study "go-by/3 stills" --sheet look.png
python $S/lor_goby.py lift "go-by/1 Hot Chocolate v4.loredit" --from 1:02 --to 1:10 --props "Arch*" \
    --into show.loredit --at 0:45 --length 8s --snap Beats --out "show v2.loredit"
```

- An xLights show folder's layout is `xlights_rgbeffects.xml`: pass it with `--layout` when the
  user has it (prop kinds and sizes come from it; without it they're guessed from names). An
  xLights "Package Sequence" zip has it inside.
- The style card reports colours by screen time, the effect mix per kind of prop, how busy
  each part is (pass `--analysis` of the example's song for its sections), big moments (all
  on at once, dark drops before a peak), short hits and whether they land on a timing track
  (beats, drums), and strobe-like effects.

## Using them

1. **Say back what you'll take** (the stop in `new-show` and `more-like`), one line per show:
   "From Mike's: tree hits on every drum, twinkles instead of his strobes, the dark drop before
   the last chorus. From the neighbour's video: the all-white flash at the big moment."
2. **What the user likes wins.** If an example does something they don't want (a colour they
   never use, strobing when they said no strobe), say so and offer the nearest thing they do
   like (fast twinkles for strobes).
3. **Built fresh for this song.** Timing comes from this song's analysis and this house's props,
   never copied from the example's song. Map moments by what the music does ("the drop before
   the last chorus"), not by the example's clock time. `lift` with `--length` and `--snap` when
   copying from the user's own show.
4. **Not a copy.** Take the look and the moves, not someone's whole show, and turn at least one
   dial (colour, speed, direction, props) on anything borrowed from someone else's show.
5. Record what you agreed: `lor_bundle.py step B --done go-by --set borrow="..."`.
