# Singing faces and talking characters

A face that sings along is one of the things people remember about a show. This skill can
build one when the director asks for it: from the song (better, from its vocal stem) and
the lyrics, `scripts/lor_lipsync.py` writes a **mouth track**, then puts it on the face.
The face can be **face props in the layout** (a coro singing face, an LOR singing tree,
any set of channels) or a **character drawn on a pixel tree or matrix**.

## What LOR already has, and when to use it instead

- **SuperStar** (LOR's separate sequencer for pixel props) has *Auto Sequence Singing
  Faces*: it listens to the audio (or a recording of you speaking the words) and moves
  the mouth by loudness, with eye blinks. It knows nothing about the words. If the user
  already owns SuperStar and is happy with it, it's a fine route.
- Many LOR users make 10-mouth tracks in **Papagayo** (free) and import them. Papagayo's
  MOHO export imports straight into a mouth track here (`lor_lipsync.py import`).
- This skill's version adds the words: mouths shaped for the vowels (O, E, AI...), the
  lips meeting on M, B and P, and the timing lined up with the lyrics. It needs nothing
  beyond the skill's usual packages.

## Ask the director first (keep it short)

1. **Who sings?** A face prop in the layout (run `lor_lipsync.py faces` to find it), or a
   character on the tree or matrix (`render --character tree|snowman|face`; draw your own
   for a song that needs one).
2. **When?** Every sung line, the lead vocal only, or a featured part (the chorus, one
   verse, a spoken intro). A face that sings the whole song can steal the show; a face that
   wakes up for the chorus is often stronger.
3. **Between lines:** mouth closed with the outline on (default), or face dark until it
   sings (`"idle": "dark"` in the face map).
4. **Two singers (a duet):** two faces, two mouth tracks, each made with `--start/--end`
   for that singer's lines, or one lyrics file per singer with stamps. Separating two
   voices automatically is not reliable.

## The mouths a face has

The mouth track always stores the 10 Preston Blair mouths (AI, E, O, U, etc, L, WQ, MBP,
FV, rest), the set Papagayo, xLights and LOR's 10-mouth singing faces use. Each face shows
what it can:

| face | mouths | example |
|---|---|---|
| 2 | closed, open | a simple "flapping" mouth; reads fine from the street |
| 3 | closed, half, open | many coro faces |
| 4 | closed, half, open, O | LOR's original singing faces (closed, half, full, "O") |
| 5 | closed, q1, half, q3, open | closed, 1/4, 1/2, 3/4, full open (the SuperStar names) |
| 10 | all ten | LOR's V2 faces, Papagayo-style faces, the pixel characters |

`lor_lipsync.py faces SEQ --out face.json` finds props named "... Mouth ..." and guesses
each part's role from its name: mouths, eyes open, eyes closed (blinks), outline/body
(always on), bow/star (lit while singing). **Show the guess to the user and ask them to
confirm it.** Names can mislead: "Mouth 1..4" numbering is assumed to run closed → open.
A face that is one prop with several channels is mapped by channel: `"Singing Face#0"`,
`"Singing Face#1"`, ... (S6 channel order).

Face map (`face.json`):

```json
{"name": "Singer", "mouths": 4,
 "shapes": {"closed": ["Singer Mouth Closed"], "half": ["Singer Mouth Half Open"],
            "open": ["Singer Mouth Full Open"], "O": ["Singer Mouth O"]},
 "eyes_open": ["Singer Eyes Open"], "eyes_closed": ["Singer Eyes Closed"],
 "always": ["Singer Outline"], "singing": ["Singer Bow"],
 "idle": "closed", "color": "white", "colors": {"Singer Outline": "green"}}
```

- A mouth can light several parts (a face built from stacked lip lines: `"open": ["Top
  Lip", "Bottom Lip Low"]`).
- `color` (and per-part `colors`) is used by dumb-RGB and pixel parts; plain channels just
  turn on.
- An own reduction table is allowed: `"reduce": {"AI": "open", "O": "open", "E": "half", ...}`.

## The workflow

```bash
S=path/to/lightorama-sequencer/scripts
# 1. the mouth track (best inputs first; see below)
python $S/lor_lipsync.py make "Song.mp3" --vocals vocals.wav --lyrics lyrics.txt --out song.mouth.json
#    -> read the line starts back to the user; pin any that are off with [m:ss.cc] and run it again
python $S/lor_lipsync.py look song.mouth.json --mouths 4 --start 0:30 --end 1:00 --out mouth.png
# 2a. face props: find them, confirm the map, then either apply directly ...
python $S/lor_lipsync.py faces base.loredit --out face.json
python $S/lor_lipsync.py apply "Song.loredit" --track song.mouth.json --face face.json --out "Song v2.loredit"
#     ... or put it in the plan, so every recompile keeps it:
#     "faces": [{"track": "song.mouth.json", "face": "face.json", "start": "0:12", "end": "2:40"}]
# 2b. a character on the tree: one picture effect over exactly the span
python $S/lor_lipsync.py render song.mouth.json --character tree --size 16x50 --start 41 --end 72 \
    --out art/singing_tree.gif --sheet art/singing_tree_mouths.png
```

Then build the viewer and look at snapshots on sung lines (Workflow 1, step 3). Channel
effects are exact in the viewer, so the face there is what S6 will play.

### Inputs, best first

**The voice.**
- **A vocal stem** (`--vocals`): the song with everything but the voice removed. With
  one, the voice is found almost perfectly. Ways to get one:
  - Demucs (free, open source, runs on a normal PC in a few minutes per song; installing
    it pulls in PyTorch, about 1–2 GB):
    `pip install demucs` then `python -m demucs --two-stems vocals -o stems "Song.mp3"`,
    giving `stems/htdemucs/Song/vocals.wav` (a 3-minute song took about a minute on a
    laptop-class CPU in testing). If PyTorch won't install, `pip install torch
    --index-url https://download.pytorch.org/whl/cpu` gets the smaller CPU-only build.
  - Any vocal remover the user already uses (UVR, Moises, LALAL.AI, ...). Ask for the
    **vocals** file, full length, not trimmed, so it lines up with the song.
- **The mix alone**: works when the lead voice is clear and in the centre. A centred lead
  instrument, a choir or a heavy echo can fool it into "singing" during solos. Mono songs
  lose the centre trick. Fine for a 2-mouth flap; for real shapes, get a stem.

**The words.**
- **Lyrics** (`--lyrics lyrics.txt`): one line per sung line, **every repeat written out**
  (no "Chorus x2"). `[Chorus]` labels are ignored and `(backing vocals)` in parentheses are
  dropped (`--keep-parens` keeps them). Each syllable is lined up with a syllable heard
  in the voice.
  - `make` prints where each line landed. Check a few against the song. **Pinning** a line
    with a time stamp in front (`[1:02.50] Dashing through the snow`, LRC style) fixes it
    and everything after it up to the next stamp. A stamp on each verse and chorus start
    is usually plenty. Synced lyrics (.lrc files) from lyric sites already have them.
- **Word timings** (`--words`): from Whisper or WhisperX JSON, or Audacity labels
  (`start<TAB>end<TAB>word`). Whisper on the vocal stem:
  `pip install openai-whisper`, then
  `whisper vocals.wav --model small --language en --word_timestamps True --output_format json`.
  Whisper on a clip is fine: pass `--words-offset <clip start in seconds>`. Check its words:
  Whisper mishears sung lyrics.
- **Neither**: the mouth opens and closes with the voice, and the vowel shape is a guess
  from the tone. Good for a talking or "flapping" face; ask for the lyrics if the face has
  more than 3 mouths.
- **A finished track** from Rhubarb Lip Sync (JSON or TSV) or Papagayo (MOHO switch
  export, `--fps` as set in Papagayo, default 24): `lor_lipsync.py import`.

Pronunciations come from `cmudict` if it's installed (`pip install cmudict`, optional),
else from a built-in list of common song words plus spelling rules. Syllable counts, which
the alignment depends on, come out the same either way; some vowel shapes are rougher.

### How well it works (synthetic tests in this repo)

Measured on a synthetic sung song with known syllable times (`make_test_fixture.py
--vocal-song`): steady centred bass, kick and hats, and pads panned left and right.

| inputs | open/closed right | 4 mouths right | line starts |
|---|---|---|---|
| mix only | 96% | 66% | — |
| mix + lyrics | 92% | 91% | within 10 ms |
| vocal stem + lyrics | 93% | 92% | within 10 ms |
| hard mix (quiet voice, a centred lead instrument between lines) + lyrics | 72% | 46–58% | lines drift by seconds |
| same hard mix + stem + lyrics | 91% | 90% | within 10 ms |
| same hard mix + lyrics with a stamp on each verse | 72% | 58% | within 40 ms |

Real songs will be harder than these. The lessons: **a stem is the biggest win**, lyrics
give the shapes, and stamps rescue line timing (but not a voice the ear can't find).

## Looks that read from the street

- Mouth changes faster than about 1/20 s are merged away; a face can't show more.
- Eyes blink every 2–5 s (now and then a double blink), more alive than a stare. Turn it
  off with `"blink": false`.
- The outline/body stays on for the face's span; the bow or star lights only while
  singing, a cue for the audience to watch the face.
- Faces are skipped by ordinary plan cues (names with face, mouth, eyes, singing, plus
  every part a plan's `faces` entry uses), so a wash over `*` never covers the mouth.
- On a pixel tree the face sits in the lower part, below the squeezed top
  (`references/pixel_art.md`). A singing character is one picture effect spanning
  the whole sung part: never split it (a split GIF restarts).
- Let the rest of the yard answer the face: the tree pulses on the words the face
  belts, the windows light on the line ends, the face goes quiet in the solo.

## Limits (say so)

- One lead voice at a time. Choirs, duets sung together, rounds and rap-speed verses
  come out rough.
- Heavily processed vocals (vocoder, auto-tune warble, big echo) confuse the voice finder.
- The viewer shows the face exactly as sequenced, but how readable a 4-mouth coro face
  is from the street depends on the prop; S6 playback on the real face is the final check.
