#!/usr/bin/env python3
"""lor_bundle.py: the zip the Papa Russ app sends with each job, and the zip you send back.

    python lor_bundle.py open  "Show v4 - for ChatGPT.zip" [--to DIR]   # unpack it, say what the job is
    python lor_bundle.py start DIR --job fix-notes --show "Song" --seq "Song v1.loredit" [--layout X.lorprev]
                               [--song song.mp3] [--photo house.jpg] [--plan plan.json] [--notes notes.json]
                                                                      # no zip came (an old message, loose files)
    python lor_bundle.py step  DIR --done tempo [--note "112 BPM, 6 sections, OK'd"] [--set tempo=112]
    python lor_bundle.py pack  DIR [--out "Show v5 - for the app.zip"]   # zip what's in DIR/out/ for the app

What comes in (paths inside the zip):

    job.json            the job (an id from jobs.json), the show, versions (from, to), the answers the user gave
                        in the app, the file to name the new version, and the name of the zip to send back
    house/house.json    the house profile (lor_layout.py profile), what the user likes, and the file names below
    house/layout.lorprev, house/house.jpg
    show/show.json      the bookmark: steps done, decisions made, what's next. Any chat can pick up from it
    show/<show>.loredit, show/song.mp3, show/plan.json, show/notes.json
    go-by/go-by.json    shows to go by, for this show only: [{n, kind: show|file|video|link, name, file|folder|url, notes}]
    go-by/...           their files, or a stills/ folder (stills.json + jpgs) for a video

What goes back: put the new files in DIR/out/ (the .loredit named as job.json says, its preview .html, plan.json,
notes-reply.json if the job has notes), record the steps with `step`, then `pack`. The app opens the zip it gets.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
STORED = {".mp3", ".m4a", ".ogg", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".zip", ".xsqz", ".mp4", ".mov"}
MAX_IN = 2 * 1024 ** 3


def jobs() -> dict:
    data = json.loads((ROOT / "jobs.json").read_text(encoding="utf-8"))
    return {j["id"]: j for j in data["jobs"]}


def now() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()


def read_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{p} isn't valid JSON: {exc}")


def write_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def safe_extract(zpath: Path, to: Path) -> list[str]:
    """Unzip without letting any entry escape the folder (no absolute paths, no ..)."""
    out, total = [], 0
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            parts = PurePosixPath(name).parts
            if name.startswith("/") or ".." in parts or (parts and ":" in parts[0]):
                raise SystemExit(f"{zpath.name}: unsafe path inside the zip ({info.filename}); not opening it")
            total += info.file_size
            if total > MAX_IN:
                raise SystemExit(f"{zpath.name} unpacks to over 2 GB; not opening it")
            dest = to.joinpath(*parts)
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)
            out.append(name)
    return out


def bundle_root(d: Path) -> Path:
    """The folder holding job.json: the folder itself, or the one folder a zip tool made inside it."""
    if (d / "job.json").exists():
        return d
    subs = [p for p in d.iterdir() if p.is_dir()]
    if len(subs) == 1 and (subs[0] / "job.json").exists():
        return subs[0]
    raise SystemExit(f"{d}: no job.json here; is this a bundle from the Papa Russ app?")


def mmss(s) -> str:
    try:
        s = float(s)
    except (TypeError, ValueError):
        return str(s)
    return f"{int(s // 60)}:{s % 60:05.2f}"


# --------------------------------------------------------------------------- open
def describe(d: Path) -> int:
    job = read_json(d / "job.json", {})
    house = read_json(d / "house" / "house.json", {}) or {}
    show = read_json(d / "show" / "show.json", {}) or {}
    gb = read_json(d / "go-by" / "go-by.json", []) or []
    J = jobs()
    jid = job.get("job", "")
    spec = J.get(jid)
    print(f"Bundle: {d}")
    if not spec:
        print(f"  job: {jid!r} is not in jobs.json. Known jobs: {', '.join(J)}. Ask the user what they want, then use the closest job.")
    else:
        print(f"  job: {spec['title']} ({jid}). Read {spec['doc']} and follow it.")
        stops = [s["label"] for s in spec["steps"] if s.get("stop") and (not s.get("when") or (s["when"] == "go-by" and gb))]
        if stops:
            print(f"  stop and ask the user at: {'; '.join(stops)}")
    if job.get("show"):
        v = f" {job['from']} -> {job.get('to')}" if job.get("from") else f" (new, {job['to']})" if job.get("to") else ""
        print(f"  show: {job['show']}{v}; name the new sequence {job.get('out') or '(see the job doc)'}")
    for k, v in (job.get("asks") or {}).items():
        if k != "show" and v not in ("", None, [], {}):
            print(f"  {k}: {v if not isinstance(v, (list, dict)) else json.dumps(v, ensure_ascii=False)}")
    # the house
    prof = house.get("profile") or {}
    if house:
        lay = house.get("layout")
        print(f"  house: {house.get('name') or prof.get('layout') or 'the layout'}"
              + (f", layout {d / 'house' / lay}" if lay else ", no layout file (the sequence's own copy is used)")
              + (f", photo {d / 'house' / house['photo']}" if house.get("photo") else ""))
        if prof:
            bits = [f"{prof.get('props', 0)} props"]
            bits += [f"tree {t['name']} {t['w']}x{t['h']}" for t in prof.get("trees", [])]
            bits += [f"matrix {m['name']} {m['w']}x{m['h']}" for m in prof.get("matrices", [])]
            bits += [f"face {f['name']} ({f['mouths']} mouths)" for f in prof.get("faces", [])]
            print("  it has: " + ", ".join(bits))
        likes = {k: v for k, v in (house.get("likes") or {}).items() if v}
        if likes:
            print("  what they like (wins over any example, and over references/creative_direction.md):")
            for k, v in likes.items():
                print(f"    {k}: {', '.join(v) if isinstance(v, list) else v}")
        else:
            print("  what they like: not filled in. Go by references/creative_direction.md.")
    # the show bookmark
    if show:
        done = show.get("steps") or []
        if done:
            print("  done before (show/show.json):")
            for s in done[-8:]:
                print(f"    {s.get('job', '')}/{s.get('step', '')} {s.get('when', '')[:10]}" + (f": {s['note']}" if s.get("note") else ""))
        dec = show.get("decisions") or {}
        if dec:
            print("  decisions: " + "; ".join(f"{k} = {v}" for k, v in dec.items()))
    notes = read_json(d / "show" / "notes.json", None)
    if isinstance(notes, dict):
        notes = notes.get("notes", [])
    if notes:
        print(f"  notes to fix: {len(notes)} (show/notes.json)")
        for n in notes[:40]:
            props = f" {{{', '.join(n.get('props') or [])}}}" if n.get("props") else ""
            req = f"({n['job']} request, see jobs/{n['job']}.md) " if n.get("job") else ""
            text = str(n.get("text", "")).replace("\n", "; ")
            print(f"    [{mmss(n.get('t', 0))}]{(' ' + n['scene']) if n.get('scene') else ''}{props}: {req}{text}")
    if gb:
        print("  shows to go by (for this show only; read jobs/go-by.md):")
        for g in gb:
            where = g.get("file") or g.get("folder") or ""
            name = g.get("name") or g.get("url") or ""
            bits = [f"{d / 'go-by' / where}"] if where else []
            if g.get("layout"):
                bits.append(f"its xLights layout {d / 'go-by' / g['layout']}")
            if g.get("kind") == "link" and g.get("url") and g.get("url") != name:
                bits.append(g["url"])
            print(f"    {g.get('n', '')}. {g.get('kind')}: {name}" + (f" ({'; '.join(bits)})" if bits else "")
                  + (f": \"{g['notes']}\"" if g.get("notes") else ""))
    # what's there, and what's missing
    files = sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file() and "out" not in p.relative_to(d).parts[:1])
    print("  files: " + ", ".join(files))
    if spec:
        missing = []
        for need in spec.get("needs", []):
            opt = need.endswith("?")
            n = need.rstrip("?")
            ok = {"house": (d / "house").exists() or bool(list((d / "show").glob("*.loredit"))),
                  "show": bool(list((d / "show").glob("*.loredit"))),
                  "song": any(p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg") for p in (d / "show").glob("*")),
                  "notes": bool(notes) or bool((job.get("asks") or {}).get("wish")) or bool((job.get("asks") or {}).get("ideas")),
                  "go-by": bool(gb), "others": bool(list((d / "others").glob("*"))) if (d / "others").exists() else False}.get(n, True)
            if not ok and not opt:
                missing.append(n)
        if missing:
            print(f"  MISSING: {', '.join(missing)}. Ask the user for {'it' if len(missing) == 1 else 'them'} before starting.")
    print(f"  hand back: put the new files in {d / 'out'}, record steps with `lor_bundle.py step`, then "
          f"`lor_bundle.py pack \"{d}\"` makes \"{reply_name(job)}\" for the user to download.")
    return 0


def reply_name(job: dict) -> str:
    if job.get("reply"):
        return job["reply"]
    base = job.get("show") or "Show"
    return f"{base}{' ' + job['to'] if job.get('to') else ''} - for the app.zip"


def cmd_open(a) -> int:
    src = Path(a.bundle)
    if src.is_dir():
        return describe(bundle_root(src))
    if not zipfile.is_zipfile(src):
        raise SystemExit(f"{src} isn't a zip")
    to = Path(a.to) if a.to else src.with_suffix("")
    if to.exists() and any(to.iterdir()) and not a.force:
        print(f"{to} already exists: using it as it is (pass --force to unpack again)")
    else:
        if to.exists():
            shutil.rmtree(to)
        to.mkdir(parents=True)
        safe_extract(src, to)
    return describe(bundle_root(to))


# --------------------------------------------------------------------------- start (no zip)
def cmd_start(a) -> int:
    d = Path(a.dir)
    if (d / "job.json").exists() and not a.force:
        raise SystemExit(f"{d} already has a job.json (pass --force to start over)")
    J = jobs()
    if a.job not in J:
        raise SystemExit(f"unknown job {a.job!r}; one of: {', '.join(J)}")
    (d / "house").mkdir(parents=True, exist_ok=True)
    (d / "show").mkdir(parents=True, exist_ok=True)
    house = {"name": "", "likes": {}}
    if a.layout:
        shutil.copyfile(a.layout, d / "house" / "layout.lorprev")
        house["layout"] = "layout.lorprev"
    src_layout = a.layout or a.seq
    if src_layout:
        import lor_layout as L
        try:
            house["profile"] = L.house_profile(L.load_preview(Path(src_layout)))
            house["name"] = house["profile"].get("layout", "")
        except SystemExit:
            pass
    if a.photo:
        ext = Path(a.photo).suffix.lower() or ".jpg"
        shutil.copyfile(a.photo, d / "house" / f"house{ext}")
        house["photo"] = f"house{ext}"
    write_json(d / "house" / "house.json", house)
    show_name = a.show or (Path(a.seq).stem if a.seq else Path(a.song).stem if a.song else "Show")
    import re
    m = re.match(r"^(.*?)[\s_-]*v(\d+)$", show_name)
    base, ver = (m.group(1), int(m.group(2))) if m else (show_name, 1 if a.seq else 0)
    files = {}
    for k, f in (("seq", a.seq), ("song", a.song), ("plan", a.plan)):
        if f:
            shutil.copyfile(f, d / "show" / Path(f).name)
            files[k] = Path(f).name
    if a.notes:
        shutil.copyfile(a.notes, d / "show" / "notes.json")
    to = f"v{ver + 1}" if a.seq else "v1"
    out = f"{base} {to}.loredit" if a.seq else f"{base}.loredit"
    write_json(d / "show" / "show.json", {"show": base, "version": f"v{ver}" if a.seq else "", "files": files,
                                          "steps": [], "decisions": {}, "next": a.job})
    write_json(d / "job.json", {"bundle": 1, "job": a.job, "show": base, "from": f"v{ver}" if a.seq else "", "to": to,
                                "out": out, "asks": {}, "made": now(), "by": "lor_bundle.py start"})
    print(f"started a {a.job} bundle in {d}")
    return describe(d)


# --------------------------------------------------------------------------- step: the bookmark
def cmd_step(a) -> int:
    d = bundle_root(Path(a.dir))
    job = read_json(d / "job.json", {})
    sj = read_json(d / "show" / "show.json", {}) or {}
    spec = jobs().get(job.get("job"), {})
    ids = {s["id"] for s in spec.get("steps", [])}
    if a.done and ids and a.done not in ids:
        raise SystemExit(f"{a.done!r} isn't a step of {job.get('job')}: {', '.join(sorted(ids))}")
    if a.done:
        sj.setdefault("steps", []).append({"job": job.get("job"), "step": a.done, "when": now(), **({"note": a.note} if a.note else {})})
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        try:
            v = json.loads(v)
        except json.JSONDecodeError:
            pass
        sj.setdefault("decisions", {})[k.strip()] = v
    if a.next:
        sj["next"] = a.next
    write_json(d / "show" / "show.json", sj)
    print(f"show.json: {len(sj.get('steps', []))} steps done" + (f", next {sj.get('next')}" if sj.get("next") else ""))
    return 0


# --------------------------------------------------------------------------- pack: back to the app
def cmd_pack(a) -> int:
    d = bundle_root(Path(a.dir))
    job = read_json(d / "job.json", {})
    out_dir = d / "out"
    made = sorted(p for p in out_dir.rglob("*") if p.is_file()) if out_dir.exists() else []
    if not made:
        raise SystemExit(f"nothing in {out_dir}: put the new .loredit, its preview, plan.json (and notes-reply.json) there first")
    seqs = [p for p in made if p.suffix.lower() == ".loredit"]
    problems = []
    if job.get("out") and seqs and not any(p.name == job["out"] for p in seqs):
        problems.append(f"the app expects the new sequence to be named \"{job['out']}\" (found {', '.join(p.name for p in seqs)})")
    for p in seqs:
        import lor_helper as H
        try:
            H.LorDoc(p)
        except H.LorError as exc:
            problems.append(f"{p.name}: {exc}")
    if problems and not a.force:
        raise SystemExit("not packed: " + "; ".join(problems) + " (fix it, or --force)")
    sj = read_json(d / "show" / "show.json", {}) or {}
    spec = jobs().get(job.get("job"), {})
    if seqs:
        main = next((p for p in seqs if p.name == job.get("out")), seqs[0])
        sj["version"] = job.get("to") or sj.get("version", "")
        sj.setdefault("files", {})["seq"] = main.name
    if any(p.name == "plan.json" for p in made):
        sj.setdefault("files", {})["plan"] = "plan.json"
    sj.setdefault("steps", []).append({"job": job.get("job"), "step": "handed back", "when": now()})
    if "next" not in sj or sj.get("next") == job.get("job"):
        sj["next"] = (spec.get("next") or [""])[0]
    sj["show"] = sj.get("show") or job.get("show", "")
    write_json(out_dir.parent / "show" / "show.json", sj)
    name = a.out or str(d.parent / reply_name(job))
    tmp = Path(name + ".tmp")
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr("reply.json", json.dumps({"bundle": 1, "job": job.get("job"), "show": job.get("show"), "from": job.get("from"),
                                             "to": job.get("to"), "made": now()}, indent=1))
        z.write(d / "show" / "show.json", "show/show.json", compress_type=zipfile.ZIP_DEFLATED)
        for p in made:
            rel = p.relative_to(out_dir).as_posix()
            z.write(p, "show/" + rel, compress_type=zipfile.ZIP_STORED if p.suffix.lower() in STORED else zipfile.ZIP_DEFLATED)
        ideas = d / "house" / "ideas.json"
        if ideas.exists():
            z.write(ideas, "house/ideas.json", compress_type=zipfile.ZIP_DEFLATED)
    tmp.replace(name)
    size = Path(name).stat().st_size
    print(f"wrote {name} ({size / 1e6:.1f} MB): " + ", ".join(p.name for p in made)
          + ". Give it to the user as a download; they drop it on the Papa Russ app.")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open", help="unpack a bundle and say what the job is")
    o.add_argument("bundle")
    o.add_argument("--to")
    o.add_argument("--force", action="store_true")
    s = sub.add_parser("start", help="make a bundle folder from loose files")
    s.add_argument("dir")
    s.add_argument("--job", required=True)
    s.add_argument("--show")
    for k in ("seq", "layout", "song", "photo", "plan", "notes"):
        s.add_argument("--" + k)
    s.add_argument("--force", action="store_true")
    st = sub.add_parser("step", help="record a step or decision in show/show.json")
    st.add_argument("dir")
    st.add_argument("--done")
    st.add_argument("--note")
    st.add_argument("--set", action="append", help="key=value (JSON values allowed), e.g. tempo=112")
    st.add_argument("--next")
    k = sub.add_parser("pack", help="zip DIR/out/ for the app")
    k.add_argument("dir")
    k.add_argument("--out")
    k.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    return {"open": cmd_open, "start": cmd_start, "step": cmd_step, "pack": cmd_pack}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
