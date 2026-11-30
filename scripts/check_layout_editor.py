#!/usr/bin/env python3
"""check_layout_editor.py: drive the app's layout editor in a real browser and check the
.lorprev it would hand to S6.

It loads a layout into the app (your own .lorprev / .loredit, or a synthetic house), moves a
prop, adds one prop of every kind the Add bar offers, makes copies, deletes one, then exports
and checks the file the way S6 wrote the layouts it has accepted: a UTF-8 BOM, CRLF line
endings, ' />' self-closing tags, every id and name used once, group members that exist, a
line's Parm1 equal to its segment count, and no two props sharing a controller channel.
Nothing is written next to your files; pass --out to keep the exported layout.

    python check_layout_editor.py                       # synthetic house
    python check_layout_editor.py "My house.lorprev" --out edited.lorprev

Needs playwright (like snapshots). Exit status 1 when a check fails.
"""
import argparse
import functools
import http.server
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

ACTIONS = r"""
async ([text, name]) => {
  await setHouseLayout(new File([text], name)); await openLayoutEditor();
  const T = LayoutEditor._test, before = T.items();
  const big = before.find(i => i.nodes > 1) || before[0];
  if (big) T.move(big.id, 0.05, -0.02);
  T.create({ type: 'line', pixels: true, n: 40, geo: { pts: [[-0.5, 0.9], [-0.1, 0.95], [0.2, 0.9]] } });
  T.create({ type: 'line', pixels: false, n: 30, geo: { pts: [[-0.5, 0.8], [0.0, 0.8]] } });
  T.create({ type: 'arch', pixels: true, n: 30, geo: { box: { ox: 0.6, oy: 0.7, sx: 0.1, sy: 0.08, r: 0 } } });
  T.create({ type: 'arch', pixels: false, n: 30, geo: { box: { ox: 0.3, oy: 0.7, sx: 0.1, sy: 0.08, r: 0.2 } } });
  T.create({ type: 'tree', pixels: true, strings: 8, perString: 40, geo: { box: { ox: -0.8, oy: 0.5, sx: 0.07, sy: 0.25, r: 0 } } });
  T.create({ type: 'window', pixels: true, n: 60, geo: { box: { ox: 0.0, oy: 0.6, sx: 0.05, sy: 0.08, r: 0 } } });
  T.create({ type: 'window', pixels: false, n: 40, geo: { box: { ox: 0.15, oy: 0.6, sx: 0.05, sy: 0.08, r: 0 } } });
  T.create({ type: 'light', pixels: true, geo: { pts: [[0.85, 0.85]] } });
  T.create({ type: 'light', pixels: false, geo: { pts: [[0.9, 0.85]] } });
  const arch = T.items().find(i => /^Arch/.test(i.name));
  await new Promise(r => setTimeout(r, 50));
  T.copies(arch.id, 2);
  const doomed = T.items().find(i => i.name === 'Light 2'); T.del(doomed.id);
  T.undo(); T.del(doomed.id);
  const two = before.filter(i => i.nodes > 1).slice(0, 2).map(i => i.id);     // "From another layout": two props of the original, as one group
  const imported = await T.importFrom(text, two, true);
  await T.save();
  return { before: before.length, after: T.items().length, imported, importedN: two.length, text: await T.text(false), errors: window.__errs || [] };
}
"""


def serve(directory):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(directory))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def original_props(src: Path) -> dict:
    root = etree.parse(str(src), etree.XMLParser(huge_tree=True)).getroot()
    if root.tag == "sequence":
        root = root.find("PreviewClass")
    return {pc.get("id"): pc for pc in root.findall("PropClass")}


def same_except_place(a, b) -> bool:
    """True when two PropClass elements match in everything but where the shape sits."""
    if dict(a.attrib) != dict(b.attrib):
        return False
    sa, sb = a.find("shape"), b.find("shape")
    if (sa is None) != (sb is None):
        return False
    if sa is not None:
        keep = lambda el: {k: v for k, v in el.attrib.items() if k not in ("OffsetX", "OffsetY", "ScaleX", "ScaleY", "Radians")}
        if keep(sa) != keep(sb) or len(sa.findall("point")) != len(sb.findall("point")):
            return False
    strip = lambda el: [etree.tostring(c) for c in el if c.tag != "shape"]
    return [x.replace(b" ", b"") for x in strip(a)] == [x.replace(b" ", b"") for x in strip(b)]


