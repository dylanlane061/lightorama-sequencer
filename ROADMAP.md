# Roadmap

Ideas agreed with Dylan, in priority order. Work on them in any session; update this file as they
ship (the release notes say what shipped). Background for each is in `DEVELOPMENT.md`.

**Scope rules**
- The tools serve **every S6 version**, free (Basic) and paid. Don't gate features on the free
  license's limits; a note about them is fine, a limit is not.
- **Wiring and physical setup are out of scope** (wiring sheets, setting controller unit IDs,
  plugging things in). Assume people know how and handle it elsewhere.
- S6 stays the place to **run** the show and for advanced features. Everything else should be
  easier here: the layout, building shows, reviewing them.
- Mock up in the Showroom look and get a reaction before building, as with the hand-offs and the
  layout editor. The look is the "Papa Russ Light Co." design system artifact.

## 1. A whole night of shows (next)

Build the full night, not one song: an opening, the songs in order, transitions between them, and
a goodnight. It maps onto S6's **show** (Show Editor), which every S6 version has:

| In the app | S6 show section | What the assistant builds |
|---|---|---|
| Opening | Startup (plays once first) | A lights-on sweep across the house, maybe a "tune to 88.1" moment |
| The songs | Musical (one at a time, in order) | The user's existing shows |
| Between songs | Short sequences in the Musical list | 5–15 s interludes that blend from one song's last look into the next song's first |
| Under everything (optional) | Background (animation only, starts with the show) | A quiet base look, like a warm white outline |
| Goodnight | Shutdown (when the schedule ends the show) | A slow fade with a goodnight look |

How long the night runs comes from S6's schedule, not the show file.

Plan:
- **"Your night"** in the app's show picker (no new top-level place: the app keeps three places).
  Add songs, drag them into order, and choose an opening, interludes and a goodnight. Each new
  piece is an assistant job with the usual hand-off.
- **Watch the whole night** end to end in the preview, transitions included.
- **Hand-off to S6:** the new sequences plus plain steps for building the show in the Show Editor.
  Better: write the show file itself. That needs a **sample S6 show file** to copy the format
  from (a throwaway show with a startup sequence, two songs and a shutdown, saved from any S6
  version). Ask Dylan for one first.
- Skill side: new jobs for an opening, an interlude between two named shows (it reads both
  sequences' last and first looks) and a goodnight; jobs.json, jobs/*.md and SKILL.md together.
- **Status (Dec 2, 2026):** mocked up, waiting on Dylan's reaction: the Design canvas "Papa Russ
  Your Night" (running order, the show picker, what plays between two songs, one hand-off for every
  new piece, watching the whole night, putting it in S6). Not built yet.
- Show-section facts came from LOR's help for older versions (6.1.2 "Add or Edit a Show", 5.6.4
  "Show Editor"); check them against the sample file.

## 2. More layout editor (after the night)

The editor shipped in v1.7.0 (Profile → Your house → Edit layout). Next:
- **Shape library**: star, snowflake, candy cane, present, singing tree outline, made at the size
  you drag. Copy each from an S6-made prop where possible (as From another layout does).
- **Drawing tools**: "several strokes, one prop" for faces and outlines (Lines-Unconnected) and
  "place each light" for custom pixel shapes (a Custom shape with CustomGrid).
- **Have your assistant trace it**: send the house photo plus a description, and a first-draft
  layout comes back to fix in the editor. Needs a skill job.
- A **grid/matrix** tool once an S6-made matrix prop is available to copy from.
- Keep the editor quiet: the props list shows names only; details show only what must be there.
- Still to confirm in S6: Layout test F (a singing tree brought in with From another layout), a
  photo built into a downloaded file, and a layout started from just a photo.

## Later, maybe

- A pre-flight check before handing a show to S6: props with no effects, effects on props the
  layout doesn't have, too many pixels lit at once for the power supplies.
- A yard view on the phone, to compare the preview with the real lights while standing outside.

## Decided against

- A "fits free S6" limit check (the tool is for every version).
- Wiring sheets and setup-day guides (out of scope).
- Running the show from the app: S6 or its SD card / Director does that.
