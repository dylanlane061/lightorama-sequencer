#!/usr/bin/env python3
"""check_lipsync.py: score lor_lipsync.py against synthetic sung songs with known syllable times.

    python check_lipsync.py            # prints the accuracy table (about a minute)
    python check_lipsync.py --quick    # the easy song only

Use it before and after changing lor_lipsync.py: the numbers in references/singing_faces.md
come from here. Two songs are made with make_test_fixture.py --vocal-song:
  easy: three lines, a clear centred voice over drums, bass and panned pads
  hard: the verse four times, the voice at half volume, a held centre pad and a centred
        lead instrument playing in the breaths (it fools the mix-only voice finder)
"Right" = the mouth a 2- or 4-mouth face shows matches the sung vowel (or closed between
syllables), frame by frame, forgiving 30 ms at each syllable edge.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lor_lipsync as LS  # noqa: E402
import make_test_fixture as F  # noqa: E402


def score(truth: list, track: dict) -> dict:
    T = truth[-1][1] + 2
    out = {}
    for n in (2, 4):
        tl, j, ok, tot = LS.timeline(track, n, 0, T), 0, 0, 0
        for i in range(int(T * 100)):
            t = i / 100
            if any(a <= t < a + 0.03 or b - 0.03 <= t < b for a, b, _, _ in truth):
                continue
            while j + 1 < len(tl) and tl[j][1] <= t:
                j += 1
            got = tl[j][2] if tl and tl[j][0] <= t < tl[j][1] else LS.IDLE[n]
            want = LS.IDLE[n]
            for a, b, v, _ in truth:
                if a + 0.03 <= t < b - 0.03:
                    want = LS.REDUCE[n][v]
            tot += 1
            ok += got == want
        out[n] = 100 * ok / tot
    starts = [truth[0][0]] + [truth[i][0] for i in range(1, len(truth)) if truth[i][0] - truth[i - 1][1] > 0.5]
    if track.get("lines"):
        out["lines"] = max(abs(l[0] - s) for l, s in zip(track["lines"], starts)) * 1000
    return out


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="lor_lipsync_check_"))
    songs = [("easy", dict())] + ([] if "--quick" in sys.argv else [("hard", dict(repeats=4, centre_lead=True, vocal_gain=0.5))])
    print(f"{'song':<5} {'inputs':<22} {'2 mouths':>9} {'4 mouths':>9} {'worst line start':>17}")
    for name, kw in songs:
        wav = work / f"{name}.wav"
        F.vocal_song(wav, **kw)
        truth = json.loads((work / f"{name}.truth.json").read_text())["syllables"]
        for label, extra in (("mix only", []), ("mix + lyrics", ["--lyrics", f"{name}.lyrics.txt"]),
                             ("stem only", ["--vocals", f"{name}.vocals.wav"]),
                             ("stem + lyrics", ["--vocals", f"{name}.vocals.wav", "--lyrics", f"{name}.lyrics.txt"])):
            subprocess.run([sys.executable, str(HERE / "lor_lipsync.py"), "make", wav.name, *extra, "--out", "t.json"],
                           cwd=work, capture_output=True, check=True)
            r = score(truth, json.loads((work / "t.json").read_text()))
            ln = f"{r['lines']:.0f} ms" if "lines" in r else "-"
            print(f"{name:<5} {label:<22} {r[2]:>8.1f}% {r[4]:>8.1f}% {ln:>17}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
