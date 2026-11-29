#!/usr/bin/env python3
"""lor_lipsync.py: singing faces. Find the voice in a song, turn it (and the lyrics) into
mouth shapes, and put them on a face: channel props in the layout, or a pixel character
drawn on a tree or matrix.

    python lor_lipsync.py make Song.mp3 --out song.mouth.json                        # from the audio alone
    python lor_lipsync.py make Song.mp3 --vocals vocals.wav --lyrics lyrics.txt --out song.mouth.json
    python lor_lipsync.py make Song.mp3 --vocals vocals.wav --words whisper.json --out song.mouth.json
    python lor_lipsync.py separate Song.mp3 --start 1:00 --end 1:30 --split --words --out voices/   # optional tools
    python lor_lipsync.py make Song.mp3 --voices voices/voices.json --voice lead --out lead.mouth.json
    python lor_lipsync.py import rhubarb.json --out song.mouth.json                  # Rhubarb / Papagayo (MOHO) tracks
    python lor_lipsync.py preview Song.mp3 --track lead.mouth.json --track backing.mouth.json --out faces.html
    python lor_lipsync.py look song.mouth.json --mouths 4 --out mouth.png            # look at it
    python lor_lipsync.py faces base.loredit --out face.json                         # find the face props, guess their roles
    python lor_lipsync.py apply base.loredit --track song.mouth.json --face face.json --out "Song faces.loredit"
    python lor_lipsync.py render song.mouth.json --character tree --size 16x50 --start 12 --end 45 --out art/sing.gif

How it hears the voice (best first):
  1. --vocals: an isolated vocal stem (Demucs, UVR, Moises...). Much the most reliable.
  2. The mix itself: keeps what is in the centre of the stereo image (where the lead voice
     sits), harmonic, in the voice band, above its own background. Works on clear vocals;
     a centred lead guitar or synth can fool it. Mono songs lose the centre trick.

What makes the shapes:
  * --words: word timings from Whisper (or WhisperX) JSON, or Audacity labels. Best.
  * --lyrics: the lyrics as sung. Each syllable is lined up with a syllable the audio heard.
    Lines may start with an LRC time stamp ("[0:12.40] Dashing through the snow"); every
    stamp pins that line, so a few stamps fix a drifting alignment.
  * neither: shapes from loudness and brightness alone (open/closed always right, the
    vowel shape a guess).

The mouth track always holds the 10 Preston Blair mouths that Papagayo, xLights and LOR's
10-mouth faces use (AI E O U etc L WQ MBP FV rest). `--mouths 2|3|4|5|10` (or the face map)
reduces them to the mouths a face really has:
  2  closed, open
  3  closed, half, open
  4  closed, half, open, O            (LOR's original singing faces)
  5  closed, q1, half, q3, open       (closed, 1/4, 1/2, 3/4 and full open, as in SuperStar)
  10 AI, E, O, U, etc, L, WQ, MBP, FV, rest

See references/singing_faces.md for the workflow and what to ask the director.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 22050
NFFT = 1024
HOP = 220                       # ~10 ms frames
FPS = SR / HOP
PB = ["AI", "E", "O", "U", "etc", "L", "WQ", "MBP", "FV", "rest"]

REDUCE = {   # Preston Blair mouth -> the mouth a simpler face shows
    2: {"rest": "closed", "MBP": "closed", "FV": "closed", "etc": "closed", "L": "closed", "WQ": "closed",
        "AI": "open", "E": "open", "O": "open", "U": "open"},          # a puppet: open on each syllable's vowel
    3: {"rest": "closed", "MBP": "closed", "FV": "closed",
        "E": "half", "etc": "half", "L": "half", "U": "half", "WQ": "half", "AI": "open", "O": "open"},
    4: {"rest": "closed", "MBP": "closed", "FV": "closed",
        "E": "half", "etc": "half", "L": "half", "AI": "open", "O": "O", "U": "O", "WQ": "O"},
    5: {"rest": "closed", "MBP": "closed", "FV": "q1", "etc": "q1", "WQ": "q1", "U": "q1",
        "E": "half", "L": "half", "O": "q3", "AI": "open"},
    10: {k: k for k in PB},
}
SHAPES = {2: ["closed", "open"], 3: ["closed", "half", "open"], 4: ["closed", "half", "open", "O"],
          5: ["closed", "q1", "half", "q3", "open"], 10: PB}
IDLE = {2: "closed", 3: "closed", 4: "closed", 5: "closed", 10: "rest"}

# CMU (ARPAbet) phoneme -> Preston Blair mouth (Papagayo's table)
ARPA = {"AA": "AI", "AE": "AI", "AH": "AI", "AO": "O", "AW": "O", "AY": "AI", "EH": "E", "ER": "E",
        "EY": "E", "IH": "AI", "IY": "E", "OW": "O", "OY": "WQ", "UH": "U", "UW": "U",
        "B": "MBP", "M": "MBP", "P": "MBP", "F": "FV", "V": "FV", "L": "L", "W": "WQ",
        "CH": "etc", "D": "etc", "DH": "etc", "G": "etc", "HH": "etc", "JH": "etc", "K": "etc",
        "N": "etc", "NG": "etc", "R": "etc", "S": "etc", "SH": "etc", "T": "etc", "TH": "etc",
        "Y": "etc", "Z": "etc", "ZH": "etc"}
ARPA_VOWELS = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}
RHUBARB = {"A": "MBP", "B": "etc", "C": "E", "D": "AI", "E": "O", "F": "U", "G": "FV", "H": "L", "X": "rest"}


def t_of(x) -> float:
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().lower().rstrip("s")
    if ":" in s:
        m, sec = s.split(":", 1)
        return int(m) * 60 + float(sec)
    return float(s)


def fmt(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:05.2f}"


# ============================================================================ audio
def load_stereo(path: Path) -> np.ndarray:
    """(2, n) float32 at SR. Mono files come back as two identical channels."""
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path)) as w:
                sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
                raw = w.readframes(n)
            dt = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
            y = np.frombuffer(raw, dt).astype(np.float32)
            if sw == 1:
                y -= 128
            y = y.reshape(-1, ch).T
            y = np.vstack([y[0], y[1] if ch > 1 else y[0]])
            if sr != SR:
                t_old = np.arange(y.shape[1]) / sr
                t_new = np.arange(int(y.shape[1] * SR / sr)) / SR
                y = np.vstack([np.interp(t_new, t_old, c) for c in y]).astype(np.float32)
            return y / float(np.abs(y).max() or 1)
        except (wave.Error, KeyError):
            pass
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg is needed to read this file (Windows: winget install ffmpeg), or convert it to WAV")
    out = subprocess.run([exe, "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).reshape(-1, 2).T.copy()


def _frames(y: np.ndarray) -> np.ndarray:
    y = np.pad(y, (NFFT // 2, NFFT))                 # frame i is centred on i * HOP
    n = 1 + max(0, (len(y) - NFFT - NFFT // 2) // HOP)
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    return y[idx] * np.hanning(NFFT).astype(np.float32)


def _movavg(x: np.ndarray, n: int, axis: int) -> np.ndarray:
    if n <= 1:
        return x
    pad = [(0, 0)] * x.ndim
    pad[axis] = (n // 2, n - 1 - n // 2)
    c = np.cumsum(np.pad(x, pad, mode="edge"), axis=axis, dtype=np.float64)
    c = np.concatenate([np.zeros_like(np.take(c, [0], axis=axis)), c], axis=axis)
    hi = np.take(c, np.arange(n, c.shape[axis]), axis=axis)
    lo = np.take(c, np.arange(0, c.shape[axis] - n), axis=axis)
    return ((hi - lo) / n).astype(np.float32)


def _rolling(x: np.ndarray, n: int, fn) -> np.ndarray:
    xp = np.pad(x, (n // 2, n - 1 - n // 2), mode="edge")
    return fn(np.lib.stride_tricks.sliding_window_view(xp, n), axis=1)


def voice_features(song: Path, vocals: Path | None, part: str = "all", vocals_offset: float = 0.0) -> dict:
    """Per-frame voice level (0..1) and brightness, from a stem or from the mix's centre.
    part: "lead" keeps the centre of a stereo stem, "backing" its sides (lead singers are
    usually mixed in the centre and backing vocals spread wide)."""
    src = vocals or song
    y = load_stereo(src)
    if vocals is not None and vocals_offset > 0:    # a stem made from a clip: put it back at song time
        y = np.concatenate([np.zeros((2, int(vocals_offset * SR)), np.float32), y], axis=1)
    mono_src = bool(np.allclose(y[0], y[1], atol=1e-4))
    if part != "all" and (vocals is None or mono_src):
        raise SystemExit("--part needs a stereo vocal stem (--vocals); for a mono stem use a karaoke model "
                         "(references/singing_faces.md) or --spans")
    fmax_bin = int(4000 / (SR / NFFT)) + 1
    mags = []
    chunk = 4000
    fl, fr = _frames(y[0]), _frames(y[1])
    for i in range(0, len(fl), chunk):
        L = np.fft.rfft(fl[i:i + chunk], axis=1)[:, :fmax_bin]
        R = np.fft.rfft(fr[i:i + chunk], axis=1)[:, :fmax_bin]
        if part == "backing":                       # the sides: whatever isn't the same in both channels
            mags.append((np.abs(L - R) / 2).astype(np.float32))
        elif (vocals is not None and part == "all") or mono_src:
            mags.append((np.abs(L + R) / 2).astype(np.float32))
        else:   # keep what both channels share: the centre of the stereo image
            sim = 2 * np.real(L * np.conj(R)) / (np.abs(L) ** 2 + np.abs(R) ** 2 + 1e-12)
            mags.append((np.abs(L + R) / 2 * np.clip(sim, 0, 1) ** 3).astype(np.float32))
    M = np.concatenate(mags)
    del fl, fr
    # harmonic (steady across time) vs percussive (spread across frequency): keep the harmonic part
    Ht = _movavg(M, 9, axis=0)
    Pf = _movavg(M, 9, axis=1)
    M = M * (Ht ** 2 / (Ht ** 2 + Pf ** 2 + 1e-12))
    f = np.fft.rfftfreq(NFFT, 1 / SR)[:fmax_bin]
    low = (M[:, (f >= 250) & (f < 1100)] ** 2).sum(axis=1)
    high = (M[:, (f >= 1800) & (f < 3800)] ** 2).sum(axis=1)
    v = 10 * np.log10(low + high + 1e-10)
    ref = float(np.percentile(v, 95))            # the song's loud singing (or loudest centre sound)
    v = np.maximum(v, ref - 40)                  # digital silence is not 100 dB below everything else
    bright = high / (low + high + 1e-10)
    # above its own background: a held pad or a constant hum sits at the floor and drops out
    floor = _rolling(v, int(1.2 * FPS) | 1, np.min)
    floor = _movavg(floor, int(0.4 * FPS), axis=0)
    act = np.maximum(0, v - floor - 2.0)
    gate = v > ref - 30                          # far below the singing: stays shut
    act *= gate
    dec = 10
    top = _rolling(act[::dec], int(8 * FPS / dec) | 1, lambda a, axis: np.percentile(a, 95, axis=axis))
    # scale against the song's own loud singing too, so drum leakage in a quiet bar stays small
    loud = np.percentile(act[act > 1.0], 90) if (act > 1.0).sum() > FPS else 8.0
    top = np.maximum(np.interp(np.arange(len(act)), np.arange(len(top)) * dec, top), max(8.0, 0.55 * loud))
    level = np.clip(act / top, 0, 1)
    level = _movavg(level, 3, axis=0)
    source = "vocal stem" if vocals else ("mono mix (no centre trick)" if mono_src else "stereo mix centre")
    if part != "all":
        source += f" ({'centre: lead' if part == 'lead' else 'sides: backing'})"
    return {"level": level, "bright": bright, "fps": FPS, "duration": y.shape[1] / SR, "source": source}


def segment(feat: dict, on=0.30, off=0.14) -> tuple[list, list]:
    """Sung stretches (voiced segments) and syllable nuclei inside them."""
    lv, fps = feat["level"], feat["fps"]
    segs, inside, s0 = [], False, 0
    for i, x in enumerate(lv):
        if not inside and x >= on:
            inside, s0 = True, i
            while s0 > 0 and lv[s0 - 1] > off:
                s0 -= 1
        elif inside and x < off:
            inside = False
            segs.append([s0, i])
    if inside:
        segs.append([s0, len(lv)])
    merged = []
    for a, b in segs:   # bridge tiny gaps, drop blips
        if merged and a - merged[-1][1] < 0.06 * fps:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    segs = [s for s in merged if s[1] - s[0] >= 0.12 * fps and (lv[s[0]:s[1]] >= on).sum() >= 0.06 * fps]
    nuclei = []
    gap_min = int(0.11 * fps)
    for a, b in segs:
        x = lv[a:b]
        peaks = [i for i in range(1, len(x) - 1) if x[i] >= x[i - 1] and x[i] > x[i + 1] and x[i] >= on]
        if not peaks:
            peaks = [int(np.argmax(x))]
        kept = []   # keep peaks that stand out from the dip before them
        for p in peaks:
            if kept:
                dip = x[kept[-1]:p + 1].min()
                if p - kept[-1] < gap_min or min(x[kept[-1]], x[p]) - dip < 0.12:
                    if x[p] > x[kept[-1]]:
                        kept[-1] = p
                    continue
            kept.append(p)
        bounds = [0] + [kept[k] + int(np.argmin(x[kept[k]:kept[k + 1] + 1])) for k in range(len(kept) - 1)] + [len(x)]
        for k, p in enumerate(kept):
            s, e = bounds[k], bounds[k + 1]
            w = x[s:e] + 1e-6
            nuclei.append({"s": (a + s) / fps, "p": (a + p) / fps, "e": (a + e) / fps, "lv": float(x[p]),
                           "br": float((feat["bright"][a + s:a + e] * w).sum() / w.sum()),
                           "dip": float(x[p] - x[s]) if k else 1.0})
    phrases = []
    for a, b in segs:
        t0, t1 = a / fps, b / fps
        if phrases and t0 - phrases[-1][1] < 0.45:
            phrases[-1][1] = t1
        else:
            phrases.append([t0, t1])
    return phrases, nuclei


# ============================================================================ words -> mouths
_CMU = None


def cmu():
    global _CMU
    if _CMU is None:
        try:
            import cmudict  # optional: pip install cmudict
            _CMU = cmudict.dict()
        except Exception:  # noqa: BLE001
            _CMU = {}
    return _CMU


# letter rules for words the dictionary lacks: (letters, mouth, is_vowel), longest match first
RULES = [("igh", "AI", 1), ("tch", "etc", 0), ("ough", "O", 1),
         ("ee", "E", 1), ("ea", "E", 1), ("ie", "E", 1), ("ey", "E", 1), ("ei", "E", 1), ("ai", "E", 1),
         ("ay", "E", 1), ("oo", "U", 1), ("ou", "O", 1), ("ow", "O", 1), ("oa", "O", 1), ("oe", "O", 1),
         ("oi", "WQ", 1), ("oy", "WQ", 1), ("au", "O", 1), ("aw", "O", 1), ("ue", "U", 1), ("ew", "U", 1),
         ("qu", "WQ", 0), ("wh", "WQ", 0), ("th", "etc", 0), ("sh", "etc", 0), ("ch", "etc", 0),
         ("ck", "etc", 0), ("ng", "etc", 0), ("ph", "FV", 0), ("gh", "", 0),
         ("a", "AI", 1), ("e", "E", 1), ("i", "AI", 1), ("o", "O", 1), ("u", "AI", 1),
         ("m", "MBP", 0), ("b", "MBP", 0), ("p", "MBP", 0), ("f", "FV", 0), ("v", "FV", 0),
         ("w", "WQ", 0), ("l", "L", 0)]


def rule_phones(word: str) -> list[tuple[str, bool]]:
    w = word.lower().strip("'")
    if len(w) > 2 and w.endswith("e") and w[-2] not in "aeiouyl" and re.search(r"[aeiouy]", w[:-1]):
        w = w[:-1]                                              # silent final e (snow-flake, ride)
    out, i = [], 0
    while i < len(w):
        ch = w[i]
        if ch == "y":
            first = i == 0 or w[i - 1] in "aeiou"
            out.append(("etc", False) if first else ("AI" if len(w) <= 3 and i == len(w) - 1 else "E", True))
            i += 1
            continue
        if w.endswith("le") and i == len(w) - 2 and i > 0 and w[i - 1] not in "aeiou":
            out += [("etc", True), ("L", False)]                # jin-gle, mid-dle
            break
        for k, mouth, vow in RULES:
            if w.startswith(k, i):
                if mouth:
                    out.append((mouth, bool(vow)))
                i += len(k)
                break
        else:
            if ch.isalpha():
                out.append(("etc", False))
            i += 1
    return out


# common song words the letter rules get wrong (ARPAbet), used when cmudict isn't installed
COMMON = {w: p.split() for w, p in {
    "the": "DH AH", "a": "AH", "to": "T UW", "do": "D UW", "you": "Y UW", "your": "Y AO R", "who": "HH UW",
    "two": "T UW", "too": "T UW", "through": "TH R UW", "true": "T R UW", "all": "AO L", "ball": "B AO L",
    "fall": "F AO L", "call": "K AO L", "walk": "W AO K", "talk": "T AO K", "love": "L AH V", "of": "AH V",
    "come": "K AH M", "some": "S AH M", "one": "W AH N", "was": "W AA Z", "are": "AA R", "i": "AY",
    "my": "M AY", "by": "B AY", "be": "B IY", "we": "W IY", "he": "HH IY", "she": "SH IY", "me": "M IY",
    "no": "N OW", "go": "G OW", "so": "S OW", "snow": "S N OW", "know": "N OW", "christmas": "K R IH S M AH S",
    "santa": "S AE N T AH", "claus": "K L AO Z", "noel": "N OW EH L", "gloria": "G L AO R IY AH",
    "hallelujah": "HH AE L AH L UW Y AH", "silent": "S AY L AH N T", "holy": "HH OW L IY",
    "jesus": "JH IY Z AH S", "world": "W ER L D", "heart": "HH AA R T", "here": "HH IY R", "there": "DH EH R",
    "where": "W EH R", "were": "W ER", "said": "S EH D", "says": "S EH Z", "does": "D AH Z", "eyes": "AY Z",
    "night": "N AY T", "light": "L AY T", "bright": "B R AY T", "tree": "T R IY", "sleigh": "S L EY",
    "reindeer": "R EY N D IH R", "jingle": "JH IH NG G AH L", "bells": "B EH L Z", "rock": "R AA K",
}.items()}


def word_phones(word: str) -> list[tuple[str, bool]]:
    w = word.lower().strip("'")
    d = cmu().get(w) or ([COMMON[w]] if w in COMMON else None)
    if d:
        return [(ARPA.get(re.sub(r"\d", "", p), "etc"), re.sub(r"\d", "", p) in ARPA_VOWELS) for p in d[0]]
    return rule_phones(word)


def syllables(word: str) -> list[dict]:
    ph = word_phones(word)
    vow = [i for i, (_, v) in enumerate(ph) if v]
    if not vow:                                    # "hmm", "mm": one closed-mouth syllable
        return [{"text": word, "onset": [], "vowel": ph[0][0] if ph else "MBP", "coda": []}]
    out = []
    for k, vi in enumerate(vow):
        # consonants between two vowels: one goes to the next syllable; of two or more, the first stays behind
        lo = 0 if k == 0 else vow[k - 1] + (1 if vi - vow[k - 1] - 1 <= 1 else 2)
        out.append({"lo": lo, "vi": vi, "hi": len(ph)})
    for k in range(len(out) - 1):
        out[k]["hi"] = out[k + 1]["lo"]
    res = []
    for k, s in enumerate(out):
        res.append({"text": word if k == 0 else "-", "onset": [m for m, _ in ph[s["lo"]:s["vi"]]],
                    "vowel": ph[s["vi"]][0], "coda": [m for m, _ in ph[s["vi"] + 1:s["hi"]]]})
    return res


WORD_RE = re.compile(r"[A-Za-z][A-Za-z']*")
STAMP_RE = re.compile(r"^\s*\[(\d+):(\d+(?:\.\d+)?)\]")


def parse_lyrics(text: str, keep_parens: bool = False) -> list[dict]:
    """Lines: {"t": anchor seconds or None, "text", "syl": [...]}. Section labels like
    [Chorus] and blank lines are skipped; LRC stamps pin a line; (backing vocals) are dropped
    unless keep_parens."""
    lines = []
    for raw in text.splitlines():
        t = None
        m = STAMP_RE.match(raw)
        while m:
            t = int(m.group(1)) * 60 + float(m.group(2)) if t is None else t
            raw = raw[m.end():]
            m = STAMP_RE.match(raw)
        raw = re.sub(r"\[[^\]]*\]", "", raw)
        if not keep_parens:                      # (backing vocals) belong to someone else
            raw = re.sub(r"\([^)]*\)", "", raw)
        raw = raw.strip()
        words = WORD_RE.findall(raw)
        if not words:
            continue
        syl = []
        for w in words:
            ss = syllables(w)
            for j, s in enumerate(ss):
                s["word_start"] = j == 0
            syl += ss
        syl[0]["line_start"] = True
        lines.append({"t": t, "text": raw, "syl": syl})
    return lines


# ============================================================================ alignment
def align(syl: list[dict], nuc: list[dict], t0: float, t1: float) -> list[tuple[float, float]]:
    """Line each lyric syllable up with one or more heard syllables (dynamic programming).
    Heard syllables can be skipped (an instrument, a breath), held over several (a long note),
    or shared (a fast run the ear blurred together). Line starts prefer a pause."""
    K, M = len(syl), len(nuc)
    if K == 0:
        return []
    if M == 0:
        step = (t1 - t0) / K
        return [(t0 + i * step, t0 + (i + 1) * step) for i in range(K)]
    gap = [9.0] + [nuc[j]["s"] - nuc[j - 1]["e"] + (nuc[j]["p"] - nuc[j - 1]["p"]) * 0.2 for j in range(1, M)]
    INF = 1e18
    D = [[INF] * (M + 1) for _ in range(K + 1)]
    back = [[None] * (M + 1) for _ in range(K + 1)]
    D[0][0] = 0.0

    def boundary(i, k):          # syllable i starts at heard syllable k
        g = gap[k]
        if syl[i].get("line_start"):
            return 1.6 * (1 - min(g / 0.5, 1.0))
        return 0.5 if g > 0.8 else (0.15 if syl[i].get("word_start") is False and g > 0.3 else 0.0)

    for j in range(1, M + 1):
        skip = 0.35 + 1.2 * nuc[j - 1]["lv"]
        for i in range(0, K + 1):
            best, arg = D[i][j - 1] + skip, ("skip", 0)
            if i:
                for c in range(1, min(6, j) + 1):              # syllable i-1 held over c heard syllables
                    prev = D[i - 1][j - c]
                    if prev >= INF:
                        continue
                    # a held note rarely crosses real silence: each gap inside it costs
                    inner = sum(0.9 + (1.2 if gap[q] > 0.35 else 0) for q in range(j - c + 1, j) if gap[q] > 0.12)
                    cost = prev + 0.55 * (c - 1) + inner + boundary(i - 1, j - c)
                    if cost < best:
                        best, arg = cost, ("take", c)
                for k in (2, 3):                                # k syllables squeezed into one
                    if i - k >= 0 and D[i - k][j - 1] < INF:
                        if any(syl[q].get("line_start") for q in range(i - k + 1, i)):
                            continue
                        cost = D[i - k][j - 1] + 0.9 * (k - 1) + boundary(i - k, j - 1)
                        if cost < best:
                            best, arg = cost, ("squeeze", k)
            D[i][j], back[i][j] = best, arg
    spans: list = [None] * K
    i, j = K, M
    while i > 0 and j > 0:
        kind, c = back[i][j]
        if kind == "skip":
            j -= 1
        elif kind == "take":
            spans[i - 1] = (nuc[j - c]["s"], nuc[j - 1]["e"])
            i, j = i - 1, j - c
        else:
            s, e = nuc[j - 1]["s"], nuc[j - 1]["e"]
            for q in range(c):
                spans[i - c + q] = (s + (e - s) * q / c, s + (e - s) * (q + 1) / c)
            i, j = i - c, j - 1
    last = t0
    for q in range(K):                                  # anything left over gets a short slot
        if spans[q] is None:
            spans[q] = (last, last + 0.15)
        last = spans[q][1]
    return spans


def place_phones(sy: dict, s: float, e: float) -> list[list]:
    """Onset consonants, the vowel, coda consonants inside one syllable's time."""
    d = max(e - s, 0.05)
    con = min(0.07, d * 0.18)
    on = sy["onset"][-2:]
    co = sy["coda"][:2]
    out, t = [], s
    for m in on:
        out.append([t, t + con, m])
        t += con
    v_end = e - con * len(co)
    out.append([t, max(v_end, t + 0.04), sy["vowel"], sy.get("text", "")])
    t = max(v_end, t + 0.04)
    for m in co:
        out.append([t, min(e, t + con), m])
        t += con
    return [c for c in out if c[1] - c[0] > 0.005]


