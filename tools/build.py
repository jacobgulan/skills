#!/usr/bin/env python3
"""Regenerate manifest.json from skills/, or verify it with --check."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

import install  # noqa: E402

CORE = ["frontend-design-orchestrator", "impeccable", "design-review", "ui-ux-scorecard"]
FULL = CORE + [
    "design-brief",
    "design-flow",
    "design-tokens",
    "information-architecture",
    "brief-to-tasks",
    "designer-frontend-design",
    "grill-me",
    "grilling",
    "ui-ux-pro-max",
]


PRACTICE = ["context-discipline", "knowledge-base-builder", "arjancodes-python"]
DELEGATION = ["smart-delegate-dynamic"]
ALL = FULL + PRACTICE + DELEGATION

def newline_problem(path):
    """Explain bytes that a checkout under .gitattributes would change."""
    data = path.read_bytes()
    if path.suffix.lower() == ".cmd":
        if data.count(b"\n") != data.count(b"\r\n"):
            return "must use CRLF line endings"
    elif b"\r\n" in data and b"\0" not in data:
        return "must use LF line endings"
    return None


def build_manifest():
    source = ROOT / "skills"
    if install.is_link(source) or not source.is_dir():
        raise install.InstallError("skills/ is missing or is a link.")
    problems = []
    present = {
        path.name for path in source.iterdir()
        if path.name not in install.CACHE_DIRS | install.CACHE_FILES
    }
    problems += [f"skills/{name} is missing" for name in sorted(set(ALL) - present)]
    problems += [f"skills/{name} is not in a bundle" for name in sorted(present - set(ALL))]
    files = {}
    for name in sorted(present & set(ALL)):
        folder = source / name
        if install.is_link(folder) or not folder.is_dir():
            problems.append(f"skills/{name} is not a regular folder")
            continue
        for relative, digest in install.scan(folder).items():
            path = f"skills/{name}/{relative}"
            if digest in ("link", "special"):
                problems.append(f"{path} is not a regular file")
                continue
            problem = newline_problem(ROOT / path)
            if problem:
                problems.append(f"{path} {problem}")
            files[path] = digest
    if problems:
        raise install.InstallError("skills/ is not ready.\n  " + "\n  ".join(problems))
    data = {"bundles": {"core": CORE, "full": FULL, "practice": PRACTICE, "delegation": DELEGATION}, "files": dict(sorted(files.items()))}
    install.validate_manifest(data)
    return (json.dumps(data, indent=2) + "\n").encode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()
    manifest = ROOT / "manifest.json"
    try:
        expected = build_manifest()
        if args.check:
            if not manifest.is_file() or manifest.read_bytes() != expected:
                raise install.InstallError("manifest.json is out of date. Run tools/build.py.")
            print("manifest.json is current.")
        else:
            manifest.write_bytes(expected)
            print("Wrote manifest.json.")
    except (install.InstallError, OSError) as error:
        print(f"Error. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
