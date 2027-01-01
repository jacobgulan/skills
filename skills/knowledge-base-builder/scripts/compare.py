#!/usr/bin/env python3
# /// script
# requires-python = ">=3.8"
# dependencies = []
# ///
"""Compare the installed copies of the owner's skills, and each project's copy
of the check script, with the source folder. It only reads; it never copies.

    python3 compare.py --source ~/skills-src \
        --copies ~/.claude/skills ~/.agents/skills \
        --projects ~/work/shop ~/work/site

When neither `--copies` nor `--projects` is given, the folders are read from
`<source>/copies.json`:

    {"copies": ["~/.claude/skills"], "projects": ["~/work/shop"]}

For each project it also runs the source's check and prints the count of
errors and warnings and what the check says about acceptance runs. That is
for reading; it does not change the exit status.

Exit status: 0 when every copy matches, 1 when one differs or is missing.
A difference that is only line endings counts as a match.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SKIP = {"__pycache__", ".git", ".DS_Store"}
SCRIPT = Path("knowledge-base-builder") / "scripts" / "kb.py"
PAGE_SCRIPT = "kb_page.py"  # beside kb.py, in the skill and in a project that has the page for people


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def tree(folder: Path) -> dict[str, str]:
    """Every file under the folder, by relative path, with its hash."""
    out = {}
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if SKIP & set(relative.parts) or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            out[relative.as_posix()] = "a link " + path.as_posix()  # a link is not a copy
            continue
        if not path.is_file():
            continue
        try:
            out[relative.as_posix()] = digest(path)
        except OSError:
            out[relative.as_posix()] = "unreadable " + path.as_posix()  # never equal to the other side
    return out


def differences(source: Path, copy: Path) -> list[str]:
    ours, theirs = tree(source), tree(copy)
    def odd(word: str) -> list[str]:
        return [name for name in sorted(set(ours) | set(theirs))
                if ours.get(name, "").startswith(word) or theirs.get(name, "").startswith(word)]
    linked = odd("a link ")
    unreadable = odd("unreadable ") + linked
    out = [f"could not be read: {name}" for name in odd("unreadable ")] + [f"a link, not a copy: {name}" for name in linked]
    out += [f"changed: {name}" for name in ours if name in theirs and ours[name] != theirs[name] and name not in unreadable]
    out += [f"not in the copy: {name}" for name in ours if name not in theirs]
    out += [f"only in the copy: {name}" for name in theirs if name not in ours]
    return out


def version(path: Path) -> str:
    found = re.search(r'(?m)^__version__\s*=\s*"([^"]+)"', path.read_text(encoding="utf-8", errors="replace"))
    return found.group(1) if found else "unknown"


def page_script(master: Path, copy: Path) -> str:
    """How a project's page script compares with the source, or "" when it is the same or the source has none."""
    ours, theirs = master.with_name(PAGE_SCRIPT), copy.with_name(PAGE_SCRIPT)
    if not ours.is_file():
        return ""
    if not theirs.is_file():
        return f"{PAGE_SCRIPT}: not there, so the project has no page for people"
    if not (os.access(ours, os.R_OK) and os.access(theirs, os.R_OK)):
        return f"{PAGE_SCRIPT}: could not be read"
    return "" if digest(ours) == digest(theirs) else f"{PAGE_SCRIPT}: DIFFERS (version {version(theirs)}; the source is {version(ours)})"


def state(master: Path, project: Path) -> list[str]:
    """What the source's check says about a project: its counts, and any line about acceptance runs."""
    try:
        done = subprocess.run([sys.executable, str(master), "check", "--root", str(project), "--skip-ancestors"],
                              capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return ["check: could not be run"]
    lines = done.stdout.splitlines()
    counts = [line.strip() for line in lines if re.match(r"\d+ error\(s\), \d+ warning\(s\)", line.strip())]
    if not counts:
        return ["check: gave no result"]
    return [f"check, by the source's script: {counts[-1]}"] + [line.strip() for line in lines if "acceptance" in line and line.startswith("  ")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, help="the folder that holds one folder per skill")
    parser.add_argument("--copies", nargs="*", default=[], help="tool folders that hold installed skills")
    parser.add_argument("--projects", nargs="*", default=[], help="project folders that hold tools/kb.py")
    parser.add_argument("--script", default="tools/kb.py", help="where a project keeps the check script")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError, OSError):
            pass
    args = parser.parse_args(argv)

    source = Path(args.source).expanduser()
    if not source.is_dir():
        print(f"{source}: not a folder")
        return 2
    copies, projects = list(args.copies), list(args.projects)
    listing = source / "copies.json"
    if not copies and not projects and listing.is_file():
        try:
            data = json.loads(listing.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        lists = [data.get(key, []) for key in ("copies", "projects")] if isinstance(data, dict) else [None]
        if not all(isinstance(group, list) and all(isinstance(item, str) for item in group) for group in lists):
            print(f'{listing}: must be {{"copies": [folders], "projects": [folders]}}; fix it or pass the folders on the command line')
            return 2
        copies, projects = lists
    if not copies and not projects:
        print("Nothing to compare: pass --copies or --projects, or list them in copies.json.")
        return 2

    skills = sorted(p.parent for p in source.glob("*/SKILL.md"))
    if copies and not skills:
        print(f"{source}: holds no skill (no <name>/SKILL.md); --source is the folder that holds one folder per skill")
        return 2
    differing = 0
    for folder in (Path(c).expanduser() for c in copies):
        print(f"{folder}")
        for skill in skills:
            copy = folder / skill.name
            if copy.is_symlink():
                differing += 1
                print(f"  {skill.name}: A LINK, not a copy")
                continue
            if not copy.is_dir():
                differing += 1
                print(f"  {skill.name}: MISSING")
                continue
            found = differences(skill, copy)
            if not found:
                print(f"  {skill.name}: same")
                continue
            differing += 1
            print(f"  {skill.name}: DIFFERS")
            for line in found[:8]:
                print(f"    {line}")
            if len(found) > 8:
                print(f"    and {len(found) - 8} more")

    master = source / SCRIPT
    for project in (Path(p).expanduser() for p in projects):
        copy = project / args.script
        if not master.is_file():
            print(f"{project}: no {SCRIPT.as_posix()} in the source to compare with")
            differing += 1
        elif copy.is_symlink():
            print(f"{project}: {args.script} is A LINK, not a copy")
            differing += 1
        elif not copy.is_file():
            print(f"{project}: {args.script} MISSING")
            differing += 1
        elif not (os.access(copy, os.R_OK) and os.access(master, os.R_OK)):
            print(f"{project}: {args.script} could not be read")
            differing += 1
        elif digest(copy) == digest(master):
            print(f"{project}: {args.script} same ({version(copy)})")
        else:
            differing += 1
            theirs, ours = version(copy), version(master)
            note = f"version {theirs}; the source is {ours}" if theirs != ours else f"version {ours} like the source, but edited"
            print(f"{project}: {args.script} DIFFERS ({note})")
        if master.is_file() and project.is_dir():
            said = page_script(master, copy)
            if said:
                differing += "DIFFERS" in said
                print(f"    {said}")
            for line in state(master, project):
                print(f"    {line}")

    if differing == 1:
        print("1 copy differs or is missing.")
    else:
        print(f"{differing} copies differ or are missing." if differing else "Every copy matches the source.")
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main())
