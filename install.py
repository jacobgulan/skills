#!/usr/bin/env python3
"""Install, preview or verify the frontend skills in this release.

Works offline with the Python 3.10+ standard library. Skill files are copied as
data and never executed.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUPS = ".frontend-skills-backups"
EXECUTABLES = {"impeccable/scripts/impeccable"}
USER_ROOTS = {
    "codex": (".agents", "skills"),
    "claude": (".claude", "skills"),
    "antigravity": (".gemini", "config", "skills"),
    "antigravity-cli": (".gemini", "antigravity-cli", "skills"),
}

# Keep these in step with .gitignore, or a clone will not match the manifest.
CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
CACHE_FILES = {".DS_Store", "Thumbs.db"}
CACHE_SUFFIXES = (".pyc", ".pyo")

SKILL_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
SHA256 = re.compile(r"[0-9a-f]{64}")
UNSAFE_PART = re.compile(
    r'[<>:"\\|?*\x00-\x1f]|[. ]$|^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', re.IGNORECASE
)
JUNCTION_TAG = 0xA0000003

RECOVERY = (
    "To recover a replaced skill, move its new folder out of the skills root, "
    "then move the backup folder of the same name into its place."
)


class InstallError(Exception):
    """A problem to explain to the user without a traceback."""


def is_link(path):
    """Detect symlinks and Windows junctions without following them."""
    try:
        info = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) == JUNCTION_TAG


def scan(folder):
    """Map each relative file path to its sha256, or to "link" or "special"."""
    found = {}

    def walk(directory, prefix):
        for entry in sorted(os.scandir(directory), key=lambda item: item.name):
            name = prefix + entry.name
            mode = os.lstat(entry.path).st_mode
            if is_link(entry.path):
                found[name] = "link"
            elif stat.S_ISDIR(mode):
                if entry.name not in CACHE_DIRS:
                    walk(entry.path, name + "/")
            elif entry.name in CACHE_FILES or entry.name.endswith(CACHE_SUFFIXES):
                continue
            elif stat.S_ISREG(mode):
                found[name] = hashlib.sha256(Path(entry.path).read_bytes()).hexdigest()
            else:
                found[name] = "special"

    walk(folder, "")
    return found


def differences(folder, expected):
    """List how a folder differs from its expected {relative path: sha256}."""
    actual = scan(folder)
    result = []
    for name in sorted(expected.keys() | actual.keys()):
        if name not in actual:
            result.append(f"missing {name}")
        elif actual[name] in ("link", "special"):
            result.append(f"not a regular file {name}")
        elif name not in expected:
            result.append(f"unexpected {name}")
        elif actual[name] != expected[name]:
            result.append(f"modified {name}")
    return result


def missing_exec_bits(folder, skill):
    if os.name != "posix":
        return []
    result = []
    for item in sorted(EXECUTABLES):
        owner, _, name = item.partition("/")
        path = folder / name
        if owner == skill and path.is_file() and not path.stat().st_mode & stat.S_IXUSR:
            result.append(f"not executable {name}")
    return result


def available(bundles):
    return bundles["full"] + bundles["practice"] + bundles["delegation"]


def validate_manifest(data):
    """Check manifest shape and paths, then return (bundles, files by skill)."""
    try:
        bundles, files = data["bundles"], data["files"]
        core, full = bundles["core"], bundles["full"]
        if set(bundles) != {"core", "full", "practice", "delegation"} or not all(
                isinstance(group, list) and group for group in bundles.values()):
            raise InstallError("Unexpected bundle schema.")
        full = available(bundles)
        names_ok = all(isinstance(n, str) and SKILL_NAME.fullmatch(n) for n in core + full)
        hashes_ok = all(isinstance(h, str) and SHA256.fullmatch(h) for h in files.values())
    except (KeyError, TypeError, AttributeError) as error:
        raise InstallError("manifest.json does not have the expected structure.") from error
    if not names_ok or not hashes_ok or not core:
        raise InstallError("manifest.json contains an invalid skill name or hash.")
    if len(set(full)) != len(full) or len(set(core)) != len(core) or not set(core) <= set(bundles["full"]):
        raise InstallError("manifest.json bundles repeat a skill or core is not part of full.")

    skills = {name: {} for name in full}
    seen = set()
    for path, digest in files.items():
        parts = path.split("/")
        unsafe = any(not part or UNSAFE_PART.search(part) for part in parts)
        if unsafe or len(parts) < 3 or parts[0] != "skills" or parts[1] not in skills:
            raise InstallError(f"manifest.json contains an unsafe or unknown path {path!r}.")
        if path.casefold() in seen:
            raise InstallError(f"manifest.json has paths that differ only by case, {path!r}.")
        seen.add(path.casefold())
        skills[parts[1]]["/".join(parts[2:])] = digest
    for name, expected in skills.items():
        if "SKILL.md" not in expected:
            raise InstallError(f"manifest.json does not list SKILL.md for {name}.")
    return bundles, skills


def load_manifest():
    path = ROOT / "manifest.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise InstallError(f"{path} is missing. Get a complete copy of the release.") from error
    except ValueError as error:
        raise InstallError(f"{path} is not valid JSON.") from error
    return validate_manifest(data)


def verify_source(selected):
    """Refuse a release copy that is incomplete, altered or contains links."""
    source = ROOT / "skills"
    problems = []
    for name, expected in selected.items():
        folder = source / name
        if is_link(source) or is_link(folder) or not folder.is_dir():
            problems.append(f"skills/{name} is missing or is a link")
        else:
            problems += [f"skills/{name} {item}" for item in differences(folder, expected)]
    if problems:
        raise InstallError(
            "This release copy does not match manifest.json. Get a fresh copy.\n  "
            + "\n  ".join(problems)
        )


def resolve_root(args):
    """Return the real skills root, refusing links in the part we manage."""
    if args.dest is not None:
        root = Path(args.dest).expanduser()
        managed = [root]
    else:
        parts = USER_ROOTS[args.host]
        base = Path.home()
        if args.project is not None:
            base = Path(args.project).expanduser()
            if not base.is_dir():
                raise InstallError(f"Project folder {base} does not exist.")
            parts = (".claude" if args.host == "claude" else ".agents", "skills")
        managed = []
        root = base.resolve()
        for part in parts:
            root = root / part
            managed.append(root)
    for path in managed:
        if is_link(path):
            raise InstallError(
                f"{path} is a symlink or junction. Pass the real skills folder with --dest."
            )
    root = root.resolve()
    if root == root.parent:
        raise InstallError("The skills root cannot be a filesystem root.")
    nearest = next(path for path in (root, *root.parents) if os.path.lexists(path))
    if not nearest.is_dir():
        raise InstallError(f"{nearest} exists and is not a folder.")
    return root


def contains(outer, inner):
    """Compare by file identity so case and mount aliases cannot hide overlap."""
    return outer.exists() and any(
        path.exists() and os.path.samefile(outer, path) for path in (inner, *inner.parents)
    )


def preflight(root, selected):
    """Return {skill: differences}, with None for a skill that is not installed."""
    problems = []
    if contains(ROOT, root):
        problems.append(f"{root} is inside this release folder")
    backups = root.parent / BACKUPS
    if is_link(backups) or (os.path.lexists(backups) and not backups.is_dir()):
        problems.append(f"{backups} is not a regular folder")
    state = {}
    for name, expected in selected.items():
        target = root / name
        if is_link(target):
            problems.append(f"{target} is a symlink or junction")
        elif not os.path.lexists(target):
            state[name] = None
        elif not target.is_dir():
            problems.append(f"{target} is not a folder")
        elif contains(target, ROOT):
            problems.append(f"{target} contains this release folder")
        else:
            state[name] = differences(target, expected) + missing_exec_bits(target, name)
    if problems:
        raise InstallError("The destination is not safe to use.\n  " + "\n  ".join(problems))
    return state


def require_same_filesystem(root):
    """Swaps and backups rename folders, which cannot cross filesystems."""
    if root.exists() and os.stat(root).st_dev != os.stat(root.parent).st_dev:
        raise InstallError(
            f"{root} is on a different filesystem from its parent folder, so skills cannot be "
            "swapped safely. Use --dest with a folder that is not a mount point."
        )


class InterviewFiles(dict):
    """Expected installed hashes plus the verified host-specific entry file."""

    def __init__(self, name, expected):
        super().__init__(expected)
        self.source = name
        data = (ROOT / "skills" / name / "SKILL.md").read_bytes()
        if hashlib.sha256(data).hexdigest() != expected["SKILL.md"]:
            raise InstallError(f"Changed interview routing source for {name}.")
        if name == "grill-me":
            # Leave the upstream name in the attribution.
            self.entry = data.replace(b"name: grill-me\n", b"name: design-interview\n", 1)
        else:
            self.entry = data.replace(b"grill-me", b"design-interview")
        self["SKILL.md"] = hashlib.sha256(self.entry).hexdigest()


def for_antigravity(selected):
    projected = {}
    for name, expected in selected.items():
        if name in {"grill-me", "frontend-design-orchestrator", "design-flow"}:
            expected = InterviewFiles(name, expected)
        projected["design-interview" if name == "grill-me" else name] = expected
    return projected


def stage_skill(name, expected, folder):
    """Copy one skill, checking the exact bytes written against the manifest."""
    for relative, digest in expected.items():
        if isinstance(expected, InterviewFiles) and relative == "SKILL.md":
            data = expected.entry
        else:
            source = expected.source if isinstance(expected, InterviewFiles) else name
            data = (ROOT / "skills" / source / relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise InstallError(f"skills/{name}/{relative} changed during installation.")
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if os.name == "posix" and f"{name}/{relative}" in EXECUTABLES:
            mode = path.stat().st_mode
            path.chmod(mode | stat.S_IXUSR | (mode & 0o044) >> 2)


def was_changed(folder, expected):
    """Treat links, other file types and unreadable content as changes."""
    try:
        return is_link(folder) or bool(differences(folder, expected))
    except OSError:
        return True


def roll_back(root, selected, names, stage, backup):
    """Undo from what is on disk, so an interrupt between steps is covered.

    Folders are checked after they leave the skills root. Return the ones to keep
    because someone else changed them, and the skills that could not be undone.
    """
    kept, failures = [], []
    for name in reversed(names):
        target = root / name
        original = backup / name if backup and os.path.lexists(backup / name) else None
        try:
            if not os.path.lexists(stage / name):
                if os.path.lexists(target):
                    os.rename(target, stage / name)
                    if was_changed(stage / name, selected[name]):
                        kept.append(stage / name)
            elif original and os.path.lexists(target):
                aside = stage / f"{name}.unexpected"
                os.rename(target, aside)
                kept.append(aside)
            if original:
                os.rename(original, target)
        except OSError as error:
            failures.append(f"{name} ({error})")
    return kept, failures


def remove_empty(folders):
    for folder in folders:
        try:
            folder.rmdir()
        except OSError:
            pass


def apply(root, selected, state):
    """Stage everything, then swap folders by rename. Return the backup folder."""
    names = [name for name in selected if state[name] is None or state[name]]
    replaced = [name for name in names if state[name]]
    created = []
    stage = backup = None
    staged = False
    try:
        for folder in reversed([root, *root.parents]):
            if not folder.exists():
                folder.mkdir()
                created.append(folder)
        stage = Path(tempfile.mkdtemp(prefix=".frontend-skills-stage-", dir=root.parent))
        for name in names:
            stage_skill(name, selected[name], stage / name)
        if replaced:
            backups = root.parent / BACKUPS
            if not backups.exists():
                backups.mkdir()
                created.append(backups)
            backup = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=backups))
        staged = True
        for name in names:
            target = root / name
            if name in replaced:
                os.rename(target, backup / name)
            if os.path.lexists(target):
                raise InstallError(f"{target} appeared during installation.")
            os.rename(stage / name, target)
    except BaseException as error:
        reason = str(error) or "interrupted"
        kept, failures = [], []
        if staged:
            kept, failures = roll_back(root, selected, names, stage, backup)
        if failures:
            raise InstallError(
                f"Installation failed ({reason}) and could not be fully undone.\n  "
                + "\n  ".join(failures)
                + f"\nNew and changed files are in {stage}."
                + (f"\nOriginal folders are in {backup}.\n{RECOVERY}" if backup else "")
            ) from error
        if kept:
            for name in names:
                if stage / name not in kept:
                    shutil.rmtree(stage / name, ignore_errors=True)
        elif stage:
            shutil.rmtree(stage, ignore_errors=True)
        remove_empty([backup] * bool(backup) + created[::-1])
        if kept:
            raise InstallError(
                f"Installation failed ({reason}) and the original folders were restored.\n"
                "Files changed during installation were kept for you to review in\n  "
                + "\n  ".join(str(path) for path in kept)
            ) from error
        if isinstance(error, (OSError, InstallError)):
            raise InstallError(
                f"Installation failed and the original folders were kept. {error}"
            ) from error
        raise
    shutil.rmtree(stage, ignore_errors=True)
    return backup


def report(label, name, details=()):
    print(f"  {label:<10} {name}")
    for item in details[:5]:
        print(f"             {item}")
    if len(details) > 5:
        print(f"             and {len(details) - 5} more")


def check(root, state):
    failed = False
    for name, details in state.items():
        failed = failed or details is None or bool(details)
        report("missing" if details is None else "different" if details else "ok", name, details or ())
    if failed:
        print("Verification failed. Run again without --check to install missing skills, "
              "or with --update to back up and replace different ones.")
        return 1
    print("All selected skills match this release.")
    return 0


def install(root, selected, state, args):
    conflicts = [name for name in state if state[name]]
    replace_label = "replace" if args.update else "conflict"
    for name, details in state.items():
        report("install" if details is None else replace_label if details else "unchanged",
               name, details or ())
    if conflicts and not args.update:
        print("Nothing was changed. Existing folders differ from this release. "
              "Use --update to back them up and replace them.")
        return 1
    if args.dry_run:
        print("Preview only. Nothing was changed.")
        if conflicts:
            print(f"Replaced folders would be backed up under {root.parent / BACKUPS}.")
        return 0
    if all(details == [] for details in state.values()):
        print("Already up to date.")
        return 0
    backup = apply(root, selected, state)
    print("Installation complete.")
    if backup:
        print(f"Replaced folders are in {backup}.\n{RECOVERY}")
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Install agent skills.", epilog=RECOVERY)
    parser.add_argument("--host", choices=[*USER_ROOTS, "all"], help="use the skills root of this host")
    parser.add_argument("--project", metavar="DIR", help="install into a project, not your user folder")
    parser.add_argument("--dest", metavar="DIR", help="exact skills root, instead of --host")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--bundle", choices=("core", "full", "practice", "delegation", "everything"), help="default is full (frontend)")
    selection.add_argument("--only", nargs="+", metavar="NAME", help="skills plus required companions")
    parser.add_argument("--list", action="store_true", help="list skills without installing")
    parser.add_argument("--pick", action="store_true", help="choose interactively and preview")
    parser.add_argument("--dry-run", action="store_true", help="preview without writing")
    parser.add_argument("--update", action="store_true", help="back up and replace different skills")
    parser.add_argument("--check", action="store_true", help="verify installed skills without writing")
    args = parser.parse_args(argv)
    if args.list or args.pick:
        if any((args.host, args.dest, args.project, args.bundle, args.only, args.check,
                args.dry_run, args.update)) or (args.list and args.pick):
            parser.error("use --list or --pick alone")
        return args
    if (args.host is None) == (args.dest is None):
        parser.error("choose either --host or --dest")
    if args.dest is not None and args.project is not None:
        parser.error("--project needs --host and cannot be used with --dest")
    if args.dest == "" or args.project == "":
        parser.error("folder arguments cannot be empty")
    if args.check and (args.dry_run or args.update):
        parser.error("--check cannot be combined with --dry-run or --update")
    return args


def catalog(bundles):
    print("Core includes the router, implementation, rendered review and scoring.")
    for index, name in enumerate(available(bundles), 1):
        label = next(k for k in ("core", "full", "practice", "delegation") if name in bundles[k])
        print(f"{index:2}  {name:<32} {label}")


def choose(args, bundles):
    catalog(bundles)
    hosts = ["all", *USER_ROOTS]
    print("  ".join(f"{i} {host}" for i, host in enumerate(hosts, 1)))
    host = input("Host number or name (all covers Codex, Claude Code and Antigravity): ").strip()
    if host in map(str, range(1, len(hosts) + 1)):
        host = hosts[int(host) - 1]
    if host not in hosts:
        raise InstallError("Unknown host. Nothing changed.")
    args.host = host
    choice = input("Bundle (full/core/practice/delegation/everything) or skill numbers separated by spaces: ").strip()
    if choice in bundles or choice == "everything":
        args.bundle = choice
    else:
        numbered = {str(i): name for i, name in enumerate(available(bundles), 1)}
        keys = choice.replace(",", " ").split()
        if not keys or any(key not in numbered for key in keys):
            raise InstallError("Choose a listed number or bundle. Nothing changed.")
        args.only = [numbered[key] for key in keys]
    args.dry_run = True


def selected_names(args, bundles):
    if args.bundle == "everything":
        return available(bundles)
    if not args.only:
        return bundles[args.bundle or "full"]
    needed = set(args.only)
    unknown = needed.difference(available(bundles))
    if unknown:
        raise InstallError("Unknown skills: " + ", ".join(sorted(unknown)) + ". See --list.")
    if "design-flow" in needed:
        needed.update(("grill-me", "design-brief", "information-architecture",
                       "design-tokens", "brief-to-tasks", "impeccable", "design-review"))
    # Keep cross-folder routing and verification references resolvable.
    if needed.intersection(bundles["core"]):
        needed.update(bundles["core"])
    if "grill-me" in needed:
        needed.add("grilling")
    return [name for name in available(bundles) if name in needed]


def destinations(args, selected):
    plans = []
    if args.host and args.project is None:
        used = {"codex", "claude"} if args.host == "all" else {args.host}
        alternatives = {k: v for k, v in USER_ROOTS.items() if k not in used and k != "claude"}
        alternatives["legacy"] = (".codex", "skills")
        if args.host != "claude":
            for parts in alternatives.values():
                folder = Path.home().joinpath(*parts)
                duplicates = [name for name in selected if (folder / name / "SKILL.md").is_file()]
                if duplicates:
                    print(f"Warning. Other copies in {folder} may affect discovery: " + ", ".join(duplicates))
    for host in (["codex", "claude"] if args.host == "all" else [args.host]):
        root = resolve_root(argparse.Namespace(**{**vars(args), "host": host}))
        use_alias = args.host in {"all", "antigravity", "antigravity-cli"} and host != "claude"
        target = for_antigravity(selected) if use_alias else selected
        if "design-interview" in target or "grill-me" in target:
            other = "grill-me" if use_alias else "design-interview"
            if os.path.lexists(root / other):
                raise InstallError(f"Conflicting interview folder at {root / other}. "
                                   "Back it up outside the skills directory before switching names.")
        state = preflight(root, target)
        if not args.check and any(details != [] for details in state.values()):
            require_same_filesystem(root)
        plans.append((root, target, state))
    return plans


def execute_plans(args, plans):
    blocked = not args.update and any(any(state.values()) for _, _, state in plans)
    status = 0
    for root, selected, state in plans:
        print(f"Skills root {root}")
        if args.check:
            status |= check(root, state)
        elif blocked and not any(state.values()):
            print("Skipped because another destination has conflicts.")
            status = 1
        else:
            status |= install(root, selected, state, args)
    return status


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    if argv is None and len(sys.argv) == 1 and sys.stdin.isatty():
        argv = ["--pick"]
    args = parse_args(argv)
    try:
        bundles, skills = load_manifest()
        if args.list:
            catalog(bundles)
            return 0
        if args.pick:
            choose(args, bundles)
        selected = {name: skills[name] for name in selected_names(args, bundles)}
        if "smart-delegate-dynamic" in selected:
            print("Delegation requires Linux or WSL and authenticated provider CLIs. "
                  "Invoking it may send project material to providers. Install inside Linux.")
        if not args.check or args.host in {"all", "antigravity", "antigravity-cli"}:
            verify_source(selected)
        plans = destinations(args, selected)
        status = execute_plans(args, plans)
        if args.pick and not status:
            if input("Install these skills? [y/N] ").strip().lower() not in ("y", "yes"):
                print("Cancelled. Nothing changed.")
                return 0
            args.dry_run = False
            return execute_plans(args, destinations(args, selected))
        return status
    except EOFError:
        print("Cancelled. Nothing changed.", file=sys.stderr)
        return 1
    except (InstallError, OSError) as error:
        print(f"Error. {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
