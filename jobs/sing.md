# Job: sing (make a character sing)

A singing face or talking character: face props (the profile's "faces"), or a singing
character drawn on a tree or matrix. Steps: Lyrics and voices → **Watch the faces** (stop) →
Put them in the show.

Read `references/singing_faces.md` first. `job.json` "asks" has who sings ("who": a face prop,
or a character on the tree or matrix), when ("when"), backing singers on another prop
("backing") and maybe lyrics ("lyrics"). If any of that is missing, ask: who sings, when (every
line, the chorus, a spoken part), and what the face does between lines.

```bash
# voices (optional tools: Demucs, a karaoke model, Whisper; separate only the sung part, it's slow on a CPU)
python $S/lor_lipsync.py separate "Song.mp3" --start 0:45 --end 1:30 --split --words --out voices
python $S/lor_lipsync.py make "Song.mp3" --voices voices/voices.json --voice lead --out lead.mouth.json
python $S/lor_lipsync.py make "Song.mp3" --voices voices/voices.json --voice backing --out backing.mouth.json
#   (no tools? --vocals any vocals-only file, --lyrics lyrics.txt, or the mix alone)
python $S/lor_lipsync.py preview "Song.mp3" --track lead.mouth.json --track backing.mouth.json --out faces.html
python $S/lor_lipsync.py faces base.loredit --out face.json          # confirm the guessed parts with the user
#   plan.json: "faces": [{"track": "lead.mouth.json", "face": "face.json"}, ...]   (or `lor_lipsync.py apply`)
python $S/lor_lipsync.py render lead.mouth.json --character tree --size 16x50 --start 45 --end 90 --out art/sing.gif
```

- **Ask for the lyrics** (every repeat written out) and, if they can get one, a **vocals-only
  stem** of the song (Demucs or any vocal remover). The stem is the biggest single win; the mix
  alone works on clear, centred vocals.
- **Read the line starts back** like the tempo report. Where a line is off, put its time in
  front of it (`[1:02.50] Dashing through the snow`) and run `make` again.
- **Lead and backing:** one face sings one voice. Split the stem with a karaoke model (lead vs
  backing), `--part`, or `--spans` by hand, and make a track per element.
- Mouth count follows the face (2, 3, 4, 5 or 10); the track holds all 10 and each face shows
  what it has. A 2-mouth face works like a puppet jaw: open on each syllable, shut between. The
  face map's guesses come from prop names: confirm them before applying.
- **Watch the faces (stop).** Show the preview page (`preview`): one stand-in face per voice and
  mouth count, with the song. "It feels right" is the test. Wait for the user's OK.
- **Put them in the show** as the new file `job.json` "out" names. After applying, look at the
  show viewer (channel effects are exact) on a few sung lines. Put the `.loredit` and
  `faces.html` (as `faces preview.html`) in `out/` and `pack`.
