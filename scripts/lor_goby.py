#!/usr/bin/env python3
"""lor_goby.py: study a show to go by, map its props onto your house, and lift a move from it.

"Shows to go by" are examples the director picks for one show: one of their own shows, a show
file someone shared or sold (S6 .loredit or xLights .xsq), stills from a video, or only their
words about a link. This reads them so the new show can borrow their look and moves, built fresh
for the new song and this house. It never changes the example.

    python lor_goby.py study  REF [--layout xlights_rgbeffects.xml] [--out style.json] [--sheet look.png]
    python lor_goby.py map    REF --to base.loredit [--layout xlights_rgbeffects.xml]
    python lor_goby.py lift   REF.loredit --from 1:02 --to 1:10 --into show.loredit --at 0:45 --out new.loredit
                              [--props "Arch*"] [--stretch 1.0 | --length 8s] [--snap Beats] [--on-overlap skip|replace]

REF is one of:
  .loredit        an S6 sequence (its layout is inside it)
  .xsq            an xLights sequence; add --layout xlights_rgbeffects.xml from their show folder
                  if you have it (prop kinds and sizes come from it; without it, from the names)
  .zip / .xsqz    an xLights "Package Sequence" zip (the .xsq and xlights_rgbeffects.xml inside)
  a folder        video stills from the Papa Russ app: stills.json [{"file", "t"}] plus the jpgs

`study` prints a short style card (colors, effects, how busy, big moments, flashes) and writes
the details as JSON. `map` pairs their props with yours by kind. `lift` copies the effects in a
time span from your own show (same layout) into a new file, moved to a new time. Lifting from
another house's file isn't possible: plan the move with `map`'s pairs instead.
"""
from __future__ import annotations

import argparse
import fnmatch
import io
import json
import math
import re
import shutil
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lor_helper as H  # noqa: E402
import lor_layout as L  # noqa: E402

STEP = 0.1  # seconds, for "how much is lit" curves
NAMED = {   # for naming colors in the style card
    "red": (255, 0, 0), "green": (0, 200, 0), "blue": (0, 60, 255), "white": (255, 255, 255),
    "warm white": (255, 200, 130), "gold": (255, 180, 0), "yellow": (255, 240, 0), "orange": (255, 110, 0),
    "purple": (150, 0, 255), "pink": (255, 90, 170), "ice blue": (140, 210, 255), "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
}
# xLights DisplayAs -> the families lor_layout uses for prop kinds
XL_FAMILY = [("tree", "mega_trees"), ("matrix", "matrix"), ("arch", "arches"), ("cane", "canes"),
             ("star", "stars"), ("spinner", "snowflakes"), ("wreath", "snowflakes"), ("window", "windows"),
             ("icicle", "curtains"), ("sphere", "other"), ("circle", "other")]
# when you don't have their kind of prop, the closest thing you might have
CLOSEST = {"matrix": ["mega_trees"], "mega_trees": ["matrix"], "canes": ["arches", "stakes"], "arches": ["canes", "rooflines"],
           "stakes": ["mini_trees", "canes"], "mini_trees": ["stakes", "bushes"], "bushes": ["mini_trees"],
           "snowflakes": ["stars"], "stars": ["snowflakes"], "windows": ["rooflines"], "curtains": ["rooflines"],
           "columns": ["rooflines", "stakes"], "faces": [], "floods": [], "rooflines": ["curtains", "windows"]}
FLASHY = {"strobe", "shimmer", "lightning"}


def color_name(rgb) -> str:
    r, g, b = rgb
    if max(rgb) < 30:
        return "black"
    return min(NAMED, key=lambda n: sum((a - c) ** 2 for a, c in zip(rgb, NAMED[n])))


def hex_rgb(h: str):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# --------------------------------------------------------------------------- readers
# Every reader returns the same "show": name, source, duration (s), props {name: {family, pixel, size, members}},
# effects [{prop, start, end, type, colors [rgb]}], timing {track name: [seconds]}, notes [].

