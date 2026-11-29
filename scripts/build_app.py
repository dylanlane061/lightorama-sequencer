#!/usr/bin/env python3
"""build_app.py: make the standalone Papa Russ app from the viewer template.

The viewer template is also the app: with no show embedded it opens on a start screen
and reads .loredit / .lorprev files right in the browser. This copies it with the
title filled in, the release history built in (the version button's What's new) and the
job list (jobs.json, which the skill's SKILL.md and jobs/ guides follow too).

The release history comes from release-notes/index.json (version, date, headline) and
release-notes/<version>.md (the text). It is written to assets/changelog.json (shipped with
the skill, so previews have it too) and docs/changelog.json (the website's What's new page).

    python build_app.py                    # writes docs/app/index.html and both changelog.json files
    python build_app.py --out papa-russ.html
    python build_app.py --check            # exit 1 if anything generated is out of date
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "assets" / "viewer_template.html"
HOSTED = ROOT / "docs" / "app" / "index.html"
NOTES = ROOT / "release-notes"
SKILL_LOG = ROOT / "assets" / "changelog.json"
SITE_LOG = ROOT / "docs" / "changelog.json"
JOBS = ROOT / "jobs.json"


def changelog() -> list:
    """Every release, newest first: {version, date, headline, summary, body}."""
    index = NOTES / "index.json"
    if not index.exists():                      # an installed skill has no release-notes/: use the shipped copy
        return json.loads(SKILL_LOG.read_text(encoding="utf-8")) if SKILL_LOG.exists() else []
    out = []
    for rel in json.loads(index.read_text(encoding="utf-8")):
        md = (NOTES / f"{rel['version']}.md").read_text(encoding="utf-8").strip()
        first, _, rest = md.partition("\n")
        summary = "" if first.startswith("#") else first.strip()
        out.append({**rel, "summary": summary, "body": (rest if summary else md).strip()})
    return out


def log_json() -> str:
    return json.dumps(changelog(), indent=1, ensure_ascii=False) + "\n"


def fill_release(html: str) -> str:
    """Put the release history (newest first, so also the current version) into a page built from the template."""
    html = fill_jobs(html)
    log = changelog()
    data = json.dumps(log, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return html.replace("/*__CHANGELOG__*/[]", data, 1)


def jobs_problems(html: str | None = None) -> list[str]:
    """Every job in jobs.json needs its guide, and (unless the app has its own form) an app message."""
    html = html if html is not None else TEMPLATE.read_text(encoding="utf-8")
    data = json.loads(JOBS.read_text(encoding="utf-8"))
    groups = {g["id"] for g in data["groups"]}
    a = html.find("const JOB_MSG = {")
    msgs = html[a:html.find("// end JOB_MSG", a)] if a >= 0 else ""
    out = []
    for j in data["jobs"]:
        if not (ROOT / j["doc"]).exists():
            out.append(f"{j['id']}: no guide at {j['doc']}")
        if j["group"] not in groups:
            out.append(f"{j['id']}: unknown group {j['group']!r}")
        if j.get("form") != "setup" and f'"{j["id"]}":' not in msgs:
            out.append(f"{j['id']}: no message in the app's JOB_MSG")
        for st in j.get("steps", []):
            if not st.get("id") or not st.get("label"):
                out.append(f"{j['id']}: a step without an id or label")
    return out


def fill_jobs(html: str) -> str:
    """Put jobs.json into a page built from the template (the app's More jobs and its messages)."""
    if not JOBS.exists():
        return html
    jobs = json.dumps(json.loads(JOBS.read_text(encoding="utf-8")), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return html.replace("/*__JOBS__*/null", jobs, 1)


def render() -> str:
    html = fill_jobs(TEMPLATE.read_text(encoding="utf-8"))
    html = html.replace("<title>__TITLE__ · Papa Russ Light Co.</title>", "<title>Papa Russ Light Co.</title>", 1)
    return fill_release(html.replace("__TITLE__", "Papa Russ Light Co."))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=HOSTED)
    p.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    probs = jobs_problems()
    if probs:
        print("jobs.json: " + "; ".join(probs))
        return 1
    if a.check:
        if not HOSTED.exists():
            print("no docs/app/index.html here (the release zip leaves docs out): nothing to check")
            return 0
        stale = [str(f.relative_to(ROOT)) for f, want in ((HOSTED, render()), (SKILL_LOG, log_json()), (SITE_LOG, log_json()))
                 if not f.exists() or f.read_text(encoding="utf-8") != want]
        if stale:
            print(f"{', '.join(stale)} out of date: run python scripts/build_app.py")
            return 1
        print("docs/app/index.html matches the viewer template")
        return 0
    if (NOTES / "index.json").exists():
        for f in (SKILL_LOG, SITE_LOG):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(log_json(), encoding="utf-8")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(render(), encoding="utf-8")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