def mouths_from_audio(nuc: list[dict]) -> list[list]:
    """No lyrics: open with the voice, close in the dips, guess the vowel from brightness."""
    if not nuc:
        return []
    br = np.array([n["br"] for n in nuc])
    rank = br.argsort().argsort() / max(len(nuc) - 1, 1)
    cues = []
    for n, r in zip(nuc, rank):
        lv = n["lv"]
        if lv < 0.4:
            m = "etc"
        elif r > 0.72:
            m = "E" if lv < 0.8 else "AI"
        elif r < 0.25:
            m = "U" if lv < 0.6 else "O"
        else:
            m = "AI" if lv > 0.5 else "E"
        s, e = n["s"], n["e"]
        if n.get("dip", 0) > 0.35 and cues:     # a clear dip before it: lips meet (b, m, p) for a moment
            cues.append([s, min(e, s + 0.06), "MBP"])
            s += 0.06
        cues.append([s, e, m])
    return cues


def tidy(cues: list[list], min_len=0.05) -> list[list]:
    cues = sorted([c for c in cues if c[1] > c[0]], key=lambda c: c[0])
    out: list[list] = []
    for c in cues:
        c = list(c)
        if out and c[0] < out[-1][1]:
            c[0] = out[-1][1]
            if c[1] - c[0] < 0.01:
                continue
        if out and out[-1][2] == c[2] and c[0] - out[-1][1] < 0.011:
            out[-1][1] = c[1]
            continue
        out.append(c)
    res: list[list] = []
    for c in out:                    # fold slivers into the neighbour before them
        if c[1] - c[0] < min_len and res and c[0] - res[-1][1] < 0.011:
            res[-1][1] = c[1]
            continue
        res.append(c)
    return [[round(c[0], 3), round(c[1], 3), *c[2:]] for c in res]


