# Job: fix-notes (fix my notes)

The user watched a version in the viewer or the Papa Russ app and left notes. Every open note
gets fixed in the next version, with a one-line answer on each. Steps: Read your notes → Fix →
Preview → Answers. No stops, unless a note conflicts with the written direction: then ask
before changing anything.

The notes are in `show/notes.json` (and listed by `lor_bundle.py open`), each with its time,
scene, the props the user tagged, the effects that were on screen and the version. In the
message they read `[m:ss.cc] scene {tagged props}: note`. "For the whole show" lines (in
`job.json` "asks" "wish") are wishes: handle them as in `jobs/change.md`. An "ideas" ask (`job.json`
"asks" "ideas") means: suggest two or three concrete ideas first, in the chat, and make the ones
the user agrees to, also as in `jobs/change.md`.

Some notes are **requests** made from the app's "Ask for something else" menu. They carry a
`job` (`picture`, `sing`, `s6-different` or `more-like`) and that job's `asks`, and in the
message they read `(picture request, see jobs/picture.md) ...`. Handle each one in this same
version by following that job's guide, scoped to this show and to the note's moment unless its
`asks` say otherwise (a "when" or "where"). Shows to go by for a `more-like` request are in
`go-by/` as usual. Answer each request in `notes-reply.json` like any other note.

1. The show may not be one you built: there may be no `plan.json`. Don't rebuild it from
   scratch. Copy the sequence to the new file `job.json` "out" names (in `out/`), inspect it,
   and fix each note there with the commands in `references/editing.md`; keep everything the
   notes don't mention.
2. If `show/plan.json` is there (or you built it), edit the plan and recompile instead.
3. Validate, build the next preview with `--version` (below), look at snapshots of each note's
   moment, and put the new `.loredit`, the preview and `plan.json` in `out/`.
4. Write **`out/notes-reply.json`**, one entry per note. The app matches each entry to the note
   (by time and text) and shows your answer on it:
   ```json
   {"show": "Carol of the Bells", "from": "v1", "to": "v2",
    "replies": [
      {"t": 42.1, "note": "Snowflakes should spin like train wheels here.",
       "status": "fixed", "reply": "The snowflakes now spin on every beat from 0:40 to 0:52."},
      {"t": 151.5, "note": "Less purple in the chorus.",
       "status": "not changed", "reply": "There's no purple there; the blue arches look purple over the photo. Say if you want white instead."}]}
   ```
   `t` is the note's time in seconds (`[2:31.50]` is 151.5); `note` is its text as sent;
   `status` is `fixed`, `not changed` or `question`; `reply` is one plain sentence a
   non-technical person understands. `from` and `to` come from `job.json`.
5. Record the steps (`lor_bundle.py step`) and `pack`.

## The review loop

The viewer has a **Note** button (key **N**). It pauses the show and takes a note about that
moment. While the note is open, clicking lights on the house tags those props. Build with
labels so notes say where they are:

```bash
python $S/lor_show.py build "Song v3.loredit" --audio "Song.mp3" --out preview.html --version v3 --scenes scenes.json
#   scenes.json: [{"start": 0, "end": 14, "name": "All aboard"}, ...]   (seconds)
```

Where the notes end up:
- **In the Papa Russ app:** in its bundle (`show/notes.json`).
- **A preview published as a Claude artifact with the `db` capability** (`{"db": {}, "user":
  {}}`): notes go to the artifact's shared store, collection `notes`. Next pass, read them with
  the artifact tools (`db_query` collection `notes`, `version == "v3"`). When a note is fixed,
  write back `status: "addressed"` and a one-line `reply`. The viewer then greys the note out
  and shows the reply.
- **Anywhere else:** notes stay in that browser. The reviewer uses **Download JSON** or **Copy
  as text** and gives you the file or text. `python $S/lor_show.py notes notes.json --active`
  turns it into a work list.

Rebuild the viewer with the next `--version` so new notes stay separate from old ones; the
viewer's "All versions" filter shows the history.
