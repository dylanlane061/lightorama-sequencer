#!/usr/bin/env python3
"""selftest.py: check this machine can run the skill, then build a tiny show end to end.

    python selftest.py            # works in a temp folder, prints PASS/FAIL per step

Run it first in any new environment (ChatGPT, Codex, Claude Code, a fresh PC). It needs no
LOR files or songs: it makes a small fake layout and a 20-second click-track song.
"""
from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
results = []


def step(name, fn, required=True):
    try:
        note = fn() or ""
        results.append((name, "PASS", note))
    except Exception as exc:  # noqa: BLE001
        results.append((name, "FAIL" if required else "MISSING (optional)", f"{exc}".splitlines()[0][:160]))
        if required and "--verbose" in sys.argv:
            traceback.print_exc()


def run(*args, cwd):
    out = subprocess.run([PY, *map(str, args)], cwd=cwd, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError((out.stderr or out.stdout).strip().splitlines()[-1] if (out.stderr or out.stdout) else "failed")
    return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""


def lipsync(work):
    """A synthetic sung song and a layout with a 4-mouth face: lyrics -> mouth track -> face props."""
    run(HERE / "make_test_fixture.py", "--vocal-song", "sung.wav", cwd=work)
    run(HERE / "make_test_fixture.py", "faces_source.loredit", "--faces", cwd=work)
    run(HERE / "lor_new.py", "from-preview", "faces_source.loredit", "--audio", "sung.wav", "--out", "faces_base.loredit",
        "--force", cwd=work)
    subprocess.run([PY, str(HERE / "lor_lipsync.py"), "make", "sung.wav", "--lyrics", "sung.lyrics.txt", "--out",
                    "sung.mouth.json"], cwd=work, capture_output=True, check=True)
    run(HERE / "lor_lipsync.py", "faces", "faces_base.loredit", "--out", "face.json", cwd=work)
    out = run(HERE / "lor_lipsync.py", "apply", "faces_base.loredit", "--track", "sung.mouth.json", "--face", "face.json",
              "--out", "faces_show.loredit", "--force", cwd=work)
    run(HERE / "lor_helper.py", "validate", "faces_show.loredit", cwd=work)
    run(HERE / "lor_lipsync.py", "render", "sung.mouth.json", "--character", "tree", "--size", "16x50", "--start", "2",
        "--end", "6", "--out", "sing.gif", cwd=work)
    if shutil.which("ffmpeg"):
        run(HERE / "lor_lipsync.py", "preview", "sung.wav", "--track", "sung.mouth.json", "--out", "faces.html", cwd=work)
    import json
    truth = json.loads((work / "sung.truth.json").read_text())["syllables"]
    lines = json.loads((work / "sung.mouth.json").read_text())["lines"]
    starts = [truth[0][0], truth[6][0], truth[11][0]]
    err = max(abs(a[0] - b) for a, b in zip(lines, starts))
    if err > 0.15:
        raise RuntimeError(f"lyric lines landed {err:.2f}s from where they are sung")
    return f"{out.split(': ', 1)[1]}; lines within {err * 1000:.0f} ms"


def house(work):
    run(HERE / "make_test_fixture.py", "house.loredit", "--house", "--faces", cwd=work)
    run(HERE / "lor_layout.py", "profile", "house.loredit", "house.profile.json", cwd=work)
    import json
    prof = json.loads((work / "house.profile.json").read_text())
    tree = prof["trees"][0]
    if (tree["w"], tree["h"]) != (16, 50) or not prof["has"]["faces"] or not prof["has"]["matrix"]:
        raise RuntimeError(f"profile read wrong: {prof['has']}, tree {tree}")
    return f"{prof['props']} props, tree {tree['w']}x{tree['h']}, {len(prof['faces'])} face"


def goby(work):
    run(HERE / "make_test_fixture.py", "--xlights", "wiz.xsq", cwd=work)
    run(HERE / "lor_goby.py", "study", "wiz.xsq", "--out", "wiz.style.json", cwd=work)
    out = subprocess.run([PY, str(HERE / "lor_goby.py"), "map", "wiz.xsq", "--to", "house.loredit"], cwd=work,
                         capture_output=True, text=True, check=True).stdout
    if "your Mega Tree 16x50" not in out:
        raise RuntimeError("map didn't pair their mega tree with yours")
    import json
    card = json.loads((work / "wiz.style.json").read_text())
    if card["families"]["mega_trees"]["effects"][0] != "spirals" or card["hits_on"].get("Beats") != 1.0:
        raise RuntimeError("the xLights style card is wrong")
    run(HERE / "lor_goby.py", "lift", "house.loredit", "--from", "0", "--to", "5s", "--into", "house.loredit",
        "--at", "30s", "--out", "lifted.loredit", "--force", cwd=work)
    run(HERE / "lor_helper.py", "validate", "lifted.loredit", cwd=work)
    return f"{len(card['props'])} xLights props studied, a move lifted"


def bundle(work):
    import shutil as sh
    import zipfile
    b = work / "bundle"
    sh.rmtree(b, ignore_errors=True)
    run(HERE / "lor_bundle.py", "start", "bundle", "--job", "fix-notes", "--seq", "show.loredit", "--song", "song.wav",
        "--show", "Test", cwd=work)
    out = run(HERE / "lor_bundle.py", "open", "bundle", cwd=work)
    if "lor_bundle.py pack" not in out:
        raise RuntimeError("open didn't say how to hand back")
    run(HERE / "lor_bundle.py", "step", "bundle", "--done", "read", "--set", "tempo=120", cwd=work)
    (b / "out").mkdir()
    sh.copyfile(work / "show.loredit", b / "out" / "Test v2.loredit")
    run(HERE / "lor_bundle.py", "pack", "bundle", cwd=work)
    names = zipfile.ZipFile(work / "Test v2 - for the app.zip").namelist()
    if "show/Test v2.loredit" not in names or "show/show.json" not in names:
        raise RuntimeError(f"reply zip holds {names}")
    return f"reply zip: {', '.join(names)}"


def jobs_check():
    sys.path.insert(0, str(HERE))
    import build_app
    probs = build_app.jobs_problems()
    if probs:
        raise RuntimeError("; ".join(probs))
    import json
    return f"{len(json.loads(build_app.JOBS.read_text())['jobs'])} jobs"


def main():
    print(f"Python {sys.version.split()[0]} at {PY}")
    for mod in ("lxml", "PIL", "numpy"):
        step(f"import {mod}", lambda m=mod: getattr(importlib.import_module(m), "__version__", "ok"))
    step("ffmpeg on PATH (mp3 songs)", lambda: shutil.which("ffmpeg") or (_ for _ in ()).throw(RuntimeError("not found: use WAV songs or install ffmpeg")), required=False)
    step("playwright (viewer snapshots)", lambda: importlib.import_module("playwright") and "ok", required=False)

    work = Path(tempfile.mkdtemp(prefix="lor_selftest_"))
    import numpy as np
    import wave

    def make_song():
        sr, bpm, dur = 22050, 120, 20.0
        t = np.arange(int(sr * dur)) / sr
        y = np.zeros_like(t)
        for k in range(int(dur * bpm / 60)):
            i = int((0.25 + k * 60 / bpm) * sr)
            n = min(len(y) - i, int(0.15 * sr))
            if n <= 0:
                break
            tt = np.arange(n) / sr
            amp = (0.9 if k % 4 == 0 else 0.5) * (1.6 if t[i] > 10 else 0.6)
            y[i:i + n] += amp * np.sin(2 * np.pi * (60 + 80 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
        y = y / np.abs(y).max() * 0.8
        with wave.open(str(work / "song.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((y * 32767).astype(np.int16).tobytes())
        return "20 s click track"

    step("make test song", make_song)
    step("make test layout", lambda: run(HERE / "make_test_fixture.py", "layout_source.loredit", cwd=work))
    step("lor_new from-preview", lambda: run(HERE / "lor_new.py", "from-preview", "layout_source.loredit",
                                             "--audio", "song.wav", "--out", "base.loredit", "--force", cwd=work))
    step("lor_audio analyze + grids", lambda: run(HERE / "lor_audio.py", "analyze", "song.wav", "--out", "song.analysis.json",
                                                  "--write-grids", "base.loredit", cwd=work))
    step("lor_plan draft", lambda: run(HERE / "lor_plan.py", "draft", "base.loredit", "--analysis", "song.analysis.json",
                                       "--out", "plan.json", cwd=work))
    step("lor_plan compile", lambda: run(HERE / "lor_plan.py", "compile", "plan.json", "--base", "base.loredit",
                                         "--out", "show.loredit", "--force", cwd=work))
    step("lor_helper validate", lambda: run(HERE / "lor_helper.py", "validate", "show.loredit", cwd=work))
    step("lor_show build (HTML viewer)", lambda: run(HERE / "lor_show.py", "build", "show.loredit", "--audio", "song.wav",
                                                    "--out", "show.html", cwd=work))
    step("lor_show storyboard (no browser)", lambda: run(HERE / "lor_show.py", "storyboard", "show.loredit",
                                                         "--out", "storyboard.png", cwd=work))
    step("lor_pixelart scene (timed to the beats)", lambda: run(HERE / "lor_pixelart.py", "render", "bell", "--start", "2",
                                                               "--end", "6", "--analysis", "song.analysis.json",
                                                               "--out", "bell.gif", cwd=work))
    step("lor_pixelart Santa scene (recovered pack)", lambda: run(HERE / "lor_pixelart.py", "render", "piano",
                                                                "--start", "2", "--end", "6", "--analysis",
                                                                "song.analysis.json", "--hits", "3,4.5",
                                                                "--out", "piano.gif", cwd=work))
    step("lor_motifs motif (recoloured, timed)", lambda: run(HERE / "lor_motifs.py", "render", "ornament,star",
                                                            "--cycle", "bar", "--motion", "swing", "--exit", "burst",
                                                            "--colors", "ice blue,white", "--overlay", "sparkle,meter",
                                                            "--start", "2", "--end", "6", "--analysis",
                                                            "song.analysis.json", "--out", "motif.gif", cwd=work))
    step("lor_plan variety check", lambda: run(HERE / "lor_plan.py", "variety", "plan.json", cwd=work))
    step("lor_lipsync singing face (lyrics -> 4 mouths)", lambda: lipsync(work))
    step("house profile (layout -> what it has)", lambda: house(work))
    step("shows to go by (xLights + S6 study, map, lift)", lambda: goby(work))
    step("bundle round trip (open, step, pack)", lambda: bundle(work))
    step("jobs.json: guides and app messages", lambda: jobs_check())
    step("standalone app up to date", lambda: run(HERE / "build_app.py", "--check", cwd=work))
    if any(r[0].startswith("playwright") and r[1] == "PASS" for r in results):
        step("app reads shows like lor_show", lambda: run(HERE / "check_app_reader.py", "show.loredit", cwd=work), required=False)
        step("layout editor writes S6-style layouts", lambda: run(HERE / "check_layout_editor.py", cwd=work), required=False)
        step("lor_show snapshots", lambda: run(HERE / "lor_show.py", "snapshots", "show.html", "--times", "5,15",
                                               "--out", "frames", cwd=work), required=False)

    print()
    for name, status, note in results:
        print(f"  {status:<20} {name:<34} {note}")
    failed = [r for r in results if r[1] == "FAIL"]
    print(f"\n{'ALL REQUIRED STEPS PASSED' if not failed else f'{len(failed)} REQUIRED STEP(S) FAILED'}  (work folder: {work})")
    if failed:
        print("Fix: pip install lxml pillow numpy   (then run this again; add --verbose for details)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
