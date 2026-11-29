# Show: "Santa Claus Is Back In Town" (November 2026)

A rock-and-roll Santa show built for Papa Russ's layout (16 × 75 mega tree, two rooflines,
four verticals, five pixel snowflakes, a strand tree, bushes, floods). Two versions: v1,
then v2 after three review notes. This folder keeps it as a reference: what was made, why,
and what the director said. **Don't rebuild it for another song.** Take the ideas and the
pictures, then make them fit the new song (`../../show_patterns.md`, section 8).

![the tree pictures](scenes.png)

## The idea

"Santa Rocks the House": Santa rolls into town, rocks out on guitar and piano, slips down
the chimney, the toys come out, and he tips his hat to end the show. Santa is the star;
the tree shows him in nearly every scene.

The director shaped it: Santa got **long silver hair and gold sunglasses** (their idea),
the guitar was kept to one scene, and the first draft's fireworks and sleigh were dropped.

## Scenes (v2)

| time | music | tree picture (`lor_pixelart.py` scene) | house |
|---|---|---|---|
| 0:00–0:09 | quiet intro | `spotlight`: a warm beam searches the dark tree and lands on Santa's hat as the band hits | tracks sway every two beats, dim |
| 0:09–0:42 | verse 1 | `rock_santa`: head bobs on the beat, lens tint swaps red/green each bar, shine on the big hits | red/warm-white tracks sway on each beat; flakes spin in sync |
| 0:42–0:49 | turnaround | `sleigh_bells`: a strap of gold bells ringing on the beat | one flake at a time across the house |
| 0:49–1:12 | verse 2 | `rock_guitar`: strings shake on the beat, notes fly off on the bars | tracks turn green/warm white |
| 1:12–1:20 | breakdown | `santa_wink` at 60 %: shades slide down, looks left, right, winks | everything slows to ~60 %, never dark |
| 1:20–1:42 | piano solo, stop-hits | `piano`: key runs on the eighths, a glissando on each stop-hit going the same way as that hit's sweep across the house | the stop-hits ping-pong a warm-white sweep across the house |
| 1:42–1:50 | build | `chimney`: Santa sinks a little on every beat, wiggles faster, drops in with a puff of soot just before the hit | tracks speed up: beats, eighths, sixteenths |
| 1:50–2:15 | final verse | `toy_sack`: bursts open on the 1:50 hit, launches toys on the bars and big hits | whole house flashes at once on 1:50 |
| 2:15–2:29 | ending | `santa_hat_tip`: hat lifts on the ending hits; on the last note the shades flash and glow out last | outline flashes on the final hit and fades |

Also drawn and kept, but cut from v2: `rock_santa_bang` (head-banging, hair flying) and
`rudolph` (nose pulsing faster into a flare). The v1 sack scene sat in the piano solo.

## Signature moves

- **The house sways.** The rooflines' "train tracks" slide one step right, then back left,
  on every beat, with the verticals bobbing in time (`options_cycle` in `plan_format.md`).
  The sway slows in quiet parts and speeds up to eighths and sixteenths in the build.
- **Every flash is one move across the house:** a warm-white sweep left to right (or
  back), a burst from both roof peaks outward, or everything at once (kept for only three
  moments: 1:20, 1:50 and the final hit). See `sweep`, `burst` and `all_at_once` in
  `make_plan.py`.
- **The tree matches the house:** each piano glissando runs the same direction as that
  hit's sweep.

## What the director said, and what we learned

- **The round guitar didn't read** on the cone, and "motion won't fix the body shape".
  A **Flying V** blended into the tree's own triangle too. What worked was the guitar
  **slung diagonally** (body low-left, neck up to the right): a diagonal stands out from
  the cone's outline. Lesson: on a tree, avoid subjects whose outline echoes the cone (a
  triangle, a tall narrow shape); tilt them.
- Review notes on v1 (all fixed by swapping the tree picture; the house stayed the same):
  - 1:22: it's a **piano** solo, so show a piano, not the sack. Match the picture to the
    instrument you can hear.
  - 1:46: Rudolph didn't belong in the build. **Santa going down the chimney** gave the
    build a story with a payoff on the hit.
  - 2:07: the toy sack belonged in the final verse, bursting on the 1:50 hit.
- Story order matters: after v2 the pictures told one story from start to end, which is
  what made it feel finished.
- Only the tree pictures changed between versions, which made review fast: change the
  two or three things the notes name, keep everything else.

## Files

- `make_plan.py`: writes the plan for v2 (needs that show's `song.analysis.json` and
  layout; prop names are Papa Russ's). Read it for the sweep, burst, sway and snowflake
  helpers. It isn't meant to run on another yard as is.
- Tree pictures: `scripts/lor_scenes_santa.py`, registered as `lor_pixelart.py` scenes,
  so they render for any song: `python scripts/lor_pixelart.py render rock_santa --start S
  --end E --analysis song.analysis.json --hits ... --out art/santa.gif`.

Recovered on 2026-11-29 from the archived session's transcript, by replaying the code it
wrote. The scenes' timing was made to follow the song's real beat spacing (the original
assumed this song's 0.63 s beat).
