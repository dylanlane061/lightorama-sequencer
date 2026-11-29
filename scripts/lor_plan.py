#!/usr/bin/env python3
"""lor_plan.py: turn a readable show plan (JSON) into an S6 sequence.

    python lor_plan.py targets BASE.loredit                    # what you can aim cues at
    python lor_plan.py draft BASE.loredit --analysis song.analysis.json --out plan.json [--palette red,green,white,gold]
    python lor_plan.py compile plan.json --base BASE.loredit --out "My Song.loredit"
    python lor_plan.py variety plan.json [--against other_song/plan.json ...]   # is the show repeating itself?

BASE is an empty sequence for the layout (lor_new.py) with the song's timing grids
(lor_audio.py --write-grids). compile never edits BASE: it copies it to --out, then adds
every effect in one pass with the same checks lor_helper uses.

PLAN FORMAT (see references/plan_format.md for the full reference)
{
  "title": "Carol of the Bells",
  "analysis": "song.analysis.json",          # beats/bars/accents come from here
  "palettes": {"main": ["red", "white"], "accent": ["gold"]},
  "aliases":  {"windows": ["*Window*"], "trees": ["RGB Tree*"], "arches": ["LOR Group-RGB Arches"]},
  "defaults": {"on_overlap": "skip"},
  "sections": [
    {"start": "0:00", "end": "0:15.3", "label": "intro",
     "cues": [
       {"targets": "windows", "type": "fade", "from": 0, "to": 100},
       {"targets": "arches", "preset": "wash", "colors": "main", "intensity": [0, 100]},
       {"targets": "mini_trees", "type": "pulse", "rhythm": "chase", "every": "beat", "order": "left_to_right"},
       {"targets": "matrix", "picture": "art/snowman.gif"}
     ]}
  ],
  "accents": [{"targets": "rooflines", "type": "pulse", "colors": "accent", "min_strength": 0.9, "length": 0.3}]
}

Cue keys
  targets   alias, prop/group name, or glob ("*Arch*"); a list mixes them
  type      channel look for traditional / dumb-RGB props: on | fade | pulse | shimmer | twinkle
  preset    motion look for pixel props and groups (lor_helper presets, e.g. wash, bars, spiral_left)
  picture   image or GIF for pixel props / groups (PictureXY, embedded)
            A cue can give both type and preset: each target gets the one that fits it.
            Give only one and the other is derived (preset -> on in colours[0];
            type -> wash).
  colors    palette name or list (dumb RGB uses colors[0], cycling per step; motion uses all)
  intensity number or [from, to]; from/to for fades (channel)
  rhythm    hold (default: one effect for the whole span) | pulse | chase | alternate | random
  every     8th | 16th | beat | half (= every 2 beats) | bar | 2bars | <seconds>s | <mark set name>
  length    fraction of each step that is lit (default 0.85) or "<sec>s"
  order     file | left_to_right | right_to_left | bottom_to_top | top_to_bottom (chase order)
  row       motion row name for pixel targets (default: first free whole-prop row)
  start/end override the section times for this cue
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import math
import random
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lor_helper as H  # noqa: E402
import lor_layout as L  # noqa: E402

PALETTES = {
    "classic": ["red", "green", "white", "gold"],
    "candy": ["red", "white"],
    "icy": ["ice blue", "white", "blue"],
    "warm": ["warm white", "gold", "orange"],
    "patriotic": ["red", "white", "blue"],
    "halloween": ["orange", "purple", "green"],
    "party": ["magenta", "cyan", "gold", "blue"],
}
FACE_WORDS = ("face", "mouth", "eyes", "singing")


def t_of(x) -> float:
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().lower()
    if ":" in s:
        m, sec = s.split(":", 1)
        return int(m) * 60 + float(sec.rstrip("s"))
    return float(s.rstrip("s"))


# --------------------------------------------------------------------------- targets
class Show:
    def __init__(self, path: Path):
        self.doc = H.LorDoc(path)
        self.seq_props = self.doc.seq_props()
        pcs = self.doc.preview_props()
        groups = self.doc.preview_groups()
        preview = self.doc.root.find("PreviewClass")
        self.layout = L.build_layout(preview) if preview is not None else {"props": {}, "groups": {}}
        self.info = {}
        for sp in self.seq_props:
            sid = sp.get("id")
            kind = self.doc.kind_of(sp)
            if sid in self.layout["props"]:
                nodes = self.layout["props"][sid].nodes
                shape = self.layout["props"][sid].shape
            elif sid in self.layout.get("groups", {}):
                members = L.flatten_group(self.layout, sid)
                nodes = [nd for m in members for nd in self.layout["props"][m].nodes]
                shape = "group"
            else:
                nodes, shape = [], ""
            cx = sum(n[0] for n in nodes) / len(nodes) if nodes else 0
            cy = sum(n[1] for n in nodes) / len(nodes) if nodes else 0
            rows = [t for t in sp.findall("track")]
            channel_kind = kind in ("traditional", "dumb_rgb")
            self.info[sid] = {"sp": sp, "name": sp.get("name") or "", "kind": kind, "shape": shape,
                              "x": cx, "y": cy, "lights": len(nodes), "motion": bool(rows) and not channel_kind,
                              "rows": len(rows),
                              "channel": channel_kind, "pc": pcs.get(sid),
                              "face": any(w in (sp.get("name") or "").lower() for w in FACE_WORDS)}
        self.order = [sp.get("id") for sp in self.seq_props]

    def resolve(self, spec, aliases, seen=None) -> list[str]:
        seen = seen or set()
        items = spec if isinstance(spec, list) else [spec]
        out: list[str] = []
        for it in items:
            it = str(it)
            if it in aliases and it not in seen:
                out += self.resolve(aliases[it], aliases, seen | {it})
                continue
            exact = [sid for sid in self.order if self.info[sid]["name"] == it]
            hits = exact or [sid for sid in self.order if fnmatch.fnmatch(self.info[sid]["name"].lower(), it.lower())]
            if not hits:
                raise H.LorError(f"target {it!r} matches nothing (run `lor_plan.py targets` to see names)")
            out += hits
        seen_ids, uniq = set(), []
        for sid in out:
            if sid not in seen_ids:
                seen_ids.add(sid)
                uniq.append(sid)
        return uniq

    def ordered(self, ids, how):
        how = (how or "file").lower()
        key = {"left_to_right": lambda s: self.info[s]["x"], "right_to_left": lambda s: -self.info[s]["x"],
               "bottom_to_top": lambda s: self.info[s]["y"], "top_to_bottom": lambda s: -self.info[s]["y"]}.get(how)
        return sorted(ids, key=key) if key else list(ids)


# --------------------------------------------------------------------------- compile
class Compiler:
    def __init__(self, show: Show, plan: dict, plan_dir: Path):
        self.s, self.plan, self.dir = show, plan, plan_dir
        self.aliases = plan.get("aliases", {})
        self.palettes = {**PALETTES, **plan.get("palettes", {})}
        self.defaults = {"on_overlap": "skip", "length": 0.85, **plan.get("defaults", {})}
        self.analysis = {}
        if plan.get("analysis"):
            ap = (plan_dir / plan["analysis"]) if not Path(plan["analysis"]).is_absolute() else Path(plan["analysis"])
            self.analysis = json.loads(ap.read_text(encoding="utf-8"))
        self.warnings: list[str] = []
        self.count = 0
        self.rng = random.Random(7)
        self.pictures: dict[str, str] = {}
        self.marks = {k: sorted(t_of(x) for x in v) for k, v in plan.get("marks", {}).items()}
        self.face_parts = self._face_parts()      # props a singing face uses: ordinary cues leave them alone

    def _face_parts(self) -> set:
        ids = set()
        for entry in self.plan.get("faces", []):
            face = entry.get("face")
            try:
                if not isinstance(face, dict):
                    p = Path(face)
                    face = json.loads((p if p.is_absolute() else self.dir / p).read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                continue
            for f in face.get("faces", [face]):
                refs = [r for v in f.get("shapes", {}).values() for r in v]
                refs += [r for k in ("eyes_open", "eyes_closed", "always", "singing") for r in f.get(k, [])]
                for r in refs:
                    ids.update(self.s.resolve(r.partition("#")[0], self.aliases))
        return ids

    def colors(self, spec):
        if spec is None:
            return list(self.palettes.get("main", PALETTES["classic"]))
        if isinstance(spec, str):
            return list(self.palettes.get(spec, [spec]))
        return list(spec)

    def steps(self, a: float, b: float, every) -> list[tuple[float, float, int]]:
        """(start, end, phase) steps. `phase` counts on the song-wide grid (or the whole mark
        set), not from the cue's start, so every cue using the same grid stays in step:
        snowflake wheels that join at different times still show the same spoke."""
        if isinstance(every, str) and every in self.marks:   # a named mark set from the plan
            allm = self.marks[every]
            idx = [i for i, t in enumerate(allm) if a - 1e-3 <= t < b]
            return [(allm[i], max(allm[i] + 0.05, min(allm[i + 1] if i + 1 < len(allm) else b, b)), i) for i in idx]
        if isinstance(every, list):
            allm = sorted(t_of(x) for x in every)
            idx = [i for i, t in enumerate(allm) if a - 1e-3 <= t < b]
            return [(allm[i], max(allm[i] + 0.05, min(allm[i + 1] if i + 1 < len(allm) else b, b)), i) for i in idx]
        every = str(every or "beat").lower()
        beats = [t for t in self.analysis.get("beats", [])]
        bars = [t for t in self.analysis.get("downbeats", [])]
        grid = None
        if every in ("8th", "16th") and len(beats) > 1:   # subdivisions of the beat, still song-wide
            n = 2 if every == "8th" else 4
            grid = [beats[i] + (beats[i + 1] - beats[i]) * j / n for i in range(len(beats) - 1) for j in range(n)]
        elif every in ("beat", "half", "2beats"):
            grid = beats[::2] if every != "beat" else beats
        elif every in ("bar", "2bars"):
            grid = bars[::2] if every == "2bars" else bars
        if grid:
            idx = [i for i, t in enumerate(grid) if a - 1e-3 <= t < b - 0.05]
            if idx:
                out = []
                if grid[idx[0]] > a + 0.05:                 # lead-in before the first grid point
                    out.append((a, grid[idx[0]], idx[0] - 1))
                for j, i in enumerate(idx):
                    e = grid[idx[j + 1]] if j + 1 < len(idx) else b
                    out.append((grid[i], min(e, b), i))
                return out
        step = t_of(every) if re.match(r"^[\d.]+s?$", every) else (60 / self.analysis.get("tempo", 120)) * (4 if "bar" in every else 1)
        out = []
        k = int(math.ceil(a / step - 1e-6))
        while k * step < b - 0.05:
            t = k * step
            out.append((t, min(b, t + step), k))
            k += 1
        return out

    def lit_len(self, cue, a, b):
        ln = cue.get("length", self.defaults["length"])
        if isinstance(ln, str) and ln.endswith("s"):
            return min(b - a, float(ln[:-1]))
        return max(0.05, (b - a) * float(ln))

    # -- one effect on one target ----------------------------------------------------------
    def put(self, sid, cue, a, b, step_i=0, level=None, row=None):
        info = self.s.info[sid]
        doc = self.s.doc
        row = row or cue.get("rows_by_target", {}).get(info["name"])
        cs0, cs1 = int(round(a * 100)), int(round(b * 100))
        if doc.total:
            cs1 = min(cs1, doc.total)
        if cs1 - cs0 < 3:
            return
        cols = self.colors(cue.get("colors"))
        policy = cue.get("on_overlap", self.defaults["on_overlap"])
        lv = level or cue.get("intensity", 100)
        i0, i1 = (lv if isinstance(lv, list) else [lv, lv])
        if info["channel"]:
            typ = cue.get("type") or "on"
            sp = info["sp"]
            n_ch = len(H.expected_channels(info["pc"])) or 1
            pick = cue.get("channels")          # face parts: one channel of a multi-channel prop ("Face#2")
            want = set(range(n_ch)) if pick is None else {i for i in pick if 0 <= i < n_ch}
            if pick is not None and not want:
                self.warnings.append(f"{info['name']}: no channel {pick} (it has 0..{n_ch - 1})")
                return
            chans = H.ensure_channels(doc, sp, info["pc"], only=want)
            for ch in [c for i, c in enumerate(chans) if c is not None and i in want]:
                settings = {"on": "INTENSITY", "fade": "INTENSITY", "pulse": "INTENSITY",
                            "shimmer": "SHIMMER", "twinkle": "TWINKLE"}.get(typ, "INTENSITY")
                if typ == "fade":
                    a_, b_ = cue.get("from", i0 if isinstance(lv, list) else 100), cue.get("to", i1 if isinstance(lv, list) else 0)
                elif typ == "pulse":
                    a_, b_ = (level if level is not None else cue.get("from", 100)), cue.get("to", 0)
                else:
                    a_, b_ = i0, i1
                if info["kind"] == "dumb_rgb":
                    col = H.parse_color(cols[step_i % len(cols)])
                    if settings == "TWINKLE":
                        settings = "SHIMMER"
                    v0, v1 = H.argb_signed(col, a_), H.argb_signed(col, b_)
                    lvl = {"intensity": str(v0)} if v0 == v1 and settings == "INTENSITY" else {"startIntensity": str(v0), "endIntensity": str(v1)}
                elif settings == "SHIMMER":
                    lvl = {"startIntensity": str(a_), "endIntensity": str(b_)}
                else:
                    lvl = H.level_attrs(None, a_, b_) if a_ != b_ else {"intensity": str(a_)}
                self._place(ch, H.new_effect(cs0, cs1, settings, lvl), policy, info["name"])
        elif info["motion"]:
            track = self._row(info, {**cue, "row": row} if row else cue, cs0, cs1)
            if track is None:
                return
            if cue.get("picture"):
                side = self._picture_side(cue["picture"])
                if side is None:
                    return
            else:
                preset = cue.get("preset") or "wash"
                learned = H.load_templates().get("presets", {})
                cycle = cue.get("options_cycle")
                if isinstance(cycle, dict):          # per target: {"House L": [...], "House R": [...]}
                    cycle = cycle.get(info["name"], cycle.get("*"))
                if cycle:                            # step k uses entry k (song-wide phase): back-and-forth sways
                    name = cue.get("effect") or (learned.get(preset, {}).get("effect") or H.PRESETS.get(preset, (preset,))[0])
                    opts = cycle[step_i % len(cycle)]
                elif cue.get("options") is not None:   # same effect as the preset, own option string
                    name = cue.get("effect") or (learned.get(preset, {}).get("effect") or H.PRESETS.get(preset, (preset,))[0])
                    opts = cue["options"]
                elif preset in learned:
                    name, opts = learned[preset]["effect"], learned[preset]["options"]
                elif preset in H.PRESETS:
                    name, opts = H.PRESETS[preset]
                else:
                    self.warnings.append(f"unknown preset {preset!r} (cue on {info['name']}): skipped")
                    return
                use = cols if len(cols) <= 5 else cols[:5]
                cyc = cue.get("cycle_colors", preset == "wash")
                if cue.get("rhythm", "hold") != "hold" and cyc and len(cols) > 1:
                    use = [cols[step_i % len(cols)]]
                side = f"lightorama_{name}:{H.palette(use)}:{opts}"
            if cue.get("rhythm", "hold") != "hold" and not isinstance(lv, list) and cue.get("type") == "pulse":
                i0, i1 = (level if level is not None else cue.get("from", 100)), cue.get("to", 0)
            lvl = H.level_attrs(None, i0, i1) if i0 != i1 else {"intensity": str(i0)}
            eff = H.new_effect(cs0, cs1, f"{H.MIX_ONE_SIDED}|{side}|{H.NONE_SIDE}", lvl)
            self._place(track, eff, policy, f"{info['name']}/{track.get('name')}")
        else:
            self.warnings.append(f"{info['name']}: no channels or motion rows; skipped")

    def _row(self, info, cue, cs0, cs1):
        tracks = info["sp"].findall("track")
        if cue.get("row"):
            for t in tracks:
                if (t.get("name") or "").lower() == str(cue["row"]).lower():
                    return t
            self.warnings.append(f"{info['name']}: no row {cue['row']!r}")
            return None
        whole = [t for t in tracks if H.track_type(t) == "none"] or tracks
        for t in whole:
            if not any(H.span(x)[0] < cs1 and cs0 < H.span(x)[1] for x in H.effects_in(t)):
                return t
        return whole[0] if whole else None

    def _picture_side(self, path_s):
        p = Path(path_s)
        p = p if p.is_absolute() else self.dir / p
        if not p.is_file():
            self.warnings.append(f"picture {path_s} not found")
            return None
        if str(p) not in self.pictures:
            self.pictures[str(p)] = H.embed_picture(self.s.doc, p)
        opts, _ = H._picture_options("picturexy", self.pictures[str(p)])
        return f"lightorama_picturexy:{H.palette(None)}:{opts}"

    def _place(self, container, eff, policy, label):
        try:
            H.place_effect(self.s.doc, container, eff, "replace" if policy == "replace" else "error", label)
            self.count += 1
        except H.LorError as exc:
            if policy == "error":
                raise
            self.warnings.append(f"skipped: {exc}")

    # -- a cue over a span ------------------------------------------------------------------
    def run_cue(self, cue, a, b):
        ids = self.s.ordered(self.s.resolve(cue["targets"], self.aliases), cue.get("order"))
        if not cue.get("include_faces"):
            ids = [i for i in ids if not self.s.info[i]["face"] and i not in self.face_parts] or ids
        rhythm = cue.get("rhythm", "hold")
        if rhythm == "hold":
            for sid in ids:
                self.put(sid, cue, a, b)
            return
        if rhythm == "wave":   # sweep across the yard by real position: each target starts as the wave reaches it
            sweep = t_of(cue.get("sweep", 60 / self.analysis.get("tempo", 120) * 4))
            xs = [self.s.info[i]["x"] for i in ids]
            lo, hi = min(xs), max(xs)
            rev = str(cue.get("order", "left_to_right")).lower() == "right_to_left"
            ln = t_of(cue.get("length", "0.6s"))
            for sid in ids:
                f = (self.s.info[sid]["x"] - lo) / ((hi - lo) or 1)
                f = 1 - f if rev else f
                st = a + f * sweep
                if st < b:
                    self.put(sid, cue, st, min(b, st + ln))
            return
        steps = self.steps(a, b, cue.get("every", "beat"))
        ramp = cue.get("ramp")
        rows = cue.get("rows")
        for s0, s1, k in steps:
            k = max(k, 0)
            e1 = s0 + self.lit_len(cue, s0, s1)
            lvl = None
            if ramp:   # intensity grows (or fades) across the cue: e.g. a train getting started
                f = (s0 - a) / max(1e-6, b - a)
                lvl = int(round(ramp[0] + (ramp[1] - ramp[0]) * f))
            if rhythm == "spin" and rows:   # every target lights the next row in turn (snowflake arms = wheel spokes)
                step_rows = rows[k % len(rows)]
                for sid in ids:
                    for rw in (step_rows if isinstance(step_rows, list) else [step_rows]):
                        self.put(sid, cue, s0, e1, step_i=k, level=lvl, row=rw)
                continue
            if rhythm == "pulse":
                chosen = ids
            elif rhythm == "chase":
                width = int(cue.get("width", 1))
                chosen = [ids[(k + j) % len(ids)] for j in range(width)]
            elif rhythm == "alternate":
                chosen = ids[k % 2::2]
            elif rhythm == "random":
                chosen = self.rng.sample(ids, max(1, int(len(ids) * float(cue.get("share", 0.4)))))
            else:
                raise H.LorError(f"unknown rhythm {rhythm!r}")
            for sid in chosen:
                self.put(sid, cue, s0, e1, step_i=k, level=lvl, row=(rows[k % len(rows)] if rows else None))

    def run(self):
        for sec in self.plan.get("sections", []):
            a0, b0 = t_of(sec["start"]), t_of(sec["end"])
            for cue in sec.get("cues", []):
                a = t_of(cue["start"]) if "start" in cue else a0
                b = t_of(cue["end"]) if "end" in cue else b0
                try:
                    self.run_cue(cue, a, b)
                except H.LorError as exc:
                    self.warnings.append(f"section {sec.get('label', a0)}: {exc}")
        for face in self.plan.get("faces", []):
            self.run_face(face)
        for acc in self.plan.get("accents", []):
            ms = float(acc.get("min_strength", 0.9))
            ln = t_of(acc.get("length", 0.3))
            for hit in self.analysis.get("accents", []):
                if hit["strength"] >= ms and (("start" not in acc) or hit["t"] >= t_of(acc["start"])) and \
                        (("end" not in acc) or hit["t"] < t_of(acc["end"])):
                    try:
                        cue = {"type": "pulse", **acc, "rhythm": "hold"}
                        for sid in self.s.resolve(acc["targets"], self.aliases):
                            self.put(sid, cue, hit["t"], hit["t"] + ln)
                    except H.LorError as exc:
                        self.warnings.append(f"accent: {exc}")


    def run_face(self, entry):
        """A singing face: a mouth track from lor_lipsync.py put on the face's props (see
        references/singing_faces.md). {"track": "song.mouth.json", "face": "face.json" or {...},
        "start", "end", "intensity", "on_overlap"}."""
        import lor_lipsync as LS

        def path(p):
            p = Path(p)
            return p if p.is_absolute() else self.dir / p
        track = LS.load_track(path(entry["track"]))
        face = entry["face"]
        if not isinstance(face, dict):
            face = json.loads(path(face).read_text(encoding="utf-8"))
        if "faces" in face:                     # a map with several faces: pick one by name
            want = entry.get("name")
            pick = [f for f in face["faces"] if want in (None, f.get("name"))]
            if not pick:
                self.warnings.append(f"face map has no face named {want!r}")
                return
            face = pick[0]
        w0, w1 = track.get("window", [0, self.s.doc.total / 100])
        a = t_of(entry["start"]) if "start" in entry else w0
        b = t_of(entry["end"]) if "end" in entry else w1
        colors = face.get("colors", {})
        for ref, spans in LS.part_spans(track, face, a, b).items():
            name, _, ch = ref.partition("#")
            ids = self.s.resolve(name, self.aliases)
            if not ids:
                self.warnings.append(f"face part {name!r} matches nothing")
                continue
            cue = {"type": "on", "preset": "wash", "colors": [colors.get(ref, colors.get(name, face.get("color", "white")))],
                   "intensity": entry.get("intensity", face.get("intensity", 100)),
                   "on_overlap": entry.get("on_overlap", "skip")}
            if ch.strip().isdigit():
                cue["channels"] = [int(ch)]
            for sid in ids:
                for s0, s1 in spans:
                    self.put(sid, cue, s0, s1)


def cmd_compile(args):
    plan_path = Path(args.plan)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    out = Path(args.out)
    if out.resolve() == Path(args.base).resolve():
        sys.exit("--out must differ from --base (compile never edits the base sequence)")
    if out.exists() and not args.force:
        sys.exit(f"{out} exists; pass --force to overwrite it")
    shutil.copy2(args.base, out)
    show = Show(out)
    c = Compiler(show, plan, plan_path.parent)
    c.run()
    data = show.doc.to_bytes()
    out.write_bytes(data)
    print(f"wrote {out}: {c.count} effects from {len(plan.get('sections', []))} sections")
    seen = set()
    for w in c.warnings:
        k = re.sub(r"\d", "#", w)[:90]
        if k in seen:
            continue
        seen.add(k)
        print("warning:", w)
    if len(c.warnings) > len(seen):
        print(f"({len(c.warnings) - len(seen)} similar warnings hidden)")
    return 0


# --------------------------------------------------------------------------- targets / draft
CATEGORIES = [  # (alias, name keywords) - first match wins; used for drafts and `targets`
    ("faces", FACE_WORDS),
    ("mega_trees", ("tree 16x", "tree 32x", "mega", "rgb tree")),
    ("matrix", ("matrix",)),
    ("windows", ("window", "frame")),
    ("rooflines", ("roof", "eave", "gutter", "outline", "vertical")),
    ("arches", ("arch",)),
    ("canes", ("cane",)),
    ("stars", ("star",)),
    ("snowflakes", ("snowflake", "spinner", "mandala")),
    ("mini_trees", ("mini tree", "minitree", "mini-tree")),
    ("bushes", ("bush", "shrub", "hedge")),
    ("stakes", ("stake", "firestick")),
    ("floods", ("flood",)),
    ("columns", ("column", "pillar", "post")),
    ("curtains", ("curtain", "icicle")),
]


def categorize(show: Show):
    cats: dict[str, dict[str, list[str]]] = {}
    for sid in show.order:
        inf = show.info[sid]
        n = inf["name"].lower()
        cat = next((c for c, words in CATEGORIES if any(w in n for w in words)), "other")
        sub = "groups" if inf["kind"] == "group" else ("pixel" if inf["kind"] == "pixel" or inf["motion"] else "channel")
        cats.setdefault(cat, {}).setdefault(sub, []).append(inf["name"])
    return cats


def cmd_targets(args):
    show = Show(Path(args.base))
    cats = categorize(show)
    print(f"{len(show.order)} targets. Aliases a draft would use (edit freely in the plan):")
    for cat, subs in sorted(cats.items()):
        for sub, names in subs.items():
            ex = ", ".join(names[:4]) + (" ..." if len(names) > 4 else "")
            print(f"  {cat:12} {sub:8} x{len(names):3}  {ex}")
    return 0


def cmd_draft(args):
    show = Show(Path(args.base))
    a = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    cats = categorize(show)
    aliases: dict[str, list[str]] = {}
    for cat, subs in cats.items():
        if cat in ("faces", "other"):
            continue
        # pixel looks: prefer groups (one effect covers every member, like LOR's own sequences)
        # only groups that have motion rows can be sequenced directly (S6 copies the group's
        # MotionRowDefaults; groups without them have none)
        groups = [g for g in subs.get("groups", []) if any(show.info[s]["motion"] for s in show.resolve(g, {}))]
        pix = [n for n in subs.get("pixel", []) if any(show.info[s]["motion"] for s in show.resolve(n, {}))]
        if groups:
            aliases[f"{cat}_px"] = groups[:1] if len(groups) > 1 and cat in ("mini_trees",) else groups[:3]
        elif pix:
            aliases[f"{cat}_px"] = pix
        if subs.get("channel"):
            aliases[f"{cat}_ac"] = subs["channel"]
    pal = args.palette.split(",") if args.palette else PALETTES.get(args.style, PALETTES["classic"])
    px = [k for k in aliases if k.endswith("_px")]
    ac = [k for k in aliases if k.endswith("_ac")]
    big = [k for k in px if k.startswith(("mega_trees", "matrix"))]
    small_px = [k for k in px if k not in big]
    sections = []
    looks_mid = ["twinkle", "garland_up", "blend_up", "lines"]
    looks_high = ["bars", "meteors_down", "spiral_left", "ripple", "blend_expand", "spiral_right"]
    secs = a["sections"]
    for i, sec in enumerate(secs):
        lvl, cues = sec["level"], []
        first, last = i == 0, i == len(secs) - 1
        if lvl == "low":
            for k in ac[:4]:
                cues.append({"targets": k, "type": "fade" if first else "on", "from": 0, "to": 60, "intensity": 60})
            for k in small_px[:3]:
                cues.append({"targets": k, "preset": "wash", "colors": [pal[i % len(pal)]], "intensity": [0, 60] if first else 50})
            for k in big:
                cues.append({"targets": k, "preset": "twinkle", "colors": "main", "intensity": 70})
        elif lvl == "mid":
            for j, k in enumerate(ac):
                cues.append({"targets": k, "type": "pulse" if j % 2 == 0 else "on", "rhythm": "chase" if j % 2 == 0 else "hold",
                             "every": "beat", "order": "left_to_right", "intensity": 80})
            for j, k in enumerate(small_px):
                cues.append({"targets": k, "preset": looks_mid[(i + j) % len(looks_mid)], "colors": "main"})
            for k in big:
                cues.append({"targets": k, "preset": "spiral_left" if i % 2 else "garland_up", "colors": "main"})
        else:
            for j, k in enumerate(ac):
                cues.append({"targets": k, "type": "pulse", "rhythm": "pulse" if j % 2 == 0 else "alternate", "every": "beat"})
            for j, k in enumerate(small_px):
                cues.append({"targets": k, "preset": looks_high[(i + j) % len(looks_high)], "colors": "main",
                             "rhythm": "pulse", "every": "bar", "length": 1.0})
            for k in big:
                cues.append({"targets": k, "preset": looks_high[(i + 2) % len(looks_high)], "colors": "main",
                             "rhythm": "pulse", "every": "bar", "length": 1.0})
        if last and lvl != "high":
            for c in cues:
                if c.get("type") in ("on", None) and "preset" not in c:
                    c.update({"type": "fade", "from": 80, "to": 0})
                elif "preset" in c and c.get("rhythm", "hold") == "hold":
                    c["intensity"] = [70, 0]
        sections.append({"start": round(sec["start"], 2), "end": round(sec["end"], 2),
                         "label": f"{sec['label']} [{sec['group']}] energy {sec['energy']}", "cues": cues})
    accents = []
    roof = next((k for k in px if k.startswith("rooflines")), None) or next((k for k in ac if k.startswith(("rooflines", "windows"))), None)
    if roof:
        accents.append({"targets": roof, "type": "pulse", "preset": "wash", "colors": ["white"], "min_strength": 1.0,
                        "length": 0.25, "on_overlap": "skip"})
    plan = {"title": a.get("file", "show"), "analysis": str(Path(args.analysis).resolve()) if args.absolute else
            str(Path(args.analysis)), "palettes": {"main": pal, "accent": [pal[-1]]}, "aliases": aliases,
            "defaults": {"on_overlap": "skip"}, "sections": sections, "accents": accents,
            "_notes": ["Auto-drafted from the song analysis: a starting point.",
                       "Edit palettes/aliases/cues to follow the creative direction, then compile.",
                       "Faces are left out: a singing face needs its own mouth track (lor_lipsync.py, references/singing_faces.md)."]}
    Path(args.out).write_text(json.dumps(plan, indent=1), encoding="utf-8")
    n = sum(len(s["cues"]) for s in sections)
    print(f"wrote {args.out}: {len(sections)} sections, {n} cues, aliases: {', '.join(aliases)}")
    return 0


# --------------------------------------------------------------------------- variety check
def _gif_recipe(path: Path):
    try:
        from PIL import Image
        c = Image.open(path).info.get("comment")
        return json.loads(c.decode() if isinstance(c, bytes) else c) if c else None
    except Exception:  # noqa: BLE001
        return None


def _plan_looks(plan: dict, plan_dir: Path):
    """Per-section cue signatures, densities, colours and pictures, for the variety report."""
    pals = {**PALETTES, **plan.get("palettes", {})}

    def cols(spec):
        if spec is None:
            spec = "main"
        if isinstance(spec, str):
            return tuple(pals.get(spec, [spec]))
        return tuple(spec)

    def tgt(t):
        return tuple(sorted(t)) if isinstance(t, list) else (t,)
    out = []
    for sec in plan.get("sections", []):
        cues, colours, pics, targets = [], set(), [], set()
        for cue in sec.get("cues", []):
            look = cue.get("picture") and "picture" or cue.get("preset") or cue.get("type") or "default"
            sig = (tgt(cue.get("targets", "?")), look, cue.get("rhythm", "hold"), str(cue.get("every", "")),
                   cols(cue.get("colors")))
            cues.append(sig)
            colours.update(sig[4])
            targets.update(sig[0])
            if cue.get("picture"):
                pp = Path(cue["picture"])
                pp = pp if pp.is_absolute() else plan_dir / pp
                pics.append((cue["picture"], _gif_recipe(pp) if pp.exists() else None))
        out.append({"label": sec.get("label", ""), "start": t_of(sec["start"]), "end": t_of(sec["end"]),
                    "cues": cues, "colours": colours, "targets": targets, "pictures": pics})
    return out


def _recipe_key(r):
    if not r:
        return None
    if r.get("tool") in ("lor_pixelart", "lor_lipsync"):
        return ("scene", r.get("scene"))
    return ("motif", "+".join(r.get("motifs", [])), r.get("motion"), r.get("arrange"))


def cmd_variety(args):
    plan_path = Path(args.plan)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    secs = _plan_looks(plan, plan_path.parent)
    if not secs:
        sys.exit("the plan has no sections")
    found, ideas = [], []
    fmt = lambda x: f"{int(x // 60)}:{x % 60:05.2f}"  # noqa: E731
    name = lambda i: f"{fmt(secs[i]['start'])} {secs[i]['label'] or 'section'}"  # noqa: E731
    energy = {}
    if plan.get("analysis"):
        ap = Path(plan["analysis"])
        ap = ap if ap.is_absolute() else plan_path.parent / ap
        if ap.exists():
            an = json.loads(ap.read_text(encoding="utf-8"))
            for i, s_ in enumerate(secs):
                mid = (s_["start"] + s_["end"]) / 2
                hit = [a["energy"] for a in an.get("sections", []) if a["start"] <= mid < a["end"]]
                if hit:
                    energy[i] = hit[0]

    print(f"Variety check: {plan.get('title', plan_path.name)} ({len(secs)} sections)\n")
    for i, s_ in enumerate(secs):
        e = f"  energy {energy[i]:.2f}" if i in energy else ""
        looks = sorted({c[1] for c in s_["cues"]})
        print(f"  {name(i):34} {len(s_['targets']):2} target sets  {len(s_['colours'])} colours  "
              f"{', '.join(looks)}{e}")
    print()
    # 1. neighbours that look the same
    for i in range(1, len(secs)):
        if secs[i]["cues"] and set(secs[i]["cues"]) == set(secs[i - 1]["cues"]):
            found.append(f"{name(i - 1)} and {name(i)} have identical cues: the change of section won't show. "
                         "Change the lead props, the colours or the rhythm.")
    # 2. one look reused across the song
    uses: dict = {}
    for i, s_ in enumerate(secs):
        for c in set(s_["cues"]):
            uses.setdefault(c, []).append(i)
    lim = max(3, int(len(secs) * 0.5 + 0.999))
    for c, idx in uses.items():
        if len(idx) >= lim and c[1] != "picture":
            found.append(f"The same look ({'/'.join(c[0])}: {c[1]}, {' '.join(x for x in c[2:4] if x)}, {'/'.join(c[4])}) is in {len(idx)} "
                         f"of {len(secs)} sections. Keep it for the parts it belongs to; vary it elsewhere.")
    # 3. one preset or rhythm everywhere
    allc = [c for s_ in secs for c in s_["cues"]]
    for k, label in ((1, "look"), (2, "rhythm")):
        cnt: dict = {}
        for c in allc:
            cnt[c[k]] = cnt.get(c[k], 0) + 1
        top = max(cnt.items(), key=lambda kv: kv[1]) if cnt else None
        if top and len(allc) >= 6 and top[1] / len(allc) > (0.6 if k == 1 else 0.75):
            found.append(f"{top[1]} of {len(allc)} cues use the {label} '{top[0]}'. A wider vocabulary reads less "
                         "like a template (references/show_patterns.md).")
    # 4. colour never changes
    if len(secs) >= 3 and len({frozenset(s_["colours"]) for s_ in secs}) == 1:
        found.append("Every section uses the same colours. A palette change is the cheapest way to mark a new part.")
    # 5. contrast: quiet vs full
    dens = [len(s_["targets"]) for s_ in secs]
    if len(secs) >= 3 and max(dens) and min(dens) / max(dens) > 0.8:
        found.append("Every section lights about the same number of prop families. Give the quiet parts fewer "
                     "props and save 'everything on' for the peaks.")
    if energy:
        lo = min(energy, key=energy.get)
        hi = max(energy, key=energy.get)
        if dens[hi] < dens[lo]:
            found.append(f"The loudest part ({name(hi)}) lights fewer prop families than the quietest ({name(lo)}).")
    # 6. pictures
    pics = [(i, p, r) for i, s_ in enumerate(secs) for p, r in s_["pictures"]]
    files: dict = {}
    keys: dict = {}
    for i, p, r in pics:
        files.setdefault(p, []).append(i)
        k = _recipe_key(r)
        if k:
            keys.setdefault(k, []).append(i)
    for p, idx in files.items():
        if len(idx) > 1:
            found.append(f"The picture {p} is used in {len(idx)} sections. Re-render it with a new motion, colours or "
                         "backdrop so a return feels like a development, not a repeat.")
    for k, idx in keys.items():
        if len(idx) > 1 and len({p for i, p, r in pics if _recipe_key(r) == k}) > 1:
            found.append(f"Pictures built from the same recipe {k[1:]} appear in {len(idx)} sections.")
    stock = [r for _, _, r in pics if r and r.get("tool") == "lor_motifs" and not r.get("colors", {}).get("_order")
             and len(r.get("colors", {})) <= 1]
    motif_pics = [r for _, _, r in pics if r and r.get("tool") == "lor_motifs"]
    if motif_pics and len(stock) == len(motif_pics):
        ideas.append("All the catalog pictures use their default colours. Recolour at least one to this song's "
                     "palette (--colors), or draw one picture just for this song.")
    if pics and all(r and not r.get("custom") for _, _, r in pics):
        ideas.append("Every picture comes from the ready-made catalog or scenes. A show feels like its own when at "
                     "least one picture is drawn for this song's story or a lyric (references/motif_catalog.md).")
    if not pics:
        ideas.append("No pictures on the tree or matrix. The tree is the strongest screen in the yard "
                     "(references/pixel_art.md).")
    # 7. accents and signature moves
    if plan.get("analysis") and energy:
        dur = secs[-1]["end"] - secs[0]["start"]
        n_acc = sum(1 for a in an.get("accents", []) if a["strength"] >= min(
            [x.get("min_strength", 0.9) for x in plan.get("accents", [])] or [9]))
        if plan.get("accents") and dur and n_acc / dur * 60 > 8:
            found.append(f"About {n_acc / dur * 60:.0f} accent flashes a minute. Raise min_strength so only the big "
                         "hits flash.")
    sig = sum(1 for s_ in plan.get("sections", []) for c in s_.get("cues", [])
              if c.get("rhythm") in ("wave", "spin") or c.get("ramp") or (isinstance(c.get("every"), str)
                                                                         and c["every"] in plan.get("marks", {})))
    if not sig and not plan.get("marks"):
        ideas.append("No signature moves (marks, wave, spin, ramp). One move that belongs to this song "
                     "(a shout, a whistle, a build) is what people remember.")
    # 8. against other shows in the playlist
    for other in args.against or []:
        op = Path(other)
        o = _plan_looks(json.loads(op.read_text(encoding="utf-8")), op.parent)
        mine = {c for s_ in secs for c in s_["cues"]}
        theirs = {c for s_ in o for c in s_["cues"]}
        shared = mine & theirs
        if mine and len(shared) / len(mine) > 0.4:
            found.append(f"{len(shared)} of {len(mine)} looks are the same as in {op.name}. Shows in one playlist "
                         "should each have their own character.")
        okeys = {_recipe_key(r) for s_ in o for _, r in s_["pictures"]} - {None}
        same = [k for k in keys if k in okeys]
        if same:
            found.append(f"Picture recipes also used in {op.name}: {', '.join(str(k[1:]) for k in same)}.")
    if found:
        print("Worth a look:")
        for f in found:
            print("  -", f)
    else:
        print("No repetition problems found.")
    if ideas:
        print("\nIdeas:")
        for f in ideas:
            print("  -", f)
    print("\nThese are prompts, not rules: if the director asked for it, keep it.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("targets")
    s.add_argument("base")
    s.set_defaults(fn=cmd_targets)
    s = sub.add_parser("draft")
    s.add_argument("base")
    s.add_argument("--analysis", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--style", default="classic", choices=sorted(PALETTES))
    s.add_argument("--palette", help="comma list of colours (overrides --style)")
    s.add_argument("--absolute", action="store_true", help="store the analysis path as absolute")
    s.set_defaults(fn=cmd_draft)
    s = sub.add_parser("compile")
    s.add_argument("plan")
    s.add_argument("--base", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_compile)
    s = sub.add_parser("variety", help="spot repetition: same looks, colours, pictures; compare with other shows")
    s.add_argument("plan")
    s.add_argument("--against", nargs="*", help="other plan.json files in the same playlist")
    s.set_defaults(fn=cmd_variety)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except BrokenPipeError:
        return 0
    except H.LorError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