def blinks(t0: float, t1: float, seed: int) -> list[float]:
    rng = random.Random(seed)
    out, t = [], t0 + rng.uniform(1.0, 3.0)
    while t < t1 - 0.3:
        out.append(round(t, 2))
        t += rng.uniform(2.2, 5.0) if rng.random() > 0.15 else 0.35   # now and then a double blink
    return out


# ============================================================================ word timing files
def load_words(path: Path) -> list[dict]:
    """Whisper / WhisperX JSON ({segments:[{words:[...]}]}, {word_segments:[...]}, or a list),
    or Audacity labels (start<TAB>end<TAB>word)."""
    txt = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(txt)
        if isinstance(data, dict) and "segments" in data:
            ws = [w for s in data["segments"] for w in s.get("words", [])]
        elif isinstance(data, dict) and "word_segments" in data:
            ws = data["word_segments"]
        else:
            ws = data
        out = [{"word": str(w.get("word", w.get("text", ""))).strip(), "start": float(w["start"]), "end": float(w["end"])}
               for w in ws if "start" in w and "end" in w]
    else:
        out = []
        for line in txt.splitlines():
            bits = line.split("\t")
            if len(bits) >= 3:
                out.append({"word": bits[2].strip(), "start": float(bits[0]), "end": float(bits[1])})
    return [w for w in out if WORD_RE.search(w["word"])]


