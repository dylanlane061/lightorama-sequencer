# Working on the skill (handoff notes)

For a new working session, human or agent. Read this after `SKILL.md`.

## Start a session

1. Get the repo (in a Claude session: attach `dylanlane061/lightorama-sequencer`).
2. `pip install -r requirements.txt` then `python scripts/selftest.py`: it must pass.
3. Show files (layouts, songs, `.loredit`) are gitignored and never committed: the repo
   is public.

## Where things live

| What | Where |
| --- | --- |
| Skill manual | `SKILL.md` (agents), `ONBOARDING.md` (installing), `README.md` (people) |
| Scripts | `scripts/` (`lor_plan.py` compiles show plans; `lor_show.py` builds the viewer) |
| Viewer | `assets/viewer_template.html` (review notes: N key; db when published as a Claude artifact). Holiday theme: light and clean, pine sidebar, Christmas colors; the show stage stays dark. `?snap=1` must stay a bare stage (snapshots use it) |
| Website | `docs/index.html`, served by GitHub Pages from `main` `/docs` |
| Standalone app | the viewer template with no show embedded. `python scripts/build_app.py` copies it to `docs/app/index.html` (selftest fails if you forget). Its JS show reader mirrors `lor_layout.py` + `lor_show.py`'s Builder: change both, then run `check_app_reader.py` |
| Singing faces | `scripts/lor_lipsync.py` (voice → mouth tracks → face props or a pixel character; `separate` wraps the optional Demucs / karaoke / Whisper tools), `assets/lipsync_preview_template.html` (the `preview` page), `references/singing_faces.md`. Measure changes with `scripts/check_lipsync.py` (synthetic sung songs with known syllable times) and keep the doc's table in sync |
| Assistant hand-offs | the app never calls an AI: it shows a hand-off card (message to paste, files, what happens, the way back). The messages are in the viewer template's "assistant hand-offs" section; `SKILL.md` Workflow 5 says how the skill answers each one, including `notes-reply.json`. Change both together |
| Releases | `.github/workflows/release.yml` + `release-notes/<tag>.md` + `release-notes/index.json` (built into the app and site by `build_app.py`) |
| App settings | the Settings view in the viewer template: assistant and setup state, add-on version (`pr-assistant.addon` in localStorage), What's new from the built-in changelog |

## Releasing

1. Write `release-notes/vX.Y.Z.md` (first line: a one-sentence summary; then `###` sections)
   and add the version to the top of `release-notes/index.json` with its date and a short
   headline. Run `python scripts/build_app.py`: it writes the release history into
   `assets/changelog.json` (shipped with the skill), `docs/changelog.json` (the website's
   "Fresh from the workshop" section) and the app (Settings → What's new, and the "new
   add-on version" reminder, which compares the version the user set up with the newest).
2. Push a tag `vX.Y.Z`, or run the Release workflow by hand with that tag.
   - Claude sessions can't push tags or edit releases. Run the workflow through the API:
     `gh api -X POST repos/dylanlane061/lightorama-sequencer/actions/workflows/release.yml/dispatches -f ref=main -f 'inputs[tag]=vX.Y.Z'`
3. The workflow runs the self-test, zips the skill as `lightorama-sequencer/` (without
   `docs/`, `release-notes/` or `.github/`) and publishes it.

## Still unverified in real S6

- Picture effects (PictureXY option string); fix with `lor_helper.py learn-template`.
- Bars as a spaced-group chase (black palette slots) and the cycles-as-speed reading.
- Line props: buffer assumed to run along the string (direction words follow wiring).
- No generated sequence has been opened in S6 yet.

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