def problems_in(text: str, before: int, after: int, orig: dict, imported: int = 0) -> list:
    out = []
    raw = text.encode("utf-8")
    if not text.startswith("﻿"):
        out.append("no UTF-8 BOM")
    if "\n" in text.replace("\r\n", ""):
        out.append("a line ends in LF, not CRLF")
    if "/>" in text.replace(" />", ""):
        out.append("a self-closing tag without the space S6 writes (' />')")
    root = etree.fromstring(raw)
    if root.tag != "PreviewClass":
        return out + [f"root is {root.tag}, not PreviewClass"]
    ids, names, chans = {}, {}, {}
    for el in root.iter("PropClass", "PropGroup", "MotionRowDefault"):
        i = el.get("id")
        if i in ids:
            out.append(f"id used twice: {i}")
        ids[i] = el
    for el in list(root.findall("PropClass")) + list(root.findall("PropGroup")):
        n = (el.get("Name") or "").lower()
        if n in names:
            out.append(f"name used twice: {el.get('Name')}")
        names[n] = el
    for g in root.findall("PropGroup"):
        for m in g.findall("member"):
            if m.get("id") not in ids:
                out.append(f"group {g.get('Name')} lists a missing member")
    moved = 0
    for pc in root.findall("PropClass"):
        o = orig.get(pc.get("id"))
        if o is not None:                                   # a prop S6 wrote: only where it sits may change
            if not same_except_place(o, pc):
                out.append(f"{pc.get('Name')}: changed beyond its position")
            moved += etree.tostring(o.find("shape")) != etree.tostring(pc.find("shape")) if o.find("shape") is not None else 0
    if moved > 1:
        out.append(f"{moved} existing props moved; only one was")
    for pc in root.findall("PropClass"):
        sh = pc.find("shape")
        if sh is None or pc.get("id") in orig:
            continue
        shape_sig = lambda e: (e.find("shape").get("ShapeName"), e.get("Parm1"), len(e.find("shape").findall("point")))
        if any(o.find("shape") is not None and shape_sig(o) == shape_sig(pc) for o in orig.values()):
            continue                                        # the same shape as one S6 wrote (a prop brought in from another layout)
        pts, shape = sh.findall("point"), sh.get("ShapeName")
        want = {"Lines-Connected": len(pts) - 1, "Lines-Closed Shape": len(pts), "Lines-Unconnected": len(pts) // 2, "Bulbs": len(pts)}.get(shape)
        if want is not None and pc.get("Parm1") != str(want):
            out.append(f"{pc.get('Name')}: Parm1 {pc.get('Parm1')} but {len(pts)} points ({shape})")
        for b in (pc.get("ChannelGrid") or "").split(";"):
            f = b.split(",")
            if len(f) < 4 or not f[2].isdigit() or not f[3].isdigit():
                continue
            for c in range(int(f[2]), int(f[3]) + 1):
                key = (pc.get("DeviceType"), f[1].upper(), c)
                if key in chans and chans[key] != pc.get("Name"):
                    out.append(f"{pc.get('Name')} and {chans[key]} share unit {f[1]} channel {c}")
                    break
                chans[key] = pc.get("Name")
    if after != before + 9 + 2 - 1 + imported:
        out.append(f"expected {before + 10 + imported} props after the edits, found {after}")
    sys.path.insert(0, str(HERE))
    import lor_layout
    with tempfile.NamedTemporaryFile("wb", suffix=".lorprev", delete=False) as fh:
        fh.write(raw)
    try:
        lay = lor_layout.build_layout(lor_layout.load_preview(Path(fh.name)))
        if len(lay["props"]) != after:
            out.append(f"lor_layout.py reads {len(lay['props'])} props, the editor wrote {after}")
    except Exception as exc:  # noqa: BLE001
        out.append(f"lor_layout.py can't read it: {exc}")
    return out[:20]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("layout", nargs="?", help=".lorprev or .loredit (default: a synthetic house)")
    ap.add_argument("--out", help="keep the exported layout here")
    ap.add_argument("--chrome", help="path to a Chrome or Edge to use instead of Playwright's browser")
    a = ap.parse_args(argv)
    from playwright.sync_api import sync_playwright
    work = Path(tempfile.mkdtemp(prefix="lor_editor_"))
    if a.layout:
        src = Path(a.layout)
    else:
        src = work / "house.loredit"
        subprocess.run([sys.executable, str(HERE / "make_test_fixture.py"), str(src), "--house"], check=True, capture_output=True)
    subprocess.run([sys.executable, str(HERE / "build_app.py"), "--out", str(work / "index.html")], check=True, capture_output=True)
    srv = serve(work)
    try:
        with sync_playwright() as pw:
            sys.path.insert(0, str(HERE))
            import lor_show                      # the same browser search as snapshots: Playwright's, then Chrome or Edge
            browser = lor_show._launch(pw, a.chrome)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html")
            page.wait_for_timeout(800)
            res = page.evaluate(ACTIONS, [src.read_text(encoding="utf-8-sig"), src.stem + ".lorprev"])
            browser.close()
    finally:
        srv.shutdown()
    probs = [f"page error: {e}" for e in errs] + problems_in(res["text"], res["before"], res["after"], original_props(src), res["importedN"] if res["imported"] == "ok" else 0)
    if a.out:
        Path(a.out).write_bytes(res["text"].encode("utf-8"))
    if probs:
        print("PROBLEMS:\n  " + "\n  ".join(probs))
        return 1
    if res["imported"] != "ok":
        print(f"PROBLEMS:\n  From another layout didn't open its picker ({res['imported']})")
        return 1
    print(f"OK: {res['before']} props -> {res['after']} after moving one, adding 9, copying 2, deleting 1 and bringing in {res['importedN']} from another layout; the export reads like S6's own files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