# ============================================================================ make / import
def cmd_make(args) -> int:
    song = Path(args.song)
    if args.voices:                                 # files from `separate`
        man_path = Path(args.voices)
        man = json.loads(man_path.read_text(encoding="utf-8"))
        v = man["voices"].get(args.voice)
        if not v:
            raise SystemExit(f"{man_path} has no {args.voice!r} voice (it has: {', '.join(man['voices'])})")
        args.vocals = args.vocals or str(man_path.parent / v["audio"])
        args.vocals_offset = args.vocals_offset or float(man.get("offset", 0))
        if v.get("words") and not args.words and not args.lyrics:
            args.words = str(man_path.parent / v["words"])
            args.words_offset = args.words_offset or float(man.get("offset", 0))
    feat = voice_features(song, Path(args.vocals) if args.vocals else None, args.part, args.vocals_offset)
    if args.vocals_offset and args.start is None:
        args.start = args.vocals_offset             # nothing is known before the stem starts
    phrases, nuc = segment(feat)
    t0 = t_of(args.start) if args.start is not None else 0.0
    t1 = t_of(args.end) if args.end is not None else feat["duration"]
    nuc = [n for n in nuc if t0 <= n["p"] < t1]
    phrases = [[max(a, t0), min(b, t1)] for a, b in phrases if b > t0 and a < t1]
    notes, lines_report, cues = [], [], []
    if args.words:
        words = load_words(Path(args.words))
        for w in words:                          # timings from a clip: shift to song time
            w["start"] += args.words_offset
            w["end"] += args.words_offset
        src = f"word timings ({Path(args.words).name})"
        for w in words:
            if not (t0 <= w["start"] < t1):
                continue
            syl = []
            for word in WORD_RE.findall(w["word"]):
                syl += syllables(word)
            inside = [n for n in nuc if w["start"] - 0.05 <= n["p"] <= w["end"] + 0.05]
            spans = align(syl, inside, w["start"], w["end"]) if len(inside) >= len(syl) > 1 else \
                [(w["start"] + (w["end"] - w["start"]) * k / len(syl), w["start"] + (w["end"] - w["start"]) * (k + 1) / len(syl))
                 for k in range(len(syl))]
            for sy, (s, e) in zip(syl, spans):
                cues += place_phones(sy, s, e)
        phrases = phrases or [[w["start"], w["end"]] for w in words]
    elif args.lyrics:
        lines = parse_lyrics(Path(args.lyrics).read_text(encoding="utf-8"), args.keep_parens)
        if not lines:
            raise SystemExit("no words found in the lyrics file")
        src = f"lyrics ({Path(args.lyrics).name})" + (", with time stamps" if any(l["t"] is not None for l in lines) else "")
        blocks, cur = [], {"t": t0, "lines": []}   # lines between two stamps align together
        for ln in lines:
            if ln["t"] is not None:
                if cur["lines"]:
                    blocks.append(cur)
                cur = {"t": ln["t"], "lines": []}
            cur["lines"].append(ln)
        blocks.append(cur)
        for bi, b in enumerate(blocks):
            a = b["t"] - 0.15 if b["lines"][0]["t"] is not None else b["t"]
            z = blocks[bi + 1]["t"] - 0.15 if bi + 1 < len(blocks) else t1
            syl = [s for ln in b["lines"] for s in ln["syl"]]
            inside = [n for n in nuc if a <= n["p"] < z]
            spans = align(syl, inside, a, z)
            k = 0
            for ln in b["lines"]:
                n = len(ln["syl"])
                sp = spans[k:k + n]
                lines_report.append((sp[0][0], sp[-1][1], ln["text"]))
                for sy, (s, e) in zip(ln["syl"], sp):
                    cues += place_phones(sy, s, e)
                k += n
            if len(inside) < len(syl) * 0.6:
                notes.append(f"{fmt(a)}-{fmt(z)}: heard {len(inside)} sung syllables for {len(syl)} in the lyrics; "
                             f"stamp a line or two there, or use --vocals")
    else:
        src = "audio only (loudness and brightness)"
        cues = mouths_from_audio(nuc)
    if args.spans:                                  # only this singer's stretches (a duet, call and response)
        spans = [[t_of(x) for x in sp.split("-", 1)] for sp in args.spans.split(",")]
        clip = lambda items: [[max(a, s0), min(b, s1), *rest] for a, b, *rest in items  # noqa: E731
                              for s0, s1 in spans if b > s0 and a < s1]
        cues, phrases = clip(cues), clip(phrases)
        src += f"; only {args.spans}"
    cues = tidy(cues)
    lv = feat["level"]
    step = max(1, int(round(feat["fps"] / 50)))
    a_i, b_i = int(t0 * feat["fps"]), int(t1 * feat["fps"])
    track = {"tool": "lor_lipsync", "version": 1, "song": song.name, "voice": feat["source"], "shapes_from": src,
             "window": [round(t0, 2), round(t1, 2)],
             "phrases": [[round(a, 2), round(b, 2)] for a, b in phrases],
             "blinks": blinks(t0, t1, args.seed),
             "cues": cues,
             "level": {"fps": round(feat["fps"] / step, 3), "start": round(a_i / feat["fps"], 3),
                       "values": [round(float(x), 2) for x in lv[a_i:b_i:step]]},
             "lines": [[round(a, 2), round(b, 2), t] for a, b, t in lines_report]}
    Path(args.out).write_text(json.dumps(track, separators=(",", ":")), encoding="utf-8")
    sung = sum(b - a for a, b in phrases)
    print(f"wrote {args.out}: voice from {feat['source']}; shapes from {src}")
    print(f"  {len(phrases)} sung phrases ({sung:.0f}s of {t1 - t0:.0f}s), {len(nuc)} sung syllables heard, {len(cues)} mouth cues")
    if not args.vocals and feat["source"] != "vocal stem":
        print("  tip: an isolated vocal stem (--vocals) is much more reliable than the mix")
    if lines_report:
        print("  line starts (check a few against the song; add [m:ss.cc] stamps to pin any that are off):")
        for a, b, t in lines_report[:args.show_lines]:
            print(f"    {fmt(a)}  {t[:60]}")
        if len(lines_report) > args.show_lines:
            print(f"    ... {len(lines_report) - args.show_lines} more (in the track's \"lines\")")
    for n in notes:
        print("  note:", n)
    return 0


