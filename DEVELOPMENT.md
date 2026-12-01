# Working on the skill (handoff notes)

For a new working session, human or agent. Read this after `SKILL.md`.
What to build next, and what's out of scope: [`ROADMAP.md`](ROADMAP.md).

## Start a session

1. Get the repo (in a Claude session: attach `dylanlane061/lightorama-sequencer`).
2. `pip install -r requirements.txt` then `python scripts/selftest.py`: it must pass.
3. Show files (layouts, songs, `.loredit`) are gitignored and never committed: the repo
   is public.

## Where things live

| What | Where |
| --- | --- |
| Skill manual | `SKILL.md` (agents: rules, setup, how work arrives, the job list), `jobs/*.md` (one guide per job), `ONBOARDING.md` (installing), `README.md` (people) |
| Jobs | `jobs.json`: every job's guide, group, which houses it fits, what goes in its zip, its form fields and steps (`stop` = the assistant asks first). `build_app.py` puts it into the app and fails if a job has no guide or no app message (`JOB_MSG` in the viewer template). Add a job in all three places |
| Bundles | `scripts/lor_bundle.py` (open, start, step, pack) and the app's `buildBundle()` / `readReturnZip()`: the zip out (`job.json`, `house/`, `show/` with the `show.json` bookmark, `go-by/`, `others/`) and the zip back (`show/`). Change both together |
| House profile | `lor_layout.py profile` and the app's `houseProfile()` (families, trees and matrices with sizes, faces). `PROP_FAMILIES` is shared with `lor_plan.py`. `check_app_reader.py` compares the two |
| Shows to go by | `scripts/lor_goby.py` (study S6 / xLights / video stills, map, lift), `jobs/go-by.md`; the app's go-by editor pulls video stills in the browser. xLights format checked against Tesla's public light-show examples; `make_test_fixture.py --xlights` makes a house-style test file |
| Scripts | `scripts/` (`lor_plan.py` compiles show plans; `lor_show.py` builds the viewer) |
| Viewer | `assets/viewer_template.html` (review notes: N key; db when published as a Claude artifact). Holiday theme: light and clean, pine sidebar, Christmas colors; the show stage stays dark. `?snap=1` must stay a bare stage (snapshots use it) |
| Website | `docs/index.html`, served by GitHub Pages from `main` `/docs` |
| Layout editor | in the viewer template (`LayoutEditor`, the "layout editor" CSS and `#editor` markup). It edits the house layout's XML in place and copies new props from real S6 props. `check_layout_editor.py` drives it in a browser and checks the export (selftest runs it when playwright is there) |
| Standalone app | the viewer template with no show embedded. `python scripts/build_app.py` copies it to `docs/app/index.html` (selftest fails if you forget). Its JS show reader mirrors `lor_layout.py` + `lor_show.py`'s Builder: change both, then run `check_app_reader.py` |
| Singing faces | `scripts/lor_lipsync.py` (voice → mouth tracks → face props or a pixel character; `separate` wraps the optional Demucs / karaoke / Whisper tools), `assets/lipsync_preview_template.html` (the `preview` page), `references/singing_faces.md`. Measure changes with `scripts/check_lipsync.py` (synthetic sung songs with known syllable times) and keep the doc's table in sync |
| Assistant hand-offs | the app never calls an AI: it shows a hand-off card (save the zip, copy the message, paste and attach, the way back). The messages are `JOB_MSG` in the viewer template; the job guides say how the skill answers each one, including `notes-reply.json`. Messages from app versions before 1.5 (no zip) are mapped to jobs in `SKILL.md` |
| Releases | `.github/workflows/release.yml` + `release-notes/<tag>.md` + `release-notes/index.json` (built into the app and site by `build_app.py`) |
| App settings | the Settings view: your house (layout, photo, profile), what you like, your shows and Shows you like (IndexedDB "papa-russ", keys `house|main` and `goby|…` beside the show versions), backup save/load (one zip), the assistant and add-on version. What's new is the version button in the sidebar: a modal that opens by itself the first time the app opens after an update (`pr-seen-version`). The assistant chip sits in the header only while setup isn't done |

## Releasing

1. Write `release-notes/vX.Y.Z.md` (first line: a one-sentence summary; then `###` sections)
   and add the version to the top of `release-notes/index.json` with its date and a short
   headline. Run `python scripts/build_app.py`: it writes the release history into
   `assets/changelog.json` (shipped with the skill), `docs/changelog.json` (the website's
   "Fresh from the workshop" section) and the app (the version button's What's new, and the
   "new add-on version" reminder, which compares the version the user set up with the newest).
2. Push a tag `vX.Y.Z`, or run the Release workflow by hand with that tag.
   - Claude sessions can't push tags or edit releases. Run the workflow through the API:
     `gh api -X POST repos/dylanlane061/lightorama-sequencer/actions/workflows/release.yml/dispatches -f ref=main -f 'inputs[tag]=vX.Y.Z'`
3. The workflow runs the self-test, zips the skill as `lightorama-sequencer/` (without
   `docs/`, `release-notes/` or `.github/`) and publishes it.

## Still unverified in real S6

- Picture effects (PictureXY option string); fix with `lor_helper.py learn-template`.
- Bars as a spaced-group chase (black palette slots) and the cycles-as-speed reading.
- Line props: buffer assumed to run along the string (direction words follow wiring).
- Generated sequences: v5 of the Polar Express show opened in S6 (Nov 30, 2026).
- Layout editor, checked in S6 by hand-made test files (Nov 30): moving and resizing props, a new pixel
  tree (Parm3 1), plain arch, RGB flood and plain line, a new group, units no one used. A line's Parm1 is its
  segment count. Not yet checked: what the editor itself writes, pixel arches, a new Window Frame, plain
  closed shapes, the photo built into the file, and a layout started from scratch.

## Learned the hard way

- Palette order matters (bars cycle enabled slots in slot order); `palette()` keeps it.
- Pillow merges identical GIF frames; sample GIFs by time, not by frame index.
- Rhythm phase is song-wide, so separate cues stay in step (snowflake wheels).
- Speed changes in a chase: split into pieces that each move whole group periods.

## Current show project (not in this repo)

Polar Express / Hot Chocolate Medley for Papa Russ's "Christmas 2025 - COPY" layout, at
v4. The working files (song, layout, analysis, plan and art scripts) are in a private zip
that Dylan keeps: attach it and unzip it to continue. The beat-sheet doc and the preview
artifact (with review notes in its `notes` collection) are in Dylan's Claude artifacts.
