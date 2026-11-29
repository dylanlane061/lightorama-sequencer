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
4. **Lead and backing:** most songs have both. Ask whether the face sings the **lead
   only** (the usual choice) and whether the backing singers get **their own element**
   (a second face, a row of carolers, the windows). Each gets its own mouth track; see
   "Lead, backing and duets" below.

## The mouths a face has

The mouth track always stores the 10 Preston Blair mouths (AI, E, O, U, etc, L, WQ, MBP,
FV, rest), the set Papagayo, xLights and LOR's 10-mouth singing faces use. Each face shows
what it can:

| face | mouths | example |
|---|---|---|
| 2 | closed, open | a puppet jaw: opens on each syllable's vowel and shuts in between; reads well from the street |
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
# 1. the voices: one command runs Demucs, the karaoke split and Whisper on the sung part
python $S/lor_lipsync.py separate "Song.mp3" --start 0:45 --end 1:30 --split --words --out voices
# 2. a mouth track per voice (best inputs first; see below)
python $S/lor_lipsync.py make "Song.mp3" --voices voices/voices.json --voice lead --out lead.mouth.json
python $S/lor_lipsync.py make "Song.mp3" --voices voices/voices.json --voice backing --out backing.mouth.json
#    without the tools: --vocals vocals.wav --lyrics lyrics.txt (read the line starts back; pin with [m:ss.cc])
# 3. the director judges it: stand-in faces per voice, with the song
python $S/lor_lipsync.py preview "Song.mp3" --track lead.mouth.json --track backing.mouth.json --out faces.html
python $S/lor_lipsync.py look lead.mouth.json --mouths 4 --start 0:45 --end 1:15 --out mouth.png   # lanes, for you
# 2a. face props: find them, confirm the map, then either apply directly ...
python $S/lor_lipsync.py faces base.loredit --out face.json
python $S/lor_lipsync.py apply "Song.loredit" --track song.mouth.json --face face.json --out "Song v2.loredit"
#     ... or put it in the plan, so every recompile keeps it:
#     "faces": [{"track": "song.mouth.json", "face": "face.json", "start": "0:12", "end": "2:40"}]
# 2b. a character on the tree: one picture effect over exactly the span
python $S/lor_lipsync.py render song.mouth.json --character tree --size 16x50 --start 41 --end 72 \
    --out art/singing_tree.gif --sheet art/singing_tree_mouths.png
```

Then build the viewer and look at snapshots on sung lines (`jobs/new-show.md`, step 5). Channel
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

`python scripts/check_lipsync.py` makes two synthetic sung songs with known syllable times
(`make_test_fixture.py --vocal-song`) and scores every input. "Right" means the mouth a
face shows matches the sung vowel, or is closed between syllables, frame by frame.

| song | inputs | 2 mouths right | 4 mouths right | worst line start |
|---|---|---|---|---|
| easy (clear centred voice) | mix only | 96% | 67% | — |
| | mix + lyrics | 95% | 91% | 10 ms |
| | stem + lyrics | 96% | 91% | 10 ms |
| hard (quiet voice, a centred lead instrument in the breaths) | mix only | 74% | 63% | — |
| | mix + lyrics | 68% | 50% | 2 s (lines drift) |
| | stem only | 95% | 65% | — |
| | stem + lyrics | 95% | 90% | 10 ms |

Run it before and after any change to `lor_lipsync.py`, and update this table.

Real songs will be harder than these. The lessons: **a stem is the biggest win**, lyrics
give the shapes, and stamps rescue line timing (but not a voice the ear can't find).

**First real song** (The Polar Express "Hot Chocolate" medley, 1:00–1:30, fast patter
traded between a lead and a chorus): the mix alone heard "singing" for the whole stretch
(the orchestra leaked in). Demucs plus Whisper gave good 4- and 10-mouth movement but
mouthed lead and chorus together. A karaoke model then split them: the lead sang about
18 of the 30 seconds and the chorus about 19, trading lines, and each drove its own face.
The stereo trick (`--part`) did not separate them on this song (the chorus is centred too).

## The optional tools

`separate` needs these (free; each needs PyTorch, about 1–2 GB, installed once). Without
them, everything else still works from a vocals-only file the user brings, the lyrics, or
the mix.

| tool | install | what for | time on a CPU (tested) |
|---|---|---|---|
| Demucs | `pip install demucs` | voice away from the band | ~1 min per 3-minute song |
| audio-separator + karaoke model | `pip install "audio-separator[cpu]" audioread` | lead away from backing | ~5 min per 50 s |
| Whisper | `pip install openai-whisper` | the words and their times | ~30 s per 40 s (model `small`) |

If PyTorch is slow to install, `pip install torch --index-url https://download.pytorch.org/whl/cpu`
first gets the smaller CPU-only build. Models download on first use (Hugging Face, GitHub,
OpenAI hosts). `separate` says what's missing and how to install it.