def cmd_import(args) -> int:
    p = Path(args.file)
    txt = p.read_text(encoding="utf-8", errors="replace")
    cues, src = [], ""
    off = args.offset
    if p.suffix.lower() == ".json" and "mouthCues" in txt:       # Rhubarb Lip Sync JSON
        for c in json.loads(txt)["mouthCues"]:
            cues.append([c["start"] + off, c["end"] + off, RHUBARB.get(c["value"], "etc")])
        src = "Rhubarb Lip Sync"
    elif txt.lstrip().lower().startswith("mohoswitch"):          # Papagayo / Rhubarb MOHO switch export
        rows = [ln.split() for ln in txt.splitlines()[1:] if len(ln.split()) >= 2]
        pts = [((int(f) - 1) / args.fps + off, m) for f, m in rows]
        for k, (t, m) in enumerate(pts):
            end = pts[k + 1][0] if k + 1 < len(pts) else t + 0.2
            m = m if m in PB else RHUBARB.get(m, "etc")
            cues.append([t, end, m])
        src = f"MOHO switch file at {args.fps} fps"
    else:                                                        # Rhubarb TSV: time<TAB>shape
        rows = [ln.split("\t") for ln in txt.splitlines() if "\t" in ln]
        pts = [(float(a) + off, b.strip()) for a, b in rows]
        for k, (t, m) in enumerate(pts):
            end = pts[k + 1][0] if k + 1 < len(pts) else t + 0.2
            cues.append([t, end, RHUBARB.get(m, m if m in PB else "etc")])
        src = "Rhubarb TSV"
    cues = [c for c in cues if c[2] != "rest"]
    if not cues:
        raise SystemExit(f"no mouth cues found in {p}")
    t0, t1 = min(c[0] for c in cues), max(c[1] for c in cues)
    phrases = []
    for c in cues:
        if phrases and c[0] - phrases[-1][1] < 0.45:
            phrases[-1][1] = c[1]
        else:
            phrases.append([c[0], c[1]])
    w0 = t_of(args.start) if args.start is not None else 0.0
    w1 = t_of(args.end) if args.end is not None else t1 + 1
    track = {"tool": "lor_lipsync", "version": 1, "song": "", "voice": src, "shapes_from": src,
             "window": [w0, round(w1, 2)], "phrases": [[round(a, 2), round(b, 2)] for a, b in phrases],
             "blinks": blinks(w0, w1, args.seed), "cues": tidy(cues), "lines": []}
    Path(args.out).write_text(json.dumps(track, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {args.out}: {len(track['cues'])} mouth cues from {src}, {fmt(t0)}-{fmt(t1)}")
    return 0



# ============================================================================ separate (optional tools)
KARAOKE_MODEL = "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt"
TOOLS = {  # module, how to install it (all free; each pulls in PyTorch, about 1-2 GB, once)
    "demucs": ("demucs", "pip install demucs"),
    "karaoke": ("audio_separator", 'pip install "audio-separator[cpu]" audioread'),
    "whisper": ("whisper", "pip install openai-whisper"),
}


def _have(tool: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(TOOLS[tool][0]) is not None


def _run(cmd: list, what: str) -> None:
    print(f"  {what} ...", flush=True)
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
        raise SystemExit(f"{what} failed:\n  " + "\n  ".join(tail))


def cmd_separate(args) -> int:
    """Song -> vocal stem (Demucs) -> lead and backing (a karaoke model) -> the lead's words
    (Whisper), written to one folder with voices.json for `make --voices`."""
    song, out = Path(args.song), Path(args.out)
    need = ["demucs"] + (["karaoke"] if args.split else []) + (["whisper"] if args.words else [])
    missing = [t for t in need if not _have(t)]
    if missing:
        raise SystemExit("not installed: " + ", ".join(missing) + "\n" +
                         "\n".join(f"  {TOOLS[t][1]}" for t in missing) +
                         "\n(or drop --split / --words, or give make a --vocals stem from any vocal remover)")
    exe = shutil.which("ffmpeg")
    out.mkdir(parents=True, exist_ok=True)
    offset = t_of(args.start) if args.start is not None else 0.0
    src = song
    if args.start is not None or args.end is not None:      # separation is slow: only the part we need
        if not exe:
            raise SystemExit("ffmpeg is needed to cut the clip (or leave out --start/--end)")
        src = out / "clip.wav"
        cmd = [exe, "-v", "error", "-y", "-ss", str(offset), "-i", str(song)]
        if args.end is not None:
            cmd += ["-t", str(t_of(args.end) - offset)]
        _run(cmd + ["-ac", "2", str(src)], f"cutting {fmt(offset)}" + (f"-{fmt(t_of(args.end))}" if args.end else "-end"))
    print(f"separating {song.name} into {out}/  (CPU: Demucs ~1 min per song; the karaoke split ~5 min per 50 s)")
    _run([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", out / "demucs", src],
         "Demucs: the voice away from the band")
    vocals = out / "demucs" / "htdemucs" / src.stem / "vocals.wav"
    if not vocals.exists():
        raise SystemExit(f"Demucs finished but {vocals} is missing")
    voices = {"vocals": {"audio": str(vocals.relative_to(out))}}
    if args.split:
        cli = shutil.which("audio-separator")
        cmd = [cli] if cli else [sys.executable, "-c", "from audio_separator.utils.cli import main; main()"]
        _run(cmd + [vocals, "-m", args.model, "--output_dir", out / "parts", "--output_format", "WAV"],
             "karaoke model: the lead away from the backing singers")
        for name, tag in (("lead", "(Vocals)"), ("backing", "(Instrumental)")):
            hit = sorted((out / "parts").glob(f"*{tag}*"))
            if not hit:
                raise SystemExit(f"the karaoke model wrote no {tag} file in {out / 'parts'}")
            dest = out / f"{name}.wav"
            shutil.copy2(hit[-1], dest)
            voices[name] = {"audio": dest.name}
    if args.words:
        who = "lead" if args.split else "vocals"
        audio = out / voices[who]["audio"]
        _run([sys.executable, "-m", "whisper", audio, "--model", args.whisper_model, "--language", args.language,
              "--word_timestamps", "True", "--output_format", "json", "--output_dir", out / "words"],
             f"Whisper: the words of the {who}")
        voices[who]["words"] = str((out / "words" / (audio.stem + ".json")).relative_to(out))
    man = {"tool": "lor_lipsync", "song": song.name, "offset": offset, "voices": voices}
    (out / "voices.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    print(f"wrote {out / 'voices.json'}: " + ", ".join(voices) + (f" (from {fmt(offset)} in the song)" if offset else ""))
    first = "lead" if args.split else "vocals"
    print("next:")
    print(f"  python lor_lipsync.py make \"{song}\" --voices {out / 'voices.json'} --voice {first} --out {first}.mouth.json")
    if args.split:
        print(f"  python lor_lipsync.py make \"{song}\" --voices {out / 'voices.json'} --voice backing --out backing.mouth.json")
    return 0

# ============================================================================ track -> face timeline
def load_track(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def timeline(track: dict, mouths: int, t0: float, t1: float, idle: str = "closed",
             mapping: dict | None = None, puppet: bool | None = None) -> list[list]:
    """[start, end, mouth] covering t0..t1 in the face's own mouth names.
    puppet (default for 2 mouths): two syllables in a row never blur into one long open
    mouth; the mouth shuts for a moment between them, like a puppet's jaw."""
    red = mapping or REDUCE[mouths]
    rest = red.get("rest", IDLE.get(mouths, "closed"))
    puppet = (mouths == 2) if puppet is None else puppet
    out, t = [], t0
    pad = 0.3
    sing = [[a - pad, b + pad] for a, b in track.get("phrases", [])]

    def fill(a, b):
        if b - a <= 0.005:
            return
        if idle == "dark":
            for s, e in sing:
                lo, hi = max(a, s), min(b, e)
                if hi > lo:
                    out.append([lo, hi, rest])
        else:
            out.append([a, b, rest])
    for c in track["cues"]:
        a, b = max(c[0], t0), min(c[1], t1)
        if b <= a:
            continue
        fill(t, a)
        m = red.get(c[2], rest)
        if puppet and m != rest and out and out[-1][2] == m and a - out[-1][1] < 0.02:
            prev = out[-1]                          # a new syllable: close the jaw first
            cut = min(0.08, 0.4 * (prev[1] - prev[0]))
            prev[1] -= cut
            out.append([prev[1], a, rest])
        out.append([a, b, m])
        t = b
    fill(t, t1)
    merged: list[list] = []
    for c in out:
        if merged and merged[-1][2] == c[2] and c[0] - merged[-1][1] < 0.011:
            merged[-1][1] = c[1]
        else:
            merged.append(list(c))
    return merged


def _union(spans: list) -> list:
    out: list = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] < 0.011:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def part_spans(track: dict, face: dict, t0: float, t1: float) -> dict[str, list]:
    """{part reference: [[start, end], ...]}: when each face part is lit."""
    shapes = face.get("shapes", {})
    mouths = int(face.get("mouths") or len(shapes) or 4)
    mapping = face.get("reduce")      # optional own table: {"AI": "open", ...}
    lit: dict[str, list] = {}
    for a, b, m in timeline(track, mouths, t0, t1, face.get("idle", "closed"), mapping, face.get("puppet")):
        for part in shapes.get(m, []):
            lit.setdefault(part, []).append([a, b])
    bl = [x for x in track.get("blinks", []) if t0 <= x < t1] if face.get("blink", True) else []
    blink_len = float(face.get("blink_length", 0.15))
    if face.get("eyes_open"):
        spans, t = [], t0
        for x in bl:
            spans.append([t, x])
            t = x + blink_len
        spans.append([t, t1])
        for part in face["eyes_open"]:
            lit.setdefault(part, []).extend(spans)
    for part in face.get("eyes_closed", []):
        lit.setdefault(part, []).extend([[x, x + blink_len] for x in bl])
    for part in face.get("always", []):
        lit.setdefault(part, []).append([t0, t1])
    pad = float(face.get("singing_pad", 0.25))
    for part in face.get("singing", []):
        lit.setdefault(part, []).extend([[max(t0, a - pad), min(t1, b + pad)] for a, b in track.get("phrases", [])
                                         if b > t0 and a < t1])
    return {k: [s for s in _union(v) if s[1] - s[0] > 0.02] for k, v in lit.items()}


# ============================================================================ faces in a layout
ROLE_WORDS = [  # (role, words) checked on the part of the name after the face's own name
    ("eyes_closed", ("eyes closed", "eye closed", "eyes shut", "closed eyes", "blink")),
    ("eyes_open", ("eyes open", "eye open", "open eyes", "eyes", "eye")),
    ("singing", ("bow", "star", "topper")),
    ("always", ("outline", "body", "face", "head", "hat", "nose", "tree", "border", "cheeks", "beard")),
]
MOUTH_WORDS = [  # (mouth, words), first match wins; LOR SuperStar's names are "1/4 Open" etc.
    ("q1", ("1/4", "quarter", "1-4")), ("q3", ("3/4", "three quarter", "3-4")),
    ("half", ("1/2", "half", "mid", "medium", "1-2")),
    ("closed", ("closed", "rest", "shut")), ("open", ("full", "wide", "open", "big")),
    ("O", (" o", "oo", "round", "ooh")),
]
PB_TOKENS = {"ai": "AI", "e": "E", "o": "O", "u": "U", "etc": "etc", "l": "L", "wq": "WQ", "mbp": "MBP",
             "fv": "FV", "rest": "rest"}


def _norm(s: str) -> str:
    return " " + re.sub(r"[_\-.()]+", " ", s.lower()).strip() + " "


def find_faces(names: list[str]) -> list[dict]:
    """Group prop names into faces (by what comes before "Mouth") and guess each part's role."""
    mouthy = [n for n in names if re.search(r"mouth|lips", n, re.I)]
    prefixes = []
    for n in mouthy:
        pre = re.split(r"mouth|lips", n, maxsplit=1, flags=re.I)[0].strip(" -_")
        if pre not in prefixes:
            prefixes.append(pre)
    faces = []
    for pre in prefixes:
        parts = [n for n in names if n.startswith(pre)] if pre else mouthy
        face = {"name": pre or "Face", "mouths": 0, "shapes": {}, "eyes_open": [], "eyes_closed": [],
                "always": [], "singing": [], "unsure": []}
        mouth_parts = []
        for n in parts:
            rest = _norm(n[len(pre):]) if pre else _norm(n)
            if re.search(r"mouth|lips", rest):
                mouth_parts.append((n, rest))
                continue
            for role, words in ROLE_WORDS:
                if any(f" {w} " in rest or rest.strip() == w for w in words):
                    face[role].append(n)
                    break
            else:
                face["unsure"].append(n)
        toks = {n: re.sub(r"mouth|lips", " ", r).split() for n, r in mouth_parts}
        pb = {n: PB_TOKENS[t[-1]] for n, t in toks.items() if t and t[-1] in PB_TOKENS}
        if len(set(pb.values())) >= 6:
            face["mouths"] = 10
            for n, m in pb.items():
                face["shapes"].setdefault(m, []).append(n)
        else:
            nums = {n: int(t[-1]) for n, t in toks.items() if t and t[-1].isdigit()}
            if nums and len(nums) == len(mouth_parts):          # "Mouth 1..4": order unknown, assume closed->open
                order = sorted(nums, key=nums.get)
                k = {2: 2, 3: 3, 4: 4}.get(len(order), 5 if len(order) >= 5 else 2)
                face["mouths"] = k
                for name, m in zip(order, SHAPES[k]):
                    face["shapes"].setdefault(m, []).append(name)
                face["unsure"].append(f"mouths are numbered: assumed {', '.join(SHAPES[k])} in number order")
            else:
                for n, r in mouth_parts:
                    for m, words in MOUTH_WORDS:
                        if any(w in r for w in words):
                            face["shapes"].setdefault(m, []).append(n)
                            break
                    else:
                        face["unsure"].append(n)
                have = set(face["shapes"])
                face["mouths"] = 5 if have & {"q1", "q3"} else 4 if "O" in have else 3 if "half" in have else 2
                if face["mouths"] == 4 and "half" not in have and "open" in have:
                    face["unsure"].append("4-mouth face without a half-open mouth: check the shapes")
        faces.append(face)
    return faces


def cmd_faces(args) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lor_plan as P
    show = P.Show(Path(args.sequence))
    names = [show.info[s]["name"] for s in show.order]
    faces = find_faces(names)
    if not faces:
        print("no props with 'mouth' or 'lips' in their names. If the face is one prop with several channels,")
        print("write the face map by hand with \"Prop#0\", \"Prop#1\", ... (channel numbers in S6 order).")
        cand = [n for n in names if show.info[next(s for s in show.order if show.info[s]["name"] == n)]["face"]]
        if cand:
            print("props that look like faces:", ", ".join(cand))
        return 1
    for f in faces:
        print(f"face {f['name']!r}: {f['mouths']} mouths")
        for m in SHAPES[f["mouths"]]:
            print(f"  {m:<7} {', '.join(f['shapes'].get(m, [])) or '(none: that mouth will show nothing)'}")
        for role in ("eyes_open", "eyes_closed", "always", "singing"):
            if f[role]:
                print(f"  {role:<11} {', '.join(f[role])}")
        for u in f["unsure"]:
            print(f"  check: {u}")
        for name in [p for v in f["shapes"].values() for p in v] + f["eyes_open"] + f["always"]:
            sid = next((s for s in show.order if show.info[s]["name"] == name), None)
            if sid and show.info[sid]["kind"] in ("traditional",) and len(show.doc.preview_props().get(sid).get("ChannelGrid", "").split(";")) > 2:
                print(f"  check: {name} has several channels; all of them light (use \"{name}#0\" for one)")
    out = {"faces": [{k: v for k, v in f.items() if k != "unsure"} | {"idle": "closed", "color": "white"} for f in faces]}
    if args.out:
        data = out["faces"][0] if len(faces) == 1 else out
        Path(args.out).write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"wrote {args.out}: check it with the director before applying (which prop is which mouth)")
    return 0


def cmd_apply(args) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lor_plan as P
    out, base = Path(args.out), Path(args.sequence)
    if out.resolve() == base.resolve():
        raise SystemExit("--out must differ from the sequence (apply never edits its input)")
    if out.exists() and not args.force:
        raise SystemExit(f"{out} exists; pass --force to overwrite it")
    entry = {"track": str(Path(args.track).resolve()), "face": str(Path(args.face).resolve()),
             "on_overlap": args.on_overlap}
    if args.start is not None:
        entry["start"] = args.start
    if args.end is not None:
        entry["end"] = args.end
    shutil.copy2(base, out)
    show = P.Show(out)
    c = P.Compiler(show, {"faces": [entry]}, Path.cwd())
    c.run()
    out.write_bytes(show.doc.to_bytes())
    print(f"wrote {out}: {c.count} face effects")
    seen = []
    for w in c.warnings:
        if w not in seen:
            seen.append(w)
    for w in seen[:12]:
        print("warning:", w)
    if len(c.warnings) > 12:
        print(f"({len(c.warnings) - min(12, len(seen))} more warnings)")
    return 0


# ============================================================================ pixel characters
def _rgb(name, default):
    if name is None:
        return default
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lor_motifs as LM
    return LM.color(name)


MOUTH_GEOM = {   # width, height (fractions of the mouth box), extras
    "rest": (0.80, 0.0, ""), "MBP": (0.62, 0.0, "press"), "etc": (0.75, 0.30, "teeth"),
    "E": (0.95, 0.42, "teeth"), "AI": (0.85, 1.0, "tongue"), "O": (0.52, 0.85, ""),
    "U": (0.36, 0.52, ""), "WQ": (0.30, 0.36, "press"), "FV": (0.70, 0.30, "lowteeth"),
    "L": (0.75, 0.62, "tonguetop"),
}


def draw_face(W: int, H: int, mouth: str, eyes_open: bool, character: str, colors: dict, aspect: float) -> np.ndarray:
    from PIL import Image, ImageDraw
    SS = 8
    pw, ph = W * aspect, float(H)                       # physical units: one light row = 1
    cw, ch = int(round(pw * SS)), int(round(ph * SS))
    tall = ph > pw * 1.3
    if tall:                                            # below the squeezed top
        rh = min(ph * 0.62, pw * 1.25)
        box = (0.0, ph * 0.93 - rh, pw, ph * 0.93)
    else:
        box = (pw * 0.04, ph * 0.06, pw * 0.96, ph * 0.94)
    x0, y0, x1, y1 = box
    rw, rh = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    layers = []

    def layer(fn, rgb, thresh=0.4):
        im = Image.new("L", (cw, ch), 0)
        fn(ImageDraw.Draw(im), lambda x, y: (x * SS, y * SS))
        layers.append((im, rgb, thresh))

    def ell(cxu, cyu, wu, hu):
        return lambda d, P: d.ellipse([*P(cxu - wu / 2, cyu - hu / 2), *P(cxu + wu / 2, cyu + hu / 2)], fill=255)

    body, lips, eye = colors["body"], colors["lips"], colors["eyes"]
    if character == "tree":
        layer(lambda d, P: d.rectangle([0, 0, cw, ch], fill=255), body)
        layer(lambda d, P: d.rectangle([*P(0, 0), *P(pw, max(ph * 0.07, 2))], fill=255), colors["star"])
    elif character == "snowman":
        layer(ell(cx, y0 + rh * 0.55, rw * 0.98, rh * 0.86), body)
        layer(lambda d, P: d.rectangle([*P(cx - rw * 0.42, y0 + rh * 0.07), *P(cx + rw * 0.42, y0 + rh * 0.15)], fill=255), colors["hat"])
        layer(lambda d, P: d.rectangle([*P(cx - rw * 0.26, max(0, y0 - rh * 0.22)), *P(cx + rw * 0.26, y0 + rh * 0.1)], fill=255), colors["hat"])
    ey = y0 + rh * (0.38 if character == "snowman" else 0.3)
    ex = rw * 0.22
    ew = max(rw * 0.17, aspect * 1.6)
    eh = max(min(ew, rh * 0.24), 2.0)                   # round in real space where there is room
    # a pupil only where the eye is big enough to hold one (else it reads as a "0")
    pup = character != "snowman" and ew / aspect >= 4 and eh >= 4
    for sx in (-1, 1):
        if eyes_open:
            layer(ell(cx + sx * ex, ey, ew, eh), eye)
            if pup:
                layer(ell(cx + sx * ex, ey + eh * 0.12, ew * 0.42, eh * 0.45), (0, 0, 0), 0.5)
        else:
            layer(lambda d, P, sx=sx: d.rectangle([*P(cx + sx * ex - ew / 2, ey - 0.55), *P(cx + sx * ex + ew / 2, ey + 0.55)], fill=255), eye)
    if character == "snowman":
        layer(lambda d, P: d.polygon([P(cx - aspect * 0.8, ey + rh * 0.09), P(cx + aspect * 0.8, ey + rh * 0.09),
                                      P(cx + aspect * 2.2, ey + rh * 0.15), P(cx - aspect * 0.8, ey + rh * 0.2)],
                                     fill=255), colors["nose"], 0.3)                 # a carrot pointing sideways
    my = y0 + rh * (0.74 if character == "snowman" else 0.7)
    mw, mh = rw * 0.62, rh * 0.30
    w, h, extra = MOUTH_GEOM.get(mouth, MOUTH_GEOM["rest"])
    lw, lh = aspect * 1.05, 1.05                                          # lip thickness: one light each way
    if h <= 0:
        th = 1.5 if extra == "press" else 1.1
        layer(lambda d, P: d.rounded_rectangle([*P(cx - mw * w / 2, my - th / 2), *P(cx + mw * w / 2, my + th / 2)],
                                               radius=th * SS / 2, fill=255), lips)
    else:
        ow, oh = max(mw * w, lw * 3), max(mh * h, lh * 2.6)
        layer(ell(cx, my, ow, oh), lips)
        layer(ell(cx, my, max(ow - 2 * lw, aspect * 0.8), max(oh - 2 * lh, 0.8)), (0, 0, 0), 0.5)
        if extra in ("teeth", "lowteeth"):
            ty = my - oh / 2 + lh if extra == "teeth" else my - 0.2
            layer(lambda d, P: d.rectangle([*P(cx - ow * 0.32, ty), *P(cx + ow * 0.32, ty + 0.9)], fill=255), colors["teeth"], 0.5)
        if extra in ("tongue", "tonguetop"):
            ty = my + oh * 0.12 if extra == "tongue" else my - oh / 2 + lh
            layer(lambda d, P: d.ellipse([*P(cx - ow * 0.22, ty), *P(cx + ow * 0.22, ty + max(oh * 0.25, 1.0))], fill=255), colors["tongue"], 0.45)
    img = np.zeros((H, W, 3), np.float32)
    for im, rgb, th in layers:
        m = np.asarray(im.resize((W, H), Image.BOX), np.float32) / 255
        img[m >= th] = rgb
    return img


CHARACTERS = {
    "face": {"body": (0, 0, 0), "lips": (255, 20, 10), "eyes": (255, 255, 255)},
    "tree": {"body": (0, 170, 30), "lips": (255, 20, 10), "eyes": (255, 255, 255), "star": (255, 176, 0)},
    "snowman": {"body": (255, 255, 255), "lips": (0, 0, 0), "eyes": (0, 0, 0), "nose": (255, 110, 0), "hat": (255, 20, 10)},
}


def cmd_render(args) -> int:
    from PIL import Image
    track = load_track(args.track)
    W, H = (int(v) for v in args.size.lower().split("x"))
    aspect = args.aspect if args.aspect else (2.2 if H > W * 1.6 else 1.0)
    w0, w1 = track.get("window", [0, 0])
    t0 = t_of(args.start) if args.start is not None else w0
    t1 = t_of(args.end) if args.end is not None else w1
    cols = {**CHARACTERS[args.character], "teeth": (255, 255, 255), "tongue": (255, 70, 140)}
    for k in ("body", "lips", "eyes"):
        if getattr(args, k):
            cols[k] = _rgb(getattr(args, k), cols[k])
    tl = timeline(track, 10, t0, t1)
    bl = track.get("blinks", [])
    fps = 20
    n = max(1, int(round((t1 - t0) * fps)))
    cache, frames, j = {}, [], 0
    for i in range(n):
        t = t0 + (i + 0.5) / fps
        while j + 1 < len(tl) and tl[j][1] <= t:
            j += 1
        m = tl[j][2] if tl else "rest"
        eo = not any(x <= t < x + 0.15 for x in bl)
        key = (m, eo)
        if key not in cache:
            cache[key] = Image.fromarray(draw_face(W, H, m, eo, args.character, cols, aspect).astype(np.uint8), "RGB")
        frames.append(cache[key])
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=1000 // fps, loop=0, disposal=1,
                   optimize=False, comment=json.dumps({"tool": "lor_lipsync", "scene": f"singing {args.character}"}).encode())
    print(f"{args.out}: {n} frames x {1000 // fps} ms = {n / fps:.1f}s at {W}x{H} ({fmt(t0)}-{fmt(t1)}); "
          f"place it as one picture effect over exactly that span")
    if args.sheet:
        keys = PB
        tiles = [draw_face(W, H, m, True, args.character, cols, aspect) for m in keys] + \
                [draw_face(W, H, "rest", False, args.character, cols, aspect)]
        s = max(4, 240 // H)
        sheet = Image.new("RGB", (len(tiles) * (W * s + 6), H * s + 22), (40, 40, 40))
        from PIL import ImageDraw
        d = ImageDraw.Draw(sheet)
        for k, tile in enumerate(tiles):
            im = Image.fromarray(tile.astype(np.uint8), "RGB").resize((W * s, H * s), Image.NEAREST)
            sheet.paste(im, (k * (W * s + 6), 20))
            d.text((k * (W * s + 6) + 2, 4), (keys + ["blink"])[k], fill=(230, 230, 230))
        sheet.save(args.sheet)
        print(f"{args.sheet}: every mouth of the {args.character}, to look at")
    return 0


# ============================================================================ look
def cmd_look(args) -> int:
    from PIL import Image, ImageDraw
    track = load_track(args.track)
    w0, w1 = track.get("window", [0, 0])
    t0 = t_of(args.start) if args.start is not None else w0
    t1 = t_of(args.end) if args.end is not None else min(w1, w0 + 30)
    pps = max(20, min(200, int(3600 / max(t1 - t0, 1))))
    names = SHAPES[args.mouths]
    W = int((t1 - t0) * pps) + 90
    lane = 16
    Hh = 70 + lane * len(names) + 40
    im = Image.new("RGB", (W, Hh), (18, 18, 22))
    d = ImageDraw.Draw(im)
    X = lambda t: 80 + int((t - t0) * pps)  # noqa: E731
    for s in range(int(t0), int(t1) + 1):
        d.line([X(s), 0, X(s), Hh], fill=(45, 45, 55))
        d.text((X(s) + 2, Hh - 12), fmt(s)[:-3], fill=(120, 120, 130))
    for a, b in track.get("phrases", []):
        if b > t0 and a < t1:
            d.rectangle([X(max(a, t0)), 4, X(min(b, t1)), 8], fill=(90, 160, 90))
    lv = track.get("level")
    if lv and lv.get("values"):
        pts = [(X(lv["start"] + i / lv["fps"]), 60 - int(46 * v)) for i, v in enumerate(lv["values"])
               if t0 <= lv["start"] + i / lv["fps"] <= t1]
        if len(pts) > 1:
            d.line(pts, fill=(120, 180, 255))
    d.text((4, 30), "voice", fill=(150, 150, 160))
    pal = [(255, 90, 70), (255, 190, 60), (120, 220, 120), (90, 170, 255), (200, 120, 255), (255, 120, 200),
           (120, 230, 230), (230, 230, 120), (200, 200, 200), (110, 110, 110)]
    for k, nm in enumerate(names):
        d.text((4, 68 + k * lane), nm, fill=pal[k % len(pal)])
    for a, b, m in timeline(track, args.mouths, t0, t1):
        k = names.index(m) if m in names else 0
        y = 68 + k * lane
        d.rectangle([X(a), y + 2, max(X(a) + 1, X(b) - 1), y + lane - 3], fill=pal[k % len(pal)])
    for c in track["cues"]:
        if len(c) > 3 and c[3] and c[3] != "-" and t0 <= c[0] < t1:
            d.text((X(c[0]), 52), c[3][:10], fill=(235, 235, 235))
    for x in track.get("blinks", []):
        if t0 <= x < t1:
            d.text((X(x) - 2, 10), "^", fill=(200, 200, 90))
    im.save(args.out)
    print(f"{args.out}: {fmt(t0)}-{fmt(t1)}, {args.mouths} mouths (voice level on top, then one lane per mouth)")
    return 0



# ============================================================================ preview page
VOICE_COLORS = ["#2bd36a", "#6ea8ff", "#ffb21e", "#ff6fb1"]


def cmd_preview(args) -> int:
    """One HTML page: the song clip with each mouth track on stand-in 2- and 4-mouth faces
    (light groups switching, like real props) and a drawn pixel character, to judge the
    movement before anything goes into S6."""
    import base64
    import io
    from PIL import Image
    tracks = [load_track(t) for t in args.track]
    labels = (args.label or []) + [Path(t).stem.replace(".mouth", "") for t in args.track[len(args.label or []):]]
    w0, w1 = tracks[0].get("window", [0, 0])
    t0 = t_of(args.start) if args.start is not None else w0
    t1 = t_of(args.end) if args.end is not None else min(w1, t0 + 60)
    T = t1 - t0
    mouths = sorted({int(m) for m in args.mouths.split(",")})
    voices = []
    for k, (tr, lab) in enumerate(zip(tracks, labels)):
        sh = lambda tl: [[round(a - t0, 3), round(b - t0, 3), m] for a, b, m in tl]  # noqa: E731
        v = {"label": lab, "color": VOICE_COLORS[k % len(VOICE_COLORS)],
             "blinks": [round(b - t0 + 1.3 * k, 2) for b in tr.get("blinks", []) if t0 <= b < t1],
             "words": [[round(c[0] - t0, 3), c[3]] for c in tr["cues"] if len(c) > 3 and c[3] and c[3] != "-" and t0 <= c[0] < t1]}
        for n in set(mouths) | {2, 10}:
            v[f"m{n}"] = sh(timeline(tr, n, t0, t1))
        voices.append(v)
    sprites = None
    if args.character != "none":
        W, H = (int(x) for x in args.size.lower().split("x"))
        cols = {**CHARACTERS[args.character], "teeth": (255, 255, 255), "tongue": (255, 70, 140)}
        aspect = 2.2 if H > W * 1.6 else 1.0
        sprites = {}
        for m in PB + ["blink"]:
            arr = draw_face(W, H, "rest" if m == "blink" else m, m != "blink", args.character, cols, aspect).astype(np.uint8)
            b = io.BytesIO()
            Image.fromarray(arr, "RGB").save(b, "PNG")
            sprites[m] = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg is needed to cut the song clip for the preview")
    clip = subprocess.run([exe, "-v", "error", "-ss", str(t0), "-t", str(T), "-i", str(args.song), "-ac", "2", "-b:a", "96k",
                           "-f", "mp3", "-"], capture_output=True, check=True).stdout
    title = args.title or f"{Path(args.song).stem} singing faces"
    sources = "; ".join(f"<b>{l}</b>: {tr.get('shapes_from', '')}" for l, tr in zip(labels, tracks))
    data = {"title": title, "offset": t0, "dur": T, "mouths": [m for m in mouths if m in (2, 4)] or [2, 4],
            "voices": voices, "sprites": sprites, "pixelName": f"Singing {args.character}, {args.size}",
            "lede": f"<b>{fmt(t0)}–{fmt(t1)}</b> of {Path(args.song).name}. Each face is one voice ({sources})."}
    tpl = (Path(__file__).resolve().parent.parent / "assets" / "lipsync_preview_template.html").read_text(encoding="utf-8")
    html = tpl.replace("__TITLE__", title).replace("__DATA__", json.dumps(data)) \
              .replace("__AUDIO__", "data:audio/mpeg;base64," + base64.b64encode(clip).decode())
    Path(args.out).write_text(html, encoding="utf-8")
    print(f"wrote {args.out}: {fmt(t0)}-{fmt(t1)}, {len(voices)} voice(s): {', '.join(labels)} ({len(html) // 1024} KB)")
    return 0

# ============================================================================ CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("make", help="song (+ vocal stem, lyrics or word timings) -> mouth track JSON")
    s.add_argument("song")
    s.add_argument("--vocals", help="isolated vocal stem (WAV/MP3), lined up with the song")
    s.add_argument("--lyrics", help="lyrics as sung, one line per sung line; [m:ss.cc] stamps pin lines")
    s.add_argument("--words", help="word timings: Whisper/WhisperX JSON or Audacity labels")
    s.add_argument("--voices", help="voices.json from `separate` (sets --vocals, --words and the offsets)")
    s.add_argument("--voice", default="lead", help="which voice in --voices: lead, backing or vocals")
    s.add_argument("--part", default="all", choices=["all", "lead", "backing"],
                   help="with a stereo stem: lead = its centre, backing = its sides")
    s.add_argument("--vocals-offset", type=float, default=0.0,
                   help="song time (s) where the --vocals file starts, when it was cut from a clip")
    s.add_argument("--spans", help="keep only these stretches, e.g. \"1:00-1:12.5,1:20-1:30\" (this singer's lines)")
    s.add_argument("--words-offset", type=float, default=0.0,
                   help="seconds to add to the word times (when Whisper ran on a clip starting there)")
    s.add_argument("--keep-parens", action="store_true", help="sing the (parenthesised) backing lines too")
    s.add_argument("--start"), s.add_argument("--end")
    s.add_argument("--seed", type=int, default=7, help="for the eye blinks")
    s.add_argument("--show-lines", type=int, default=40)
    s.add_argument("--out", required=True)
    s = sub.add_parser("separate", help="vocal stem, lead/backing split and the lead's words (Demucs, karaoke model, Whisper)")
    s.add_argument("song")
    s.add_argument("--start", help="separate only from here (song time); it's slow on a CPU")
    s.add_argument("--end")
    s.add_argument("--split", action="store_true", help="also split lead from backing vocals (karaoke model)")
    s.add_argument("--words", action="store_true", help="also hear the words with Whisper (from the lead if --split)")
    s.add_argument("--model", default=KARAOKE_MODEL, help="karaoke model for audio-separator")
    s.add_argument("--whisper-model", default="small")
    s.add_argument("--language", default="en")
    s.add_argument("--out", required=True, help="folder for the stems and voices.json")
    s = sub.add_parser("import", help="Rhubarb JSON/TSV or a Papagayo MOHO switch file -> mouth track JSON")
    s.add_argument("file")
    s.add_argument("--fps", type=float, default=24.0, help="MOHO files count frames (Papagayo's default is 24)")
    s.add_argument("--offset", type=float, default=0.0, help="seconds to add (if the file starts at a song time)")
    s.add_argument("--start"), s.add_argument("--end")
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--out", required=True)
    s = sub.add_parser("look", help="draw a mouth track as lanes over time")
    s.add_argument("track")
    s.add_argument("--mouths", type=int, default=10, choices=sorted(SHAPES))
    s.add_argument("--start"), s.add_argument("--end")
    s.add_argument("--out", required=True)
    s = sub.add_parser("faces", help="find singing-face props in a sequence and write a face map to check")
    s.add_argument("sequence")
    s.add_argument("--out")
    s = sub.add_parser("apply", help="put a mouth track on a face's props, into a NEW sequence")
    s.add_argument("sequence")
    s.add_argument("--track", required=True)
    s.add_argument("--face", required=True, help="face map JSON (from `faces`, checked)")
    s.add_argument("--start"), s.add_argument("--end")
    s.add_argument("--on-overlap", default="skip", choices=["skip", "replace", "error"])
    s.add_argument("--out", required=True)
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("render", help="a singing character for a pixel tree or matrix (GIF)")
    s.add_argument("track")
    s.add_argument("--character", default="face", choices=sorted(CHARACTERS))
    s.add_argument("--size", default="16x50", help="width x height of the prop's buffer")
    s.add_argument("--aspect", type=float, help="physical width of a column in rows (tree 2.2, matrix 1)")
    s.add_argument("--body"), s.add_argument("--lips"), s.add_argument("--eyes")
    s.add_argument("--start"), s.add_argument("--end")
    s.add_argument("--sheet", help="also write every mouth side by side (PNG) to look at")
    s.add_argument("--out", required=True)
    s = sub.add_parser("preview", help="a page to judge mouth tracks on stand-in faces, with the song")
    s.add_argument("song")
    s.add_argument("--track", action="append", required=True, help="a mouth track; repeat for each voice (lead first)")
    s.add_argument("--label", action="append", help="name for each --track, in order (default: the file name)")
    s.add_argument("--start"), s.add_argument("--end")
    s.add_argument("--mouths", default="2,4", help="which stand-in faces to show: 2, 4 or 2,4")
    s.add_argument("--character", default="tree", choices=sorted(CHARACTERS) + ["none"], help="the drawn character for the first voice")
    s.add_argument("--size", default="16x50")
    s.add_argument("--title")
    s.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    return {"make": cmd_make, "separate": cmd_separate, "import": cmd_import, "look": cmd_look, "faces": cmd_faces,
            "apply": cmd_apply, "render": cmd_render, "preview": cmd_preview}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