def read_loredit(path: Path) -> dict:
    doc = H.LorDoc(path)
    preview = doc.root.find("PreviewClass")
    lay = L.build_layout(preview) if preview is not None else {"props": {}, "groups": {}}
    pcs = doc.preview_props()
    props, by_id = {}, {}
    for sp in doc.seq_props():
        sid, name = sp.get("id"), sp.get("name") or ""
        pc = pcs.get(sid)
        members = [lay["props"][m].name for m in L.flatten_group(lay, sid)] if sid in lay.get("groups", {}) else []
        size = L.grid_size(pc) if pc is not None and H.prop_kind(pc) == "pixel" else None
        props[name] = {"family": L.family_of(name), "pixel": pc is not None and H.prop_kind(pc) == "pixel",
                       "size": list(size) if size else None, "members": members}
        by_id[sid] = name
    effects = []
    for sp in doc.seq_props():
        name = sp.get("name") or ""
        lp = lay["props"].get(sp.get("id"))
        for t in sp.findall("track"):
            for e in t:
                if e.tag != "effect":
                    continue
                parts = (e.get("settings") or "").split("|")
                sides = [x for x in (_lor_side(p) for p in parts[5:7]) if x] if len(parts) >= 7 else []
                for kind, pal in sides or [("motion", [])]:
                    effects.append({"prop": name, "start": int(e.get("startCentisecond", 0)) / 100,
                                    "end": int(e.get("endCentisecond", 0)) / 100, "type": kind, "colors": pal,
                                    "row": t.get("name") or ""})
        for i, ch in enumerate(sp.findall("channel")):
            col = None
            if lp is not None and lp.channels:
                c = lp.channels[min(i, len(lp.channels) - 1)].get("color")
                col = tuple(c) if c else None
            for e in ch:
                if e.tag != "effect":
                    continue
                kind = (e.get("settings") or "on").split("|")[0].lower()
                kind = {"intensity": "on", "dmx_intensity": "on"}.get(kind, kind)
                if (e.get("startIntensity") or e.get("endIntensity")) and kind == "on":
                    kind = "fade"
                effects.append({"prop": name, "start": int(e.get("startCentisecond", 0)) / 100,
                                "end": int(e.get("endCentisecond", 0)) / 100, "type": kind,
                                "colors": [col] if col else []})
    timing = {}
    for g in doc.root.iterfind("TimingGrids/TimingGridFree"):
        marks = sorted(int(x.get("centisecond")) / 100 for x in g.iter("timing"))
        if marks:
            timing[g.get("name") or "grid"] = marks
    return {"name": path.stem, "source": "S6 sequence", "duration": doc.total / 100, "props": props,
            "effects": effects, "timing": timing, "notes": [], "layout": preview.get("Name") if preview is not None else ""}


def _lor_side(side: str):
    if not side.startswith("lightorama_") or side.startswith("lightorama_none"):
        return None
    bits = side.split(":", 2)
    pal = []
    if len(bits) > 1:
        for slot in bits[1].split(";"):
            c = slot.split(",")
            if len(c) == 2 and c[1] == "1" and len(c[0]) == 8:
                pal.append((int(c[0][2:4], 16), int(c[0][4:6], 16), int(c[0][6:8], 16)))
    return bits[0][len("lightorama_"):], pal


def _xl_palettes(root) -> list[list]:
    out = []
    for p in root.iterfind("ColorPalettes/ColorPalette"):
        text = p.text or ""
        slots, on = {}, set()
        for m in re.finditer(r"C_BUTTON_Palette(\d+)=(.*?)(?=,C_[A-Z]+_|$)", text):
            slots[int(m.group(1))] = [hex_rgb(h) for h in re.findall(r"#([0-9A-Fa-f]{6})", m.group(2))]
        for m in re.finditer(r"C_CHECKBOX_Palette(\d+)=1", text):
            on.add(int(m.group(1)))
        out.append([c for k in sorted(on) for c in slots.get(k, [])])
    return out