## Lead, backing and duets

A face should sing one voice. A song's vocal stem holds every voice: the lead, the
harmonies, a chorus answering. Split them, and give each element its own mouth track.

1. **A karaoke model** (best): it splits a vocal stem into lead and backing. With
   `pip install "audio-separator[cpu]" audioread`:
   ```bash
   audio-separator stems/htdemucs/Song/vocals.wav -m mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt \
       --output_dir parts --output_format WAV
   ```
   "(Vocals)" in the output name is the **lead**, "(Instrumental)" is the **backing**. It
   is slow on a CPU (about 5 minutes per 50 seconds of song in testing), so separate only
   the sung part you need: cut that stretch first (`ffmpeg -ss 50 -t 50 -i vocals.wav
   clip.wav`) and tell `make` where it starts with `--vocals-offset 50`.
   `UVR_MDXNET_KARA_2.onnx` is a faster, rougher karaoke model.
2. **The stereo trick** (`--part lead` / `--part backing` with a stereo stem): the lead
   is often mixed dead centre and backing vocals spread wide. Free and instant, but it
   only works on songs mixed that way (it failed on "Hot Chocolate"). Check the result.
3. **By hand** (`--spans`): list the stretches that belong to this singer,
   `--spans "1:00-1:07.5,1:17-1:30"`. Right for duets that trade lines, and for fixing
   the few lines a model gave to the wrong voice.

Then make one track per voice and one `faces` entry per element:

```bash
python $S/lor_lipsync.py make Song.mp3 --vocals lead.wav --vocals-offset 50 --words lead_words.json --words-offset 50 \
    --start 60 --end 90 --out lead.mouth.json
python $S/lor_lipsync.py make Song.mp3 --vocals backing.wav --vocals-offset 50 --start 60 --end 90 --out backing.mouth.json
#   plan.json: "faces": [{"track": "lead.mouth.json", "face": "santa_face.json"},
#                        {"track": "backing.mouth.json", "face": "carolers.json"}]
```

Run Whisper on the **lead** file, so its words are the lead's alone. Backing parts
("ooh", "ah", echoes) usually look right without words.

## Looks that read from the street

- Mouth changes faster than about 1/20 s are merged away; a face can't show more.
- A 2-mouth face is a puppet: only vowels open it, and two syllables in a row always get
  a short close between them (so a fast line reads as "yap-yap-yap", not one long open
  mouth). Faces with more mouths can turn this on with `"puppet": true`.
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

- One voice per face. Separation models split lead from backing, not two leads singing
  at once; split a duet by hand with `--spans`. Rap-speed verses come out rough.
- Heavily processed vocals (vocoder, auto-tune warble, big echo) confuse the voice finder.
- The viewer shows the face exactly as sequenced, but how readable a 4-mouth coro face
  is from the street depends on the prop; S6 playback on the real face is the final check.