def _xl_layout(rgb_xml: bytes | None) -> tuple[dict, dict, list]:
    """xlights_rgbeffects.xml -> models {name: info}, groups {name: [members]}, notes."""
    if not rgb_xml:
        return {}, {}, ["No xLights layout (xlights_rgbeffects.xml): prop kinds are guessed from their names."]
    root = etree.fromstring(rgb_xml, etree.XMLParser(huge_tree=True, resolve_entities=False))
    models, groups = {}, {}
    for m in root.iterfind("models/model"):
        name, disp = m.get("name") or "", (m.get("DisplayAs") or "")
        d = disp.lower()
        fam = next((f for w, f in XL_FAMILY if w in d), None) or L.family_of(name)
        if m.find("faceInfo") is not None:
            fam = "faces"
        p1, p2, p3 = (int(float(m.get(k) or 0)) for k in ("parm1", "parm2", "parm3"))
        size = None
        per = max(p3, 1)
        if "tree" in d and p1 and p2:
            size = [p1 * per, max(p2 // per, 1)]
        elif "matrix" in d and p1 and p2:
            size = [max(p2 // per, 1), p1 * per] if "horiz" in d else [p1 * per, max(p2 // per, 1)]
        pixel = "rgb" in (m.get("StringType") or "").lower() or "nodes" in (m.get("StringType") or "").lower()
        models[name] = {"family": fam, "pixel": pixel, "size": size, "members": [], "shape": disp}
    for g in root.iterfind("modelGroups/modelGroup"):
        groups[g.get("name") or ""] = [x for x in (g.get("models") or "").split(",") if x]
    return models, groups, []


def read_xsq(xsq: bytes, name: str, rgb_xml: bytes | None = None) -> dict:
    root = etree.fromstring(xsq, etree.XMLParser(huge_tree=True, resolve_entities=False))
    if root.tag != "xsequence":
        raise SystemExit(f"{name}: not an xLights sequence (root <{root.tag}>)")
    models, groups, notes = _xl_layout(rgb_xml)
    pals = _xl_palettes(root)
    head = root.find("head")
    dur = float((head.findtext("sequenceDuration") if head is not None else "") or 0)
    title = (head.findtext("song") if head is not None else "") or name
    props, effects, timing = {}, [], {}
    for el in root.iterfind("ElementEffects/Element"):
        ename, etype = el.get("name") or "", el.get("type") or ""
        if etype == "timing":
            marks = sorted(int(e.get("startTime", 0)) / 1000 for e in el.iter("Effect"))
            if marks:
                timing[ename] = marks
            continue
        if ename in groups:
            members = groups[ename]
            fams = Counter(models.get(m, {}).get("family") or L.family_of(m) for m in members)
            fam = fams.most_common(1)[0][0] if fams else L.family_of(ename)
            props[ename] = {"family": fam, "pixel": any(models.get(m, {}).get("pixel") for m in members),
                            "size": None, "members": members}
        else:
            info = models.get(ename) or {"family": L.family_of(ename), "pixel": None, "size": None, "members": []}
            props[ename] = {k: info[k] for k in ("family", "pixel", "size", "members")}
        for e in el.iter("Effect"):
            kind = (e.get("name") or "effect").strip().lower()
            if kind == "on":
                ref = e.get("ref")
                db = root.find("EffectDB")
                if ref is not None and db is not None:
                    entries = db.findall("Effect")
                    i = int(ref)
                    if 0 <= i < len(entries) and "E_CHECKBOX_On_Shimmer=1" in (entries[i].text or ""):
                        kind = "shimmer"
            pi = e.get("palette")
            cols = pals[int(pi)] if pi is not None and pi.isdigit() and int(pi) < len(pals) else []
            cols = [c for c in cols if max(c) >= 30]
            if kind in ("on", "shimmer", "strobe") and cols:
                cols = cols[:1]          # these draw with the first palette color only
            effects.append({"prop": ename, "start": int(e.get("startTime", 0)) / 1000, "end": int(e.get("endTime", 0)) / 1000,
                            "type": kind, "colors": cols})
    if not dur and effects:
        dur = max(e["end"] for e in effects)
    return {"name": title, "source": "xLights sequence", "duration": dur, "props": props, "effects": effects,
            "timing": timing, "notes": notes, "layout": "xLights show folder" if rgb_xml else ""}


def read_package(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        xsqs = sorted((n for n in names if n.lower().endswith(".xsq")), key=lambda n: -z.getinfo(n).file_size)
        if not xsqs:
            lored = [n for n in names if n.lower().endswith(".loredit")]
            if lored:
                raise SystemExit(f"{path.name} holds S6 sequences ({', '.join(lored[:3])}): unzip it and study the .loredit")
            raise SystemExit(f"{path.name}: no .xsq inside")
        rgb = next((n for n in names if n.lower().endswith("xlights_rgbeffects.xml")), None)
        show = read_xsq(z.read(xsqs[0]), Path(xsqs[0]).stem, z.read(rgb) if rgb else None)
        if len(xsqs) > 1:
            show["notes"].append(f"{len(xsqs)} sequences in the zip; studied the biggest, {Path(xsqs[0]).name}.")
        return show


def load(ref: Path, layout: Path | None = None) -> dict:
    s = ref.suffix.lower()
    if ref.is_dir():
        raise SystemExit("a folder is a set of video stills: use `study` on it")
    if s == ".loredit":
        return read_loredit(ref)
    if s == ".xsq":
        rgb = layout.read_bytes() if layout else None
        if rgb is None:   # their show folder's layout next to it (a Papa Russ bundle numbers it: "2 xlights_rgbeffects.xml")
            pre = ref.name.split(" ", 1)[0] if ref.name.split(" ", 1)[0].isdigit() else None
            for cand in [ref.parent / "xlights_rgbeffects.xml"] + ([ref.parent / f"{pre} xlights_rgbeffects.xml"] if pre else []):
                if cand.exists():
                    rgb = cand.read_bytes()
                    break
        return read_xsq(ref.read_bytes(), ref.stem, rgb)
    if s in (".zip", ".xsqz"):
        return read_package(ref)
    raise SystemExit(f"{ref.name}: use a .loredit, an .xsq, an xLights package zip, or a folder of video stills")


# --------------------------------------------------------------------------- study: a show file
def _expand(show, name):
    p = show["props"].get(name, {})
    return p.get("members") or [name]


def style_card(show: dict, analysis: dict | None = None) -> dict:
    dur = show["duration"] or max((e["end"] for e in show["effects"]), default=0)
    effs = [e for e in show["effects"] if e["end"] > e["start"]]
    leaves = sorted({m for e in effs for m in _expand(show, e["prop"])} | {n for n, p in show["props"].items() if not p.get("members")})
    n_steps = max(int(math.ceil(dur / STEP)), 1)
    lit = defaultdict(lambda: [0] * n_steps)
    for e in effs:
        a, b = int(e["start"] / STEP), min(int(math.ceil(e["end"] / STEP)), n_steps)
        for m in _expand(show, e["prop"]):
            row = lit[m]
            for i in range(a, b):
                row[i] = 1
    total = max(len(leaves), 1)
    curve = [sum(lit[m][i] for m in lit) / total for i in range(n_steps)]

    # colors and effect types, weighted by how long they are on screen
    ccount, tcount, tlen = Counter(), Counter(), Counter()
    fam = defaultdict(lambda: {"time": 0.0, "types": Counter(), "colors": Counter()})
    for e in effs:
        d = e["end"] - e["start"]
        tcount[e["type"]] += 1
        tlen[e["type"]] += d
        f = show["props"].get(e["prop"], {}).get("family", "other")
        fam[f]["time"] += d
        fam[f]["types"][e["type"]] += d
        for c in e["colors"] or []:
            nm = color_name(c)
            if nm != "black":
                ccount[nm] += d / max(len(e["colors"]), 1)
                fam[f]["colors"][nm] += d
    allc = sum(ccount.values()) or 1
    allt = sum(tlen.values()) or 1

    # big moments: everything on, dark drops before a peak, how short and flashy it gets
    moments = []
    i = 0
    while i < n_steps:
        if curve[i] >= 0.85:
            j = i
            while j < n_steps and curve[j] >= 0.85:
                j += 1
            if (j - i) * STEP >= 0.3:
                moments.append({"t": round(i * STEP, 1), "what": f"nearly everything on at once ({curve[i]:.0%} of props), {(j - i) * STEP:.1f}s"})
            i = j
            continue
        i += 1
    peak = max(curve) if curve else 0
    i = 0
    while i < n_steps:
        if curve[i] <= 0.15 and i * STEP > 1:
            j = i
            while j < n_steps and curve[j] <= 0.15:
                j += 1
            after = max(curve[j:j + int(1.5 / STEP)] or [0])
            if (j - i) * STEP >= 0.8 and after >= max(0.5, peak * 0.7):
                moments.append({"t": round(i * STEP, 1), "what": f"goes dark for {(j - i) * STEP:.1f}s, then jumps to {after:.0%} lit"})
            i = j
            continue
        i += 1
    moments.sort(key=lambda m: m["t"])
    short = [e for e in effs if e["end"] - e["start"] <= 0.25]
    flashy = [e for e in effs if e["type"] in FLASHY]

    # hits: do short effects land on a timing track (beats, drums, ...)?
    hits = {}
    for tname, marks in show["timing"].items():
        if len(marks) < 4 or not short:
            continue
        near = sum(1 for e in short if min(abs(e["start"] - m) for m in marks) <= 0.05)
        hits[tname] = round(near / len(short), 2)

    # how busy, in blocks: the song's sections when an analysis is given, else 10-second blocks
    blocks = []
    secs = (analysis or {}).get("sections") or [{"start": t, "end": min(t + 10, dur)} for t in range(0, int(math.ceil(dur)), 10)]
    for sct in secs:
        a, b = int(sct["start"] / STEP), max(int(sct["end"] / STEP), int(sct["start"] / STEP) + 1)
        seg = curve[a:b] or [0]
        starts = sum(1 for e in effs if sct["start"] <= e["start"] < sct["end"])
        lead = Counter()
        for e in effs:
            ov = min(e["end"], sct["end"]) - max(e["start"], sct["start"])
            if ov > 0:
                lead[show["props"].get(e["prop"], {}).get("family", "other")] += ov
        blocks.append({"start": round(sct["start"], 1), "end": round(sct["end"], 1), "lit": round(sum(seg) / len(seg), 2),
                       "changes_per_s": round(starts / max(sct["end"] - sct["start"], 0.1), 1),
                       "leads": [f for f, _ in lead.most_common(2)]})
    return {
        "name": show["name"], "source": show["source"], "duration": round(dur, 2), "layout": show.get("layout", ""),
        "props": {n: {k: v for k, v in p.items() if k != "members" or v} for n, p in show["props"].items()},
        "families": {f: {"share": round(v["time"] / allt, 2), "effects": [t for t, _ in v["types"].most_common(3)],
                         "colors": [c for c, _ in v["colors"].most_common(3)]} for f, v in sorted(fam.items(), key=lambda kv: -kv[1]["time"])},
        "colors": [{"color": c, "share": round(v / allc, 2)} for c, v in ccount.most_common(8)],
        "effects": [{"type": t, "share": round(tlen[t] / allt, 2), "count": tcount[t]} for t, _ in tlen.most_common(10)],
        "lit": {"average": round(sum(curve) / len(curve), 2), "peak": round(peak, 2)},
        "blocks": blocks, "moments": moments[:20],
        "flashes": {"short_effects": len(short), "per_minute": round(len(short) / max(dur / 60, 0.1), 1),
                    "strobe_like": len(flashy), "strobe_types": sorted({e["type"] for e in flashy})},
        "hits_on": hits, "timing_tracks": {k: len(v) for k, v in show["timing"].items()}, "notes": show["notes"],
    }


def print_card(card: dict) -> None:
    mm = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"  # noqa: E731
    print(f"{card['name']} ({card['source']}, {mm(card['duration'])}, {len(card['props'])} props)")
    if card.get("colors"):
        print("  colors: " + ", ".join(f"{c['color']} {c['share']:.0%}" for c in card["colors"][:6]))
    if card.get("effects"):
        print("  effects: " + ", ".join(f"{e['type']} {e['share']:.0%}" for e in card["effects"][:6]))
    for f, v in list(card.get("families", {}).items())[:6]:
        print(f"  {f}: {v['share']:.0%} of the action; {', '.join(v['effects'])}" + (f"; {', '.join(v['colors'])}" if v["colors"] else ""))
    lit = card.get("lit")
    if lit:
        print(f"  how busy: {lit['average']:.0%} of props lit on average, {lit['peak']:.0%} at the peak")
    for b in card.get("blocks", [])[:12]:
        print(f"    {mm(b['start'])}-{mm(b['end'])}: {b['lit']:.0%} lit, {b['changes_per_s']} changes/s, led by {', '.join(b['leads']) or '-'}")
    for m in card.get("moments", [])[:10]:
        print(f"  moment {mm(m['t'])}: {m['what']}")
    fl = card.get("flashes")
    if fl:
        print(f"  flashes: {fl['short_effects']} short hits ({fl['per_minute']}/min)"
              + (f"; strobe-like effects: {fl['strobe_like']} ({', '.join(fl['strobe_types'])})" if fl["strobe_like"] else ""))
    for k, v in (card.get("hits_on") or {}).items():
        print(f"  {v:.0%} of the short hits land on the '{k}' timing track")
    for n in card.get("notes", []):
        print(f"  note: {n}")


# --------------------------------------------------------------------------- study: video stills
def study_stills(folder: Path, sheet: Path | None) -> dict:
    from PIL import Image
    meta = folder / "stills.json"
    items = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else \
        [{"file": p.name, "t": i * 4.0} for i, p in enumerate(sorted(folder.glob("*.jpg")))]
    if isinstance(items, dict):
        items = items.get("stills", [])
    frames = []
    for it in items:
        p = folder / it["file"]
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB")
        im.thumbnail((160, 160))
        px = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
        bright = [q for q in px if max(q) > 110]
        lum = sum(0.3 * r + 0.59 * g + 0.11 * b for r, g, b in px) / len(px) / 255
        cols = Counter(color_name(q) for q in bright)
        cols.pop("black", None)
        frames.append({"t": float(it.get("t", 0)), "file": it["file"], "brightness": round(lum, 3),
                       "lit": round(len(bright) / len(px), 3), "colors": [c for c, _ in cols.most_common(3)],
                       "white_share": round((cols.get("white", 0) + cols.get("warm white", 0)) / max(len(bright), 1), 2)})
    frames.sort(key=lambda f: f["t"])
    if not frames:
        raise SystemExit(f"{folder}: no stills found (stills.json and .jpg files)")
    avg = sum(f["lit"] for f in frames) / len(frames)
    moments = []
    for a, b in zip(frames, frames[1:]):
        if b["lit"] > max(a["lit"] * 2, avg * 1.6) and b["lit"] > 0.05:
            moments.append({"t": b["t"], "what": f"jumps to much brighter ({b['lit']:.0%} of the picture lit)" + (", mostly white" if b["white_share"] > 0.6 else "")})
        if b["lit"] < a["lit"] * 0.35 and a["lit"] > avg:
            moments.append({"t": b["t"], "what": "goes much darker"})
    allc = Counter(c for f in frames for c in f["colors"])
    if sheet:
        _contact_sheet(folder, frames, sheet)
    return {"name": folder.name, "source": "video stills", "duration": frames[-1]["t"], "frames": frames,
            "colors": [{"color": c, "share": round(n / len(frames), 2)} for c, n in allc.most_common(6)],
            "lit": {"average": round(avg, 3), "peak": max(f["lit"] for f in frames)}, "moments": moments,
            "notes": ["Stills show the colors and how much lights up, not which effects were used. "
                      "Look at the contact sheet and lean on the director's notes with times."]}


def _contact_sheet(folder: Path, frames: list, out: Path) -> None:
    from PIL import Image, ImageDraw
    w, h, cols = 240, 135, 6
    rows = math.ceil(len(frames) / cols)
    sheet = Image.new("RGB", (cols * w, rows * (h + 18)), (20, 20, 24))
    d = ImageDraw.Draw(sheet)
    for i, f in enumerate(frames):
        im = Image.open(folder / f["file"]).convert("RGB")
        im.thumbnail((w, h))
        x, y = (i % cols) * w, (i // cols) * (h + 18)
        sheet.paste(im, (x + (w - im.width) // 2, y))
        d.text((x + 4, y + h + 2), f"{int(f['t'] // 60)}:{f['t'] % 60:04.1f}", fill=(230, 230, 230))
    sheet.save(out)


# --------------------------------------------------------------------------- map: their props onto yours
def your_families(base: Path) -> dict:
    doc = H.LorDoc(base)
    preview = doc.root.find("PreviewClass")
    if preview is None:
        raise SystemExit(f"{base.name} has no layout inside it")
    prof = L.house_profile(preview)
    names = defaultdict(list)
    sizes = {t["name"]: (t["w"], t["h"]) for t in prof["trees"] + prof["matrices"]}
    for sp in doc.seq_props():
        n = sp.get("name") or ""
        names[L.family_of(n)].append(n)
    return {"families": names, "sizes": sizes, "profile": prof}


def map_props(show: dict, base: Path) -> dict:
    mine = your_families(base)
    used = Counter()
    for e in show["effects"]:
        used[show["props"].get(e["prop"], {}).get("family", "other")] += e["end"] - e["start"]
    pairs, missing = [], []
    for fam, _ in used.most_common():
        theirs = sorted(n for n, p in show["props"].items() if p["family"] == fam)
        tsize = next((p["size"] for n, p in show["props"].items() if p["family"] == fam and p.get("size")), None)
        ours = mine["families"].get(fam, [])
        how = "same kind"
        if not ours:
            for alt in CLOSEST.get(fam, []):
                if mine["families"].get(alt):
                    ours, how = mine["families"][alt], f"closest you have ({alt})"
                    break
        if ours:
            pairs.append({"theirs": fam, "their_props": theirs[:8], "their_size": tsize, "yours": ours[:12],
                          "your_size": next((list(mine["sizes"][n]) for n in ours if n in mine["sizes"]), None), "how": how})
        else:
            missing.append({"theirs": fam, "their_props": theirs[:8]})
    return {"pairs": pairs, "no_match": missing}


# --------------------------------------------------------------------------- lift: a move from your own show
def snap_near(doc, grid, cs, within=30):
    """Snap to the grid only when a mark is close (within 0.3 s); far from any mark, keep the time."""
    if not grid:
        return cs
    to = H.snap(doc, grid, cs)
    return to if abs(to - cs) <= within else cs


def lift(args) -> int:
    ref, into, out = Path(args.ref), Path(args.into), Path(args.out)
    if out.resolve() in (ref.resolve(), into.resolve()):
        raise SystemExit("--out must be a new file (the originals stay as they are)")
    a, b, at = H.parse_time(args.from_) / 100, H.parse_time(args.to) / 100, H.parse_time(args.at) / 100
    if b <= a:
        raise SystemExit("--to must be after --from")
    k = (H.parse_time(args.length) / 100) / (b - a) if args.length else float(args.stretch)
    src = H.LorDoc(ref)
    if out.exists() and not args.force:
        raise SystemExit(f"{out} exists: pass --force to replace it")
    shutil.copyfile(into, out)
    dst = H.LorDoc(out)
    dst_props = {sp.get("name"): sp for sp in dst.seq_props()}
    pcs = dst.preview_props()
    pats = [p.strip() for p in (args.props or "*").split(",") if p.strip()]
    added, skipped, notes = 0, 0, []
    for sp in src.seq_props():
        name = sp.get("name") or ""
        if not any(fnmatch.fnmatch(name.lower(), p.lower()) for p in pats):
            continue
        tgt = dst_props.get(name)
        if tgt is None:
            if any(e.tag == "effect" for t in list(sp.findall("track")) + list(sp.findall("channel")) for e in t):
                notes.append(f"{name}: not in the new show's layout, skipped")
            continue
        containers = [(t, ("track", t.get("name"))) for t in sp.findall("track")] + \
                     [(c, ("channel", (c.get("row", "0"), c.get("col", "0"), c.get("color", "0")))) for c in sp.findall("channel")]
        for cont, (kind, key) in containers:
            for e in [x for x in cont if x.tag == "effect"]:
                s0, e0 = int(e.get("startCentisecond", 0)) / 100, int(e.get("endCentisecond", 0)) / 100
                if e0 <= a or s0 >= b:
                    continue
                if "picture" in (e.get("settings") or "").lower():
                    notes.append(f"{name} at {H.fmt_time(int(s0 * 100))}: a picture effect, not lifted (place pictures with lor_helper)")
                    continue
                s1, e1 = max(s0, a), min(e0, b)
                ns, ne = at + (s1 - a) * k, at + (e1 - a) * k
                cs, ce = snap_near(dst, args.snap, int(round(ns * 100))), snap_near(dst, args.snap, int(round(ne * 100)))
                if ce <= cs:
                    ce = cs + 5
                if kind == "track":
                    rows = tgt.findall("track")
                    row = next((t for t in rows if t.get("name") == key), rows[0] if rows else None)
                    if row is None:
                        notes.append(f"{name}: no motion row in the new show, skipped")
                        continue
                    container = row
                else:
                    chans = H.ensure_channels(dst, tgt, pcs.get(tgt.get("id")))
                    container = next((c for c in chans if c is not None and (c.get("row", "0"), c.get("col", "0"), c.get("color", "0")) == key), None)
                    if container is None:
                        notes.append(f"{name}: channel {key} not in the new show, skipped")
                        continue
                new = etree.Element("effect")
                for att, val in e.attrib.items():
                    new.set(att, val)
                new.set("startCentisecond", str(cs))
                new.set("endCentisecond", str(ce))
                try:
                    notes += H.place_effect(dst, container, new, "replace" if args.on_overlap == "replace" else "error",
                                            f"{name} {H.fmt_time(cs)}")
                    added += 1
                except H.LorError as exc:
                    skipped += 1
                    if skipped <= 8:
                        notes.append(f"skipped (overlap): {exc}".split(". Pick")[0])
    for n in notes:
        print(n)
    if not added:
        out.unlink()
        raise SystemExit("nothing was lifted: check --from/--to and --props")
    dst.save()
    print(f"lifted {added} effects from {ref.name} {H.fmt_time(int(a * 100))}-{H.fmt_time(int(b * 100))} to "
          f"{H.fmt_time(int(at * 100))} (x{k:.2f}) into {out}" + (f"; {skipped} skipped for overlaps" if skipped else ""))
    return 0


# --------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("study", help="a style card for a show to go by")
    s.add_argument("ref")
    s.add_argument("--layout", help="xLights: xlights_rgbeffects.xml from their show folder")
    s.add_argument("--analysis", help="song.analysis.json of the example's song, to report busy-ness per section")
    s.add_argument("--out", help="write the full card as JSON")
    s.add_argument("--sheet", help="video stills: write a contact sheet PNG to look at")
    m = sub.add_parser("map", help="pair their props with yours by kind")
    m.add_argument("ref")
    m.add_argument("--to", required=True, help="your sequence (its layout is inside it)")
    m.add_argument("--layout")
    m.add_argument("--out")
    li = sub.add_parser("lift", help="copy a move from your own show into a new file")
    li.add_argument("ref")
    li.add_argument("--from", dest="from_", required=True)
    li.add_argument("--to", required=True)
    li.add_argument("--into", required=True, help="the show to add the move to (not changed: see --out)")
    li.add_argument("--at", required=True, help="where the move starts in the new show")
    li.add_argument("--out", required=True)
    li.add_argument("--props", help="comma-separated prop names or wildcards (default: every prop)")
    li.add_argument("--stretch", default="1.0", help="time factor, e.g. 0.9 to play it 10%% faster")
    li.add_argument("--length", help="fit the move to this length instead (e.g. 8s)")
    li.add_argument("--snap", help="snap starts and ends to this timing grid of the new show (e.g. Beats)")
    li.add_argument("--on-overlap", choices=["skip", "replace"], default="skip")
    li.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "study":
        ref = Path(a.ref)
        if ref.is_dir():
            card = study_stills(ref, Path(a.sheet) if a.sheet else None)
            mm = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"  # noqa: E731
            print(f"{card['name']} (video stills, {len(card['frames'])} frames to {mm(card['duration'])})")
            print("  colors: " + ", ".join(f"{c['color']} in {c['share']:.0%} of stills" for c in card["colors"]))
            print(f"  how bright: {card['lit']['average']:.0%} of the picture lit on average, {card['lit']['peak']:.0%} at the brightest")
            for mo in card["moments"]:
                print(f"  moment {mm(mo['t'])}: {mo['what']}")
            print(f"  note: {card['notes'][0]}")
            if a.sheet:
                print(f"  contact sheet: {a.sheet}")
        else:
            analysis = json.loads(Path(a.analysis).read_text()) if a.analysis else None
            card = style_card(load(ref, Path(a.layout) if a.layout else None), analysis)
            print_card(card)
        if a.out:
            Path(a.out).write_text(json.dumps(card, indent=1), encoding="utf-8")
            print(f"wrote {a.out}")
        return 0
    if a.cmd == "map":
        res = map_props(load(Path(a.ref), Path(a.layout) if a.layout else None), Path(a.to))
        for pr in res["pairs"]:
            ts = f" {pr['their_size'][0]}x{pr['their_size'][1]}" if pr.get("their_size") else ""
            ys = f" {pr['your_size'][0]}x{pr['your_size'][1]}" if pr.get("your_size") else ""
            print(f"  their {pr['theirs']}{ts} ({len(pr['their_props'])}: {', '.join(pr['their_props'][:3])}) -> your "
                  f"{', '.join(pr['yours'][:4])}{' ...' if len(pr['yours']) > 4 else ''}{ys}  [{pr['how']}]")
        for ms in res["no_match"]:
            print(f"  their {ms['theirs']} ({', '.join(ms['their_props'][:3])}) -> nothing like it at your house: leave it out")
        if a.out:
            Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
        return 0
    return lift(a)


if __name__ == "__main__":
    sys.exit(main())
