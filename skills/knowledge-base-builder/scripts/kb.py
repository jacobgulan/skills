#!/usr/bin/env python3
# /// script
# requires-python = ">=3.8"
# dependencies = []
# ///
"""Check a project's knowledge base against the knowledge-base-builder standard.

Standard library only; Python 3.8 or later. Copy this file into each project
(for example to `tools/kb.py`) so every tool and every machine can run it.
`python3 tools/kb.py --help` lists the commands. Where `python3` is not found,
`python`, `py -3` and `uv run` run the same thing.

The script never moves, splits or deletes a page. It reports; a person or an
agent decides.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote

__version__ = "1.9.0"

DEFAULTS = {
    "entry_file": "AGENTS.md",
    "kb_dir": None,  # "docs" unless only "kb/index.md" exists
    "plans_dir": "plans",
    "rule_prefixes": ["R"],
    "caps": {"entry_file": 8000, "index": 4000, "page": 12000, "backlog": 8000},
    "thresholds": {
        "index_entries": 12,
        "new_folder_pages": 4,
        "dissolve_below": 3,
        "stale_plan_days": 30,
        "review_days": 120,
    },
    "exclude": [],
    "generated": {},
    "id_scan": [],
}

KIND_DIRS = ("decisions", "sources", "generated", "log")
OTHER_TOOLS = {".github/copilot-instructions.md": "GitHub Copilot", ".cursorrules": "Cursor", ".windsurfrules": "Windsurf"}
POINTER = "Read AGENTS.md and follow it."  # all that another tool's own file should say
OUTDATED_IN_FULL = 10  # more warnings than this about pages older than what they track are printed as a list
SETUP_PLANS = ("onboarding.md", "kb-onboarding.md")
ITEM_FOLDERS = ("to-ask", "backlog", "friction")  # under plans/: one small file per item, so that parallel branches do not clash
RULE_NAME = r"(?:\d+|[0-9]*[a-z][a-z0-9]*(?:-[a-z0-9]+)+)(?![\w\-])"  # after the prefix: a number, or two words and more
UNRULED_CORRECTIONS = 3  # mistakes noted, with no rule defined, before the check speaks up
HOOK_ITEMS, HOOK_WIDTH = 5, 300  # what a session-start hook prints: items of each kind, characters of each
TOOL_SETTINGS = (".mcp.json", ".codex/config.toml", ".agents/mcp_config.json")  # where a project sets up tools for its agents
KEYS = {  # what a password or key looks like, for the kinds that can be told from their shape alone
    "an AWS access key": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "a GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{60,})",
    "a GitLab token": r"\bglpat-[\w-]{20,}",
    "a Slack token": r"\bxox[abeprs]-[\w-]{20,}",
    "a Stripe key": r"\b[rs]k_live_[A-Za-z0-9]{16,}",
    "a Google key": r"\bAIza[\w-]{35}(?![\w-])",
    "an AI provider's key": r"\bsk-(?:ant-|proj-)[\w-]{24,}",
    "an npm token": r"\bnpm_[A-Za-z0-9]{36}\b",
    "a private key": r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----\s+[A-Za-z0-9+/=]{20}",
}
CLASH_RE = re.compile(r"(?ms)^<{7} [^\n]*\n.*?^={7}\r?\n.*?^>{7} ")  # what git leaves where two branches changed the same lines
TOOL_COMMENT_RE = re.compile(r"(?i)^(?:prettier|markdownlint|textlint|vale|cspell|spell-?check|toc|doctoc|eslint|lint)\b|^/?[\w:-]+$|^\W*$")  # a comment for another program
AUTHORITIES = ("owner", "code", "practice", "sources")
SKIP_WALK = {
    ".git", "node_modules", ".venv", "venv", "dist", "build", "target",
    "vendor", "__pycache__", ".next", ".cache",
}
NOT_CHECKED = (
    "Not checked by this script: whether a sentence is still true, whether two "
    "pages disagree in meaning, whether a command works, whether the `#anchor` "
    "in a link exists, links written as HTML, whether everything the owner "
    "decided was written down, and whether an agent obeys a red line. The "
    "acceptance cases and review cover those."
)

LINK_RE = re.compile(r"!?\[([^\]]*)\]\(\s*(?:<([^>\n]+)>|([^)\s]+))(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF_RE = re.compile(
    r"(?m)^ {0,3}\[(?!\^)([^\]\n]+)\]:[ \t]*(?:<([^>\n]+)>|(\S+))"
    r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^)\n]*\)))?[ \t]*$")
REF_USE_RE = re.compile(r"(?<!\!)\[([^\]\n]+)\]\[([^\]\n]*)\]")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
ENTRY_RE = re.compile(r"^\s*[-*+]\s+")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")
PATH_TOKEN_RE = re.compile(r"^[\w.\-/]+$")
DATE_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-")
OWNER_RECORD_RE = re.compile(r"(?i)^\d{4}-\d{2}-\d{2}-owners?\b")
PROVISIONAL_RE = re.compile(r"(?i)^\W*(?:status:\W*)?provisional\W*(?:[:.]|$)|\b(?:this|the) (?:whole |entire )?file is provisional\b")
ITEM_RE = re.compile(r"^ {0,3}(?:[-*+]|\d+[.)])(?:\s+|$)")
BREAK_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")


# ---------------------------------------------------------------- reporting

class Outdated(NamedTuple):
    """A page that is older than something it tracks, with the warning that says so."""
    page: str
    item: str
    owners: bool
    warning: str


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.unrecorded: list[str] = []  # the warnings about set-up left open and the owner's words
        self.questions: list[str] = []  # waiting for a person's answer; shown, never counted as a fault
        self.outdated: list[Outdated] = []  # the warnings about a page older than what it tracks, once more in parts

    def error(self, where: object, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: object, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")

    def warn_outdated(self, page: str, item: str, owners: bool, msg: str) -> None:
        self.warn(page, msg)
        self.outdated.append(Outdated(page, item, owners, self.warnings[-1]))

    def warning_lines(self) -> list[str]:
        """The warnings as printed. In a busy repository hundreds of pages can be older
        than the code they follow, and the same advice after each buries the rest: then
        the advice stands once, above one line for each page."""
        if len(self.outdated) <= OUTDATED_IN_FULL:
            return self.warnings
        in_full = {entry.warning for entry in self.outdated}
        lines = [warning for warning in self.warnings if warning not in in_full]
        for owners, advice in ((True, "Owner's pages older than what they track. If the two disagree, report it to the owner and do not edit the page to match; if they still agree, run `kb.py reviewed <page>` and tell the owner in one line:"),
                               (False, "Pages older than what they track. Take those your work touches now and leave the rest for a review: read the page against it, correct what is no longer true, or run `kb.py reviewed <page>` if nothing needs changing:")):
            pages: dict[str, list[str]] = {}
            for entry in self.outdated:
                if entry.owners == owners:
                    pages.setdefault(entry.page, []).append(f"`{entry.item}`")
            if pages:
                lines += [advice, *(f"  {page}: {', '.join(items)}" for page, items in pages.items())]
        return lines

    def warn_unrecorded(self, where: object, msg: str) -> None:
        """A warning that comes before the others, and that a session-start hook shows."""
        self.warnings.insert(len(self.unrecorded), f"{where}: {msg}")
        self.unrecorded.append(f"{where}: {msg}")


# ---------------------------------------------------------------- text helpers

def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def unquote_value(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def split_frontmatter(text: str) -> tuple[dict, str]:
    """Return (frontmatter, body). Reads `key: value`, `key: [a, b]` and
    `key:` followed by `- item` lines. Anything richer is ignored."""
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return parse_frontmatter(lines[1:i]), "\n".join(lines[i + 1:])
    return {}, text


def parse_frontmatter(lines: list[str]) -> dict:
    data: dict = {}
    key = None
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = re.match(r"^([A-Za-z_][\w\-]*):\s*(.*)$", raw)
        if match and not raw.startswith((" ", "\t")):
            key, value = match.group(1), match.group(2).strip()
            if value == "":
                data[key] = []
            elif value.startswith("[") and value.endswith("]"):
                data[key] = split_inline_list(value[1:-1])
            else:
                data[key] = unquote_value(value)
        elif key is not None and raw.strip().startswith("- ") and isinstance(data.get(key), list):
            data[key].append(unquote_value(raw.strip()[2:]))
    return data


def split_code(text: str) -> tuple[str, list[str], list[str]]:
    """Return (prose, inline code spans, fenced block lines)."""
    prose_lines: list[str] = []
    fenced: list[str] = []
    fence = None
    for line in hide_comments(text).splitlines():
        stripped = line.lstrip()
        marker = stripped[:3]
        if fence is None and marker in ("```", "~~~"):
            fence = marker
            prose_lines.append("")
            continue
        if fence is not None:
            if stripped.startswith(fence):
                fence = None
            else:
                fenced.append(line)
            prose_lines.append("")
            continue
        prose_lines.append(line)
    prose = "\n".join(prose_lines)
    spans = INLINE_CODE_RE.findall(prose)
    prose = INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), prose)
    return prose, spans, fenced


def split_inline_list(value: str) -> list[str]:
    """Split `a, "b, c", d` on commas outside quotes. A quote counts only where
    it opens an item, so `owner's.pdf` stays one plain item."""
    items, current, quote = [], "", None
    for ch in value:
        if quote:
            if ch == quote:
                quote = None
            else:
                current += ch
        elif ch in "\"'" and not current.strip():
            quote = ch
            current = ""
        elif ch == ",":
            items.append(current.strip())
            current = ""
        else:
            current += ch
    items.append(current.strip())
    return [item for item in items if item]


def usable_description(front: dict) -> str | None:
    """A page's one-line description, or None when it is missing or folded."""
    value = front.get("description")
    if not isinstance(value, str):
        return None
    value = value.strip()
    return None if not value or value in (">", "|", ">-", "|-", ">+", "|+") else value


def is_retired(entry_text: str) -> bool:
    """True when the first heading of the entry file is exactly `# Retired`."""
    for line in visible_lines(entry_text, mask_inline=False):
        heading = re.match(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$", line)
        if heading:
            return heading.group(1) == "#" and heading.group(2).strip().lower() == "retired"
    return False


def leading_folder(line: str) -> str | None:
    """The folder a top-index list item is about: the first segment of its
    leading link, or a leading `name/`. A mention later in the line is not it."""
    if not ENTRY_RE.match(line):
        return None
    item = ENTRY_RE.sub("", line, count=1)
    link = LINK_RE.match(item)
    if link:
        target = target_of(link)
        parts = list(Path(os.path.normpath(target)).parts) if target else []
        if not parts or parts[0] in ("..", ".") or Path(target).is_absolute():
            return None
        return parts[0] if len(parts) > 1 or target.endswith("/") else None
    plain = re.match(r"`?([\w.\-]+)/`?", item)
    return plain.group(1) if plain else None


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def listing(folder: Path, seen: dict | None = None) -> list[str]:
    """The names in a folder ([] when it cannot be read), kept for one run."""
    key = str(folder)
    if seen is not None and key in seen:
        return seen[key]
    try:
        names = os.listdir(folder)
    except OSError:
        names = []
    if seen is not None:
        seen[key] = names
    return names


class Tracked:
    """One `tracks` or `id_scan` entry: a path from the project root that
    names a file, or a folder and everything in it. The same rule is put to
    the files on disk (for the review hash) and to the file names git reports
    as changed, so the two cannot disagree. Letter case counts on every
    operating system. Inside a tracked folder, SKIP_WALK folders are left out
    unless the path names one. A link is never followed, and a path that is
    or passes through one names nothing: git reports a change under the real
    path."""

    def __init__(self, root: Path, text: str, seen: dict | None = None) -> None:
        self.root, self.text, self.seen = root, text, seen
        self.link = ""  # the first name in the path that is a link, once looked for
        self.parts = tuple(name for name in text.split("/") if name not in ("", "."))
        self.only_folders = text.endswith("/")
        self.usable = (bool(self.parts) and not any(ch in text for ch in "\\*?") and not text.startswith("/")
                       and ".." not in self.parts and not re.match(r"[A-Za-z]:", text))

    def _exact(self) -> bool:
        """Is every name there, spelled as written (Unicode composition aside)?"""
        here = self.root
        for name in self.parts:
            entries = listing(here, self.seen)
            if name not in entries and not any(nfc(entry) == nfc(name) for entry in entries):
                return False
            here = here / name
            if os.path.islink(here):
                self.link = rel(here, self.root)
                return False
        return True

    def selects(self, name: str) -> bool:
        """Is the file at this path, written from the project root with `/`,
        one the entry names? Asked of names from git."""
        path = tuple(name.split("/"))
        count = len(self.parts)
        if not self.usable or path[:count] != self.parts:
            return False
        if len(path) == count:
            return not self.only_folders
        return not any(part in SKIP_WALK for part in path[count:-1])

    def files(self, strict: bool = False) -> list[Path]:
        """The files the entry names that are on disk now. With `strict`, a
        folder that cannot be read raises OSError."""
        target = self.root.joinpath(*self.parts)
        if not self.usable or not self._exact():
            return []
        if os.path.isdir(target):
            return folder_files(target, strict)
        return [target] if os.path.isfile(target) and not self.only_folders else []

    def found(self) -> list[Path]:
        """The file or folder itself, when it is there (an empty folder counts; a link that leads nowhere does not)."""
        target = self.root.joinpath(*self.parts)
        there = self.usable and self._exact() and (os.path.isdir(target) if self.only_folders else os.path.exists(target))
        return [target] if there else []


def expand(root: Path, path: str) -> list[Path] | None:
    """What a `tracks` or `id_scan` entry names; None when it is unusable."""
    entry = Tracked(root, str(path))
    return entry.found() if entry.usable else None


def folder_files(folder: Path, strict: bool = False) -> list[Path]:
    """The files in a tracked folder: SKIP_WALK folders and folders that are
    links are left out, and so is a link that leads nowhere. With `strict`,
    a folder that cannot be read raises OSError."""
    out: list[Path] = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        if strict:
            raise
        return out
    for name in names:
        child = folder / name
        if os.path.islink(child):
            continue
        if os.path.isdir(child):
            if name not in SKIP_WALK:
                out += folder_files(child, strict)
        elif os.path.isfile(child):
            out.append(child)
    return out


def files_under(paths: list[Path]) -> list[Path]:
    """Every file the paths name, walking into folders."""
    out: list[Path] = []
    for path in paths:
        if os.path.isdir(path):
            out += folder_files(path)
        elif os.path.isfile(path):
            out.append(path)
    return out


TEXT_SUFFIXES = {".md", ".txt", ".html", ".htm", ".json", ".csv", ".xml", ".yaml", ".yml", ".rst", ".tex"}


def is_text(data: bytes) -> bool:
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def same_but_line_endings(data: bytes, pinned: object, name: str = ".txt") -> bool:
    """True when a text file matches its pinned hash once line endings are set
    aside (git on Windows may convert them on checkout). A binary file must
    match byte for byte."""
    if Path(name).suffix.lower() not in TEXT_SUFFIXES or not is_text(data):
        return False
    unix = data.replace(b"\r\n", b"\n")
    return pinned in (hashlib.sha256(unix).hexdigest(),
                      hashlib.sha256(unix.replace(b"\n", b"\r\n")).hexdigest())


def tracks_digest(root: Path, matches: list[Path]) -> str:
    """A short hash of everything the tracked paths hold right now. Raises
    OSError when one of them cannot be read."""
    files = {match for match in matches if os.path.isfile(match)}
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(rel(path, root).encode("utf-8") + b"\0")
        data = path.read_bytes()
        digest.update(data.replace(b"\r\n", b"\n") if is_text(data) else data)
        digest.update(b"\0")
    return digest.hexdigest()[:12]


def hide_comments(text: str) -> str:
    """Blank out HTML comments, keeping every line break and every offset."""
    return COMMENT_RE.sub(lambda m: re.sub(r"[^\n\r\x0b\x0c\x1c\x1d\x1e\x85  ]", " ", m.group(0)), text)


def unfit(text: str) -> list[str]:
    """What must be taken out of a text before anyone else reads it; the key itself is never repeated."""
    found = [f"holds what looks like {name}. Make it useless first (withdraw it where it was issued), then take it out and write only the name of the setting that holds the new one. It stays in git's history, so taking it out is not enough"
             for name, shape in KEYS.items() if any("EXAMPLE" not in match.group(0) for match in re.finditer(shape, text))]
    if CLASH_RE.search(text):
        found.append("still holds both versions of lines that two branches changed (between `<<<<<<<` and `>>>>>>>`); keep what is right and delete the marks. Two versions of a rule are a question for the owner")
    return found


def hidden_text(text: str) -> list[int]:
    """The lines on which a comment starts that says something; those inside code and those for another program are left out."""
    lines, fence = [], ""
    for line in text.splitlines():
        mark = re.match(r"\s*(```+|~~~+)", line)
        if mark and not fence:
            fence = mark.group(1)[:3]
        elif mark and mark.group(1).startswith(fence):
            fence = ""
            line = ""
        lines.append("" if fence else INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line))
    plain = "\n".join(lines)
    found = []
    for match in COMMENT_RE.finditer(plain):
        said = norm(match.group(0).removeprefix("<!--").removesuffix("-->"))
        if not TOOL_COMMENT_RE.match(said):
            found.append(plain.count("\n", 0, match.start()) + 1)
    return found


def visible_lines(text: str, mask_inline: bool = True) -> list[str]:
    """One string per line of `text`, with comments and fenced blocks blanked.
    With mask_inline, inline code becomes spaces of the same length, so a
    position in a visible line is the same position in the raw line."""
    out: list[str] = []
    fence = None
    for line in hide_comments(text).splitlines():
        stripped = line.lstrip()
        marker = stripped[:3]
        if fence is None and marker in ("```", "~~~"):
            fence = marker
            out.append("")
        elif fence is not None:
            if stripped.startswith(fence):
                fence = None
            out.append("")
        elif mask_inline:
            out.append(INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line))
        else:
            out.append(line)
    return out


def clean_target(target: str | None) -> str | None:
    """The relative path a link points to, or None for a URL or a bare anchor."""
    target = (target or "").strip()
    if not target or target.startswith(("#", "//")) or SCHEME_RE.match(target):
        return None
    return unquote(target.split("#", 1)[0].split("?", 1)[0]) or None


def target_of(match: re.Match) -> str | None:
    return clean_target(match.group(2) or match.group(3))


def visible_link_targets(prose: str) -> list[str]:
    """Targets a reader can follow: inline links, and reference definitions
    that some `[text][label]` in the text uses."""
    found = [target_of(m) for m in LINK_RE.finditer(prose) if not m.group(0).startswith("!")]
    used = {(m.group(2) or m.group(1)).strip().lower() for m in REF_USE_RE.finditer(prose)}
    used |= {m.group(1).strip().lower() for m in re.finditer(r"(?<![!\]])\[([^\]\n]+)\](?![\[(:])", prose)}
    found += [clean_target(m.group(2) or m.group(3)) for m in REF_DEF_RE.finditer(prose)
              if m.group(1).strip().lower() in used]
    return [target for target in found if target]


def foreign(folder: Path) -> bool:
    """A folder that is not this project's own: a link, or another repository."""
    return folder.is_symlink() or os.path.lexists(folder / ".git")


def link_targets(prose: str) -> list[str]:
    """Relative targets of inline links `[text](path)` and of reference
    definitions `[name]: path`. Anchors and queries are dropped."""
    found = [target_of(m) for m in LINK_RE.finditer(prose)]
    found += [clean_target(m.group(2) or m.group(3)) for m in REF_DEF_RE.finditer(prose)]
    return [target for target in found if target]


class Entry:
    """One entry of an index: a list item whose first relative link is a path.
    `plain` is True when the line holds exactly one link and nothing after it
    that could be another (a bracket, an angle bracket, a URL) or a comment
    marker. That is the only case `sync-index` will rewrite."""

    def __init__(self, line: int, dest: Path, tail: str, end: int, plain: bool) -> None:
        self.line, self.dest, self.tail, self.end, self.plain = line, dest, tail, end, plain


def index_entries(folder: Path, text: str) -> list[Entry]:
    """Used by both `check` and `sync-index`, so the two cannot disagree.
    Only list items count; a link in a heading or a sentence is not an entry."""
    entries = []
    raw = text.splitlines()
    for number, line in enumerate(visible_lines(text)):
        if not ENTRY_RE.match(line):
            continue
        matches = list(LINK_RE.finditer(line))
        relative = [(m, target_of(m)) for m in matches]
        relative = [(m, t) for m, t in relative if t]
        if not relative:
            continue
        match, target = relative[0]
        source = raw[number]
        tail = re.sub(r"^\s*[:\-–—]\s*", "", source[match.end():]).strip()
        plain = (len(matches) == 1 and "<!--" not in source and "-->" not in source
                 and not re.search(r"\[|<|://|\bwww\.", source[match.end():]))
        entries.append(Entry(number, resolve(folder, target), tail, match.end(), plain))
    return entries


def place_in_index(name: str, groups: list[list[tuple[int, str]]], lines: list[str]) -> int | None:
    """The line a new page goes before: in the group whose pages share its
    prefix, or in the only group, by file name. None when no group is its own."""
    groups = [group for group in groups if group]
    alike = [group for group in groups if any(other.split("-")[0] == name.split("-")[0] for _, other in group)]
    if not alike and len(groups) != 1:
        return None
    group = (alike or groups)[0]
    after = next((line for line, other in group if other > name), None)
    if after is not None:
        return after
    end = group[-1][0] + 1
    while end < len(lines) and lines[end].strip() and not ENTRY_RE.match(lines[end]) and not lines[end].startswith("#"):
        end += 1  # the last entry may go on over more lines
    return end


def load_manifest(path: Path) -> dict | None:
    """The `files` table of a sources manifest; None when it is malformed."""
    if not path.is_file():
        return {}
    try:
        data = json.loads(read(path))
    except json.JSONDecodeError:
        return None
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict) or not all(isinstance(v, dict) for v in files.values()):
        return None
    return files


def norm(text: str) -> str:
    return " ".join(text.split())


def rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def true_path(root: Path, base: Path, target: str, seen: dict | None = None) -> tuple[list[str] | None, str | None]:
    """Follow `target` from `base` one name at a time, ignoring letter case.
    Returns the names as they really are (None when the path leaves the
    project, turns back out of a folder that is a link, or does not exist)
    and the first real name whose letter case differs from what was written.
    It reads folder listings, never `exists()`, so the answer is the same on a
    file system that ignores letter case and on one that does not."""
    try:
        here = list(base.relative_to(root).parts)
    except ValueError:
        return None, None
    if target.startswith("/"):
        return None, None
    slip = None
    for part in target.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not here or os.path.islink(root.joinpath(*here)):
                return None, None
            here.pop()
            continue
        names = listing(root.joinpath(*here), seen)
        if part in names:
            here.append(part)
            continue
        same = [name for name in names if nfc(name) == nfc(part)]
        if same:  # only the Unicode composition differs, as on macOS
            here.append(same[0])
            continue
        close = sorted(name for name in names if nfc(name).lower() == nfc(part).lower())
        if not close:
            return None, None
        slip = slip or close[0]
        here.append(close[0])
    return here, slip


def case_slip(root: Path, base: Path, target: str, seen: dict | None = None) -> str | None:
    """The real name, when `target` reaches something only if letter case is
    ignored. Such a path works on Windows and macOS and breaks on Linux, so
    it is caught on every machine. None when the path does not exist at all."""
    return true_path(root, base, target, seen)[1]


def resolve(base: Path, target: str) -> Path:
    return Path(str((base / target.replace(chr(0), "")).resolve()))


# ---------------------------------------------------------------- change times

class Clock:
    """When a path last changed: git history when available, else file time."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.now = time.time()  # one moment for the whole run
        self.git = self._git("rev-parse", "--is-inside-work-tree") == "true"
        self.shallow = self.git and self._git("rev-parse", "--is-shallow-repository") == "true"
        self.broken = not self.git and any((folder / ".git").exists() for folder in (root, *root.parents))
        self._cache: dict[Path, float | None] = {}
        self._dirty: dict[Path, bool] = {}
        self._commit: dict[Path, str] = {}
        self._now: set[str] | None = None
        self._since: dict[str, set[str] | None] = {}

    def _run(self, *args: str) -> tuple[int, str]:
        try:
            done = subprocess.run(
                ["git", "-C", str(self.root), *args],
                capture_output=True, text=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return 1, ""
        return done.returncode, done.stdout.strip()

    def _git(self, *args: str) -> str:
        code, out = self._run(*args)
        return out if code == 0 else ""

    def _names(self, *args: str, wait: int = 60) -> list[str] | None:
        """The NUL-separated output of a git command, untouched; None when it fails."""
        try:
            done = subprocess.run(["git", "-C", str(self.root), "-c", "core.quotepath=off", *args],
                                  capture_output=True, timeout=wait)
        except (OSError, subprocess.SubprocessError):
            return None
        if done.returncode != 0:
            return None
        return done.stdout.decode("utf-8", "surrogateescape").split("\0")

    def changed_now(self) -> set[str]:
        """Files with changes not committed yet, new files included, written
        from the project root. A rename gives both names."""
        if self._now is None:
            names: set[str] = set()
            tokens = self._names("status", "--porcelain=v1", "-z", "--untracked-files=all") or []
            i = 0
            while i < len(tokens):
                token = tokens[i]
                i += 1
                if len(token) < 4:
                    continue
                names.add(token[3:])
                if "R" in token[:2] or "C" in token[:2]:
                    if i < len(tokens):
                        names.add(tokens[i])
                    i += 1
            prefix = self._git("rev-parse", "--show-prefix")
            self._now = {name[len(prefix):] for name in names if name.startswith(prefix)}
        return self._now

    def changed_since(self, commit: str) -> set[str] | None:
        """Files touched by the commits made after `commit`, deleted and
        renamed ones included; None when git cannot say."""
        if commit not in self._since:
            tokens = self._names("log", "--no-renames", "--name-only", "--format=", "-z", "--relative", f"{commit}..HEAD")
            self._since[commit] = None if tokens is None else {t.strip("\n") for t in tokens if t.strip("\n")}
        return self._since[commit]

    def dirty(self, path: Path | str) -> bool:
        """True when the path (or git pathspec) has changes that are not committed yet."""
        if path not in self._dirty:
            self._dirty[path] = self.git and bool(self._git("status", "--porcelain", "--", str(path)))
        return self._dirty[path]

    def ignored(self, path: Path) -> bool:
        """True when git is told to ignore the path (it may exist on one machine only)."""
        return self.git and self._run("check-ignore", "-q", "--", str(path))[0] == 0

    def commit(self, path: Path | str) -> str:
        """The last commit that touched the path (or git pathspec), or '' when there is none."""
        if path not in self._commit:
            self._commit[path] = self._git("log", "-1", "--format=%H", "--", str(path)) if self.git else ""
        return self._commit[path]

    def changed(self, path: Path) -> float | None:
        if path in self._cache:
            return self._cache[path]
        stamp: float | None = None
        if self.git:
            if self.dirty(path):
                stamp = self.now
            else:
                out = self._git("log", "-1", "--format=%ct", "--", str(path))
                if out:
                    stamp = float(out)
        if stamp is None:
            stamp = self.file_time(path)
        self._cache[path] = stamp
        return stamp

    @staticmethod
    def file_time(path: Path) -> float | None:
        if path.is_file():
            return path.stat().st_mtime
        if path.is_dir():
            newest = None
            for folder, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in SKIP_WALK]
                for name in files + ["."]:
                    try:
                        stamp = os.stat(os.path.join(folder, name)).st_mtime
                    except OSError:
                        continue
                    newest = stamp if newest is None else max(newest, stamp)
            return newest if newest is not None else path.stat().st_mtime
        return None


# ---------------------------------------------------------------- configuration

class Config:
    def __init__(self, root: Path, report: Report | None = None) -> None:
        self.root = root
        data = json.loads(json.dumps(DEFAULTS))
        cfg_path = root / "kb.json"
        def complain(msg: str) -> None:
            if report:
                report.error("kb.json", msg)

        if cfg_path.is_file():
            try:
                user = json.loads(read(cfg_path))
            except json.JSONDecodeError as exc:
                user = {}
                complain(f"not valid JSON ({exc}); defaults used")
            if not isinstance(user, dict):
                complain("must be a JSON object; defaults used")
                user = {}
            for key, value in user.items():
                problem = self._merge(data, key, value)
                if problem:
                    complain(problem)
        for key in ("entry_file", "kb_dir", "plans_dir"):
            value = data[key]
            if value and root not in Path(str((root / value).resolve())).parents:
                complain(f"`{key}` must be a path inside the project; default used")
                data[key] = DEFAULTS[key]
        for pattern in list(data["id_scan"]):
            usable = isinstance(pattern, str) and Tracked(root, pattern).usable
            if not usable:
                complain(f"`id_scan` entry `{pattern}` must be a file or folder inside the project, written from its root with `/` (no `*` or `?`); ignored")
                data["id_scan"].remove(pattern)
        if not data["kb_dir"]:
            only_kb = (root / "kb" / "index.md").is_file() and not (root / "docs" / "index.md").is_file()
            data["kb_dir"] = "kb" if only_kb else "docs"
        self.entry = root / data["entry_file"]
        self.kb = root / data["kb_dir"]
        self.plans = root / data["plans_dir"]
        self.prefixes = [p for p in data["rule_prefixes"] if p]
        self.caps = data["caps"]
        self.thresholds = data["thresholds"]
        self.exclude = []
        for entry in data["exclude"]:
            plain = str(entry).rstrip("/")
            while plain.endswith(("/*", "/**")):
                plain = plain.rsplit("/", 1)[0]
            if not plain or "*" in plain or "?" in plain:
                complain(f"`exclude` entry `{entry}` must be a file or folder (no `*` or `?`); ignored")
            else:
                self.exclude.append(plain)
        self.generated = data["generated"]
        self.id_scan = data["id_scan"]

    @staticmethod
    def _merge(data: dict, key: str, value: object) -> str | None:
        """Apply one kb.json setting; return a complaint when it is unusable."""
        if key not in DEFAULTS:
            return f"unknown key `{key}`; ignored"
        default = DEFAULTS[key]
        if key in ("caps", "thresholds"):
            if not isinstance(value, dict):
                return f"`{key}` must be an object; defaults used"
            for name, number in value.items():
                if name not in default or isinstance(number, bool) or not isinstance(number, int) or number <= 0:
                    return f"`{key}.{name}` must be a known name with a whole number above zero; default used"
                data[key][name] = number
            return None
        if key == "generated":
            if not isinstance(value, dict) or not all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in value.items()):
                return "`generated` must map a file path to its command, and no command may be blank; ignored"
            data[key] = value
            return None
        if isinstance(default, list):
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                return f"`{key}` must be a list of strings; default used"
            data[key] = value
            return None
        if not isinstance(value, str) or not value.strip():
            return f"`{key}` must be a non-empty string; default used"
        data[key] = value
        return None

    def excluded(self, path: Path) -> bool:
        name = rel(path, self.root)
        return any(name == plain or name.startswith(plain + "/") for plain in self.exclude)


def is_index(path: Path) -> bool:
    return path.name == "index.md"


# ---------------------------------------------------------------- the checker

class Checker:
    def __init__(self, root: Path, worker: bool = False, ancestors: bool = True,
                 ancestor_stop: Path | None = None, run_generated: bool = False) -> None:
        self.root = Path(str(root.resolve()))
        self.rep = Report()
        self.cfg = Config(self.root, self.rep)
        self.clock = Clock(self.root)
        self.worker = worker
        self.ancestors = ancestors
        self.ancestor_stop = ancestor_stop
        self.run_generated = run_generated
        self.inbound: dict[Path, set[Path]] = {}
        self.owner_areas: list[Path] = []
        self.unreadable: set[Path] = set()
        self.listings: dict = {}  # folder listings, read once per run
        self.has_tracks = False
        self.retired = False
        self.brief = False  # for the start of a session: what only a slow look would find is left out
        self.gone: dict[str, list[tuple[Path, str, bool]]] = {}  # folders at the top that are not there, and who names a path in one
        self.today = dt.date.today()

    def r(self, path: Path) -> str:
        return rel(path, self.root)

    # -- entry point

    def run(self) -> Report:
        entry = self.cfg.entry
        self.retired = entry.is_file() and is_retired(read(entry))
        self.check_instruction_files()
        if self.retired:
            return self.rep  # a retired project keeps its pages as a record; only competing files matter
        if self.cfg.kb.is_dir():
            self.collect_links()
            self.check_kb()
        else:
            self.rep.error(self.r(self.cfg.kb), "no knowledge base folder; create it with its first real page and an index.md")
            self.collect_links()
        self.check_gone()
        self.check_text()
        self.check_plans()
        has_rules = self.check_ids()
        self.check_setup()
        self.check_owner_words(has_rules)
        return self.rep

    # -- what must not stand in any file

    def texts(self) -> list[Path]:
        """Every text file of the knowledge base, old and dated ones included, the entry file and the plans."""
        found = [self.cfg.entry] if self.cfg.entry.is_file() else []
        for place in (self.cfg.kb, self.cfg.plans):
            found += [path for path in (self.walk_files(place) if place.is_dir() else []) if path.suffix.lower() in (".md", ".txt", ".json", ".yml", ".yaml", ".csv")]
        return [path for path in dict.fromkeys(found) if not path.is_symlink()]

    def check_text(self) -> None:
        """Keys, two versions of the same lines, and text that people do not see."""
        for path in self.texts():
            try:
                text = read(path)
            except OSError:
                continue
            for problem in unfit(text):
                self.rep.error(self.r(path), problem)
            if path.suffix != ".md" or (self.cfg.kb / "sources") in path.parents or (self.cfg.kb / "generated") in path.parents:
                continue
            for number in hidden_text(text)[:3]:
                self.rep.warn(self.r(path), f"line {number} holds a comment, which agents read and people never see; write it as ordinary text, or take it out")

    def check_gone(self) -> None:
        """A path whose first folder is not there is mostly no path at all, such as `text/html`. Git knows the ones that were."""
        if not self.gone or self.brief or not self.clock.git:
            return
        names = self.clock._names("log", "--no-renames", "--diff-filter=D", "--name-only", "--format=", "-z", "--relative", "--",
                                  *(f":(literal){first}" for first in sorted(self.gone)), wait=10)
        were = {name.strip("\n") for name in names or [] if name.strip("\n")}
        folders = {name[:at] for name in were for at in (found.start() for found in re.finditer("/", name))}
        for source, token, error in (one for named in self.gone.values() for one in named):
            if token.rstrip("/") in were or token.rstrip("/") in folders:
                (self.rep.error if error else self.rep.warn)(self.r(source), f"names `{token}`, which was in this project and is gone, with its whole folder `{token.split('/', 1)[0]}/`; name the place it moved to, or remove the line (an owner's line only with their word)")

    # -- instruction files

    def check_instruction_files(self) -> None:
        rep, root, entry = self.rep, self.root, self.cfg.entry
        if not entry.is_file():
            rep.error(self.r(entry), "entry file is missing; every tool loads this file first")
        elif not self.retired:
            size = len(entry.read_bytes())
            cap = self.cfg.caps["entry_file"]
            if size > cap:
                rep.error(self.r(entry), f"{size} bytes, over the {cap}-byte cap; move detail into pages and keep pointers")
            text = read(entry)
            if not re.search(r"(?im)^\W*canary\W", text):
                rep.warn(self.r(entry), "no `Canary:` line; add one so you can ask each tool for it after an upgrade")
            prose, spans, fenced = split_code(text)
            self.check_code_paths(entry, spans, error=True)
            self.check_code_paths(entry, fenced, error=False)

        for path in self.walk_files(root, everything=True):  # a tool loads these whatever kb.json excludes
            name = path.name
            at_root = path.parent == root
            set_aside = (self.cfg.kb / "legacy") in path.parents or (root / "archive") in path.parents
            flag = rep.error
            if set_aside and name in ("CLAUDE.md", "CLAUDE.local.md", "GEMINI.md", "AGENTS.override.md", "AGENTS.md"):
                rep.error(self.r(path), f"set aside, but a tool still loads it when it reads a file in this folder; rename it `old-{name}`")
            elif name == "CLAUDE.md":
                if at_root and norm(read(path)) == "@AGENTS.md":
                    continue
                if at_root:
                    flag(self.r(path), "competes with AGENTS.md; delete it, or make its whole content the one line `@AGENTS.md`")
                elif path.parent == root / ".claude":
                    flag(self.r(path), "competes with AGENTS.md: Claude Code reads it and then does not read AGENTS.md, and an import written here does not reach the root file. Move what it says into AGENTS.md and delete it")
                else:
                    flag(self.r(path), "competes with AGENTS.md: a Claude Code session that starts in this folder reads it and skips AGENTS.md, and an import written here does not reach the root file. Move what it says into AGENTS.md and delete it")
            elif name in ("GEMINI.md", "AGENTS.override.md", "CLAUDE.local.md"):
                if self.clock.ignored(path):
                    flag(self.r(path), "competing instruction file that git ignores, so it is one person's own; a tool may load it beside or instead of AGENTS.md on this machine. Never move what it says into AGENTS.md or delete it for them: its owner moves it to their user-level instruction file, outside the project")
                else:
                    flag(self.r(path), "competing instruction file; a tool may load it beside or instead of AGENTS.md. Move what it says into AGENTS.md and delete it")
            elif (self.retired and name == "SKILL.md" and "skills" in path.parts
                  and {".claude", ".agents", ".agent"} & set(path.parts) and path.relative_to(root).parts[0] not in (".claude", ".agents")):
                rep.error(self.r(path), "a retired project must not keep a live skill; delete its folder")
            elif name == "AGENTS.md" and not at_root and path != entry:
                if self.retired:
                    rep.error(self.r(path), "a retired project must not keep another instruction file; delete it")
                elif path.parent == root / ".claude":
                    rep.warn(self.r(path), "only Claude Code loads this, beside AGENTS.md; move what it says into AGENTS.md and delete it")
                else:
                    rep.warn(self.r(path), "nested instruction file; not every tool loads it. It must not carry a rule that has to hold")
        extras = [".claude/rules", ".agents/rules", ".agent/rules", ".cursor/rules", ".github/instructions", ".windsurf/rules"]
        if self.retired:
            extras += [".claude/skills", ".agents/skills"]
        for extra in extras:
            folder = root / extra
            try:
                if not folder.is_dir() or not any(folder.iterdir()):
                    continue
            except OSError:
                continue
            if self.retired:
                rep.error(extra + "/", "a retired project must not keep live rules or skills; delete this folder")
            else:
                rep.warn(extra + "/", "per-tool rules; the other tools never see them. Anything that must hold belongs in AGENTS.md")

        for extra, tool in OTHER_TOOLS.items():
            path = root / extra
            if not path.is_file():
                continue
            if self.retired:
                rep.error(extra, "a retired project must not keep live rules; delete this file")
                continue
            try:
                pointer = norm(read(path)) == norm(POINTER)
            except OSError:
                rep.warn(extra, f"could not be read; {tool} loads it, so see that it does not contradict AGENTS.md")
                continue
            if not pointer:
                rep.warn(extra, f"only {tool} loads this; the other tools never see it, and it can contradict them unnoticed. Move what must hold into AGENTS.md, and delete this file or make its whole content the one line `{POINTER}`")

        if self.ancestors:
            home = Path.home()
            for parent in root.parents:
                for name in ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md", "GEMINI.md",
                             "AGENTS.override.md", "AGENTS.md", ".claude/AGENTS.md"):
                    if parent == home and name == ".claude/CLAUDE.md":
                        continue  # the user-level file; it does not hide AGENTS.md
                    try:
                        present = (parent / name).is_file()
                    except OSError:
                        continue
                    if not present:
                        continue
                    if "CLAUDE" in name:
                        rep.warn(str(parent / name), "instruction file in a folder above this project; with it there, Claude Code does not read this project's AGENTS.md at all. Ask the canary question in Claude Code")
                    else:
                        rep.warn(str(parent / name), "instruction file in a folder above this project; a tool can load it beside or instead of AGENTS.md without it showing in the repository")
                if self.ancestor_stop is not None and parent == self.ancestor_stop:
                    break

    def children(self, folder: Path, everything: bool = False) -> list[Path]:
        """What the folder holds, minus what kb.json excludes (unless
        `everything`); empty, with one warning, when it cannot be read."""
        try:
            return [c for c in sorted(folder.iterdir()) if everything or not self.cfg.excluded(c)]
        except OSError:
            if folder not in self.unreadable and not self.cfg.excluded(folder):
                self.unreadable.add(folder)
                self.rep.warn(self.r(folder), "could not be read, so it was skipped; list it under `exclude` in kb.json if that is expected")
            return []

    def has_markdown(self, folder: Path) -> bool:
        """Does the folder hold a markdown file this project owns and kb.json does not exclude?"""
        return any(path.suffix == ".md" for path in self.walk_files(folder))

    def walk_files(self, folder: Path, everything: bool = False):
        for child in self.children(folder, everything):
            try:
                if child.is_dir():
                    if child.name in SKIP_WALK or foreign(child):
                        continue  # dependencies, links out of the project, other repositories
                    yield from self.walk_files(child, everything)
                elif child.is_file():
                    yield child
            except OSError:
                if child not in self.unreadable and not self.cfg.excluded(child):
                    self.unreadable.add(child)
                    self.rep.warn(self.r(child), "could not be read, so it was skipped; list it under `exclude` in kb.json if that is expected")

    def check_code_paths(self, source: Path, snippets: list[str], error: bool) -> None:
        """A token in code that starts with a real top-level entry must exist.
        A path git ignores is skipped: it may exist on one machine only."""
        seen = set()
        for snippet in snippets:
            for token in snippet.split():
                token = token.strip("\"'(),;:")
                if "/" not in token or "YYYY" in token or not PATH_TOKEN_RE.match(token) or token in seen:
                    continue
                seen.add(token)
                first = token.split("/", 1)[0]
                top = [name for name in listing(self.root, self.listings) if nfc(name).lower() == nfc(first).lower()]
                if first in ("", ".", "..") or not top:
                    history = any((self.cfg.kb / kind) in source.parents for kind in ("decisions", "log", "legacy"))
                    if not top and "." not in first and ":" not in first and first and not history and not self.clock.ignored(self.root / token):
                        self.gone.setdefault(first, []).append((source, token, error))
                    continue
                if self.comes_and_goes(self.root / token.rstrip("/")):
                    continue
                real, slip = true_path(self.root, self.root, token, self.listings)
                if real is not None and not slip:
                    continue
                if self.clock.ignored(self.root / token) or (real is not None and self.clock.ignored(self.root.joinpath(*real))):
                    continue
                if slip:
                    msg = f"names `{token}`, which differs in letter case from the real name `{slip}`; match the name exactly"
                    (self.rep.error if error else self.rep.warn)(self.r(source), msg)
                    continue
                if self.owners(source):
                    msg = f"names `{token}`, which does not exist. This page is the owner's word: correct the path if the thing only moved; if it is gone, tell the owner and leave the line"
                else:
                    msg = f"names `{token}`, which does not exist; fix the path or remove the line (a red line is removed only by the owner)"
                (self.rep.error if error else self.rep.warn)(self.r(source), msg)

    def comes_and_goes(self, path: Path) -> bool:
        """True for a folder in plans/ that is there only while it holds an item."""
        return path.parent == self.cfg.plans and path.name in ITEM_FOLDERS

    # -- links

    def kb_markdown(self) -> list[Path]:
        if not self.cfg.kb.is_dir():
            return []
        out = []
        for path in self.walk_files(self.cfg.kb):
            if path.suffix != ".md":
                continue
            top = path.relative_to(self.cfg.kb).parts[0]
            if top in ("legacy", "sources", "generated", "log"):
                continue
            out.append(path)
        return out

    def collect_links(self) -> None:
        sources: list[tuple[Path, str]] = []
        if self.cfg.entry.is_file():
            sources.append((self.cfg.entry, "error"))
        for path in self.kb_markdown():
            top = path.relative_to(self.cfg.kb).parts[0]
            sources.append((path, "warn" if top == "decisions" else "error"))
        if self.cfg.plans.is_dir():
            sources += [(p, "warn") for p in sorted(self.cfg.plans.rglob("*.md"))]
        for path, level in sources:
            prose, spans, _ = split_code(split_frontmatter(read(path))[1])
            for target in link_targets(prose):
                dest = resolve(path.parent, target)
                if dest != self.root and self.root not in dest.parents:
                    msg = f"link to `{target}` leaves the project, so it breaks on a machine without that folder; write the place as inline code, or link to its web address"
                    (self.rep.error if level == "error" else self.rep.warn)(self.r(path), msg)
                    continue
                slip = case_slip(self.root, path.parent, target, self.listings)
                if dest.exists():
                    self.inbound.setdefault(dest, set()).add(path)
                if slip:
                    msg = f"link to `{target}` differs in letter case from the real name `{slip}`; it works on Windows and macOS and breaks on Linux. Match the name exactly"
                    (self.rep.error if level == "error" else self.rep.warn)(self.r(path), msg)
                elif not dest.exists() and not self.comes_and_goes(dest):
                    msg = f"link to `{target}` does not resolve; fix it in this file"
                    (self.rep.error if level == "error" else self.rep.warn)(self.r(path), msg)
            labels = {m.group(1).strip().lower() for m in REF_DEF_RE.finditer(prose)}
            for use in REF_USE_RE.finditer(prose):
                label = (use.group(2) or use.group(1)).strip().lower()
                if label not in labels:
                    self.rep.warn(self.r(path), f"`{use.group(0)}` looks like a reference link with no `[{label}]: path` line; it will not be a link")
            if path != self.cfg.entry:
                self.check_code_paths(path, spans, error=False)
        known = {path for path, _ in sources}
        watched = [self.cfg.kb, self.cfg.plans]
        for path in self.walk_files(self.root):
            if path.suffix != ".md" or path in known or any(w in path.parents for w in watched):
                continue
            prose, _, _ = split_code(split_frontmatter(read(path))[1])
            for target in link_targets(prose):
                dest = resolve(path.parent, target)
                if dest.exists():
                    self.inbound.setdefault(dest, set()).add(path)
                real, slip = true_path(self.root, path.parent, target, self.listings)
                aimed = self.root.joinpath(*real) if real is not None else dest
                if not any(w == aimed or w in aimed.parents for w in watched):
                    continue
                if slip:
                    self.rep.warn(self.r(path), f"link to `{target}` differs in letter case from the real name `{slip}`; it works on Windows and macOS and breaks on Linux")
                elif not dest.exists() and not self.comes_and_goes(dest):
                    self.rep.warn(self.r(path), f"link to `{target}` does not resolve; the page it pointed to moved or is gone")

    # -- knowledge base structure

    def check_kb(self) -> None:
        rep, kb = self.rep, self.cfg.kb
        root_index = kb / "index.md"
        index_text = read(root_index) if root_index.is_file() else ""
        if not root_index.is_file():
            rep.error(self.r(root_index), "missing; it lists every folder here, one line each")
        elif len(root_index.read_bytes()) > self.cfg.caps["index"]:
            rep.warn(self.r(root_index), "over the index cap; it should hold one line per folder and nothing else")
        entry = self.cfg.entry
        shown = [resolve(entry.parent, t) for t in visible_link_targets(split_code(read(entry))[0])] if entry.is_file() else []
        if root_index.is_file() and entry.is_file() and root_index not in shown:
            rep.error(self.r(entry), f"has no link to `{self.r(root_index)}`; without it no tool is led to the knowledge base. Add `[{self.r(root_index)}]({self.r(root_index)})`")
        listed_folders: set[str] = set()
        for line in visible_lines(index_text, mask_inline=False):
            name = leading_folder(line)
            if not name:
                continue
            listed_folders.add(name)
            if not (kb / name).is_dir() and not (self.root / name).is_dir():
                rep.error(self.r(root_index), f"lists `{name}/`, which does not exist; remove the line")
        has_acceptance = False
        for child in self.children(kb):
            if child.name.startswith("."):
                continue
            if child.is_file():
                if child.name == "index.md":
                    continue
                if child.name.lower() == "readme.md":
                    rep.error(self.r(child), "two files explain one folder; move what this says into index.md, then ask the owner before deleting it")
                elif child.suffix == ".md":
                    rep.error(self.r(child), "page outside any area; move it into an area folder (or legacy/ if unverified)")
                continue
            if foreign(child):
                if child.name in KIND_DIRS + ("legacy",):
                    rep.error(self.r(child), "is a link or another repository; this folder must be a real folder of this project")
                continue
            if child in self.unreadable or not os.access(child, os.R_OK | os.X_OK):
                self.children(child)  # reports it once
                continue
            if not any(child.iterdir()):
                rep.warn(self.r(child), "empty folder; a folder is created with its first real page")
                continue
            if not self.has_markdown(child) and child.name not in KIND_DIRS:
                continue  # an assets folder
            if root_index.is_file() and child.name not in listed_folders:
                msg = f"does not list `{child.name}/`; add a list line that starts with it"
                (rep.warn if self.worker else rep.error)(self.r(root_index), msg)
            if child.name == "references":
                rep.error(self.r(child), "no top-level references/; detail pages live in `<area>/references/`, outside material in `sources/`")
            elif child.name == "legacy":
                self.check_legacy(child)
            elif child.name == "decisions":
                self.check_decisions(child)
            elif child.name == "sources":
                self.check_sources(child)
            elif child.name == "generated":
                self.check_generated(child)
            elif child.name == "log":
                self.check_log(child)
            else:
                self.check_area(child, depth=1, parent_authority=None)
                if any(p.name == "acceptance.md" for p in self.walk_files(child)):
                    has_acceptance = True
        self.check_generated_commands()
        if not has_acceptance:
            rep.warn(self.r(kb), "no acceptance.md; once the owner has stated a rule that would be costly to break, write a case for it, or nothing shows whether agents follow it")
        else:
            self.check_acceptance_runs(kb / "log")
        if self.has_tracks and self.clock.shallow:
            rep.warn(self.r(kb), "this is a shallow clone, so `tracks` cannot tell which file changed last; run the check in a full clone")
        if self.has_tracks and self.clock.broken:
            rep.warn(self.r(kb), "this is a git repository, but git could not be run on it from this shell, so `tracks` was judged by file times and can disagree with a run where git works; run the check where git works (for a project kept on the WSL filesystem, inside WSL)")

    def check_area(self, folder: Path, depth: int, parent_authority: str | None) -> None:
        rep, th, caps = self.rep, self.cfg.thresholds, self.cfg.caps
        index = folder / "index.md"
        if (folder / "README.md").is_file():
            rep.error(self.r(folder / "README.md"), "two files explain one folder; move what this says into index.md, then ask the owner before deleting it")
        index_text = read(index) if index.is_file() else ""
        index_visible = "\n".join(visible_lines(index_text, mask_inline=False))
        authority = parent_authority
        if not index.is_file():
            rep.error(self.r(index), "missing; an indexed folder needs an index.md saying what belongs here, then listing its pages")
        else:
            found = re.search(r"(?im)^Authority:\s*([A-Za-z]+)", index_visible)
            if depth == 1:
                if not found or found.group(1).lower() not in AUTHORITIES:
                    rep.error(self.r(index), "needs a line `Authority: owner`, `Authority: code`, `Authority: practice` or `Authority: sources` saying what its pages answer to")
                else:
                    authority = found.group(1).lower()
                    if authority == "owner":
                        self.owner_areas.append(folder)
            elif found and parent_authority and found.group(1).lower() != parent_authority:
                rep.error(self.r(index), f"declares a different authority from its parent ({parent_authority}); a nested folder inherits it. If the authority really differs, make this a top-level area")

        listed: dict[Path, list[str]] = {}
        for entry in index_entries(folder, index_text):
            listed.setdefault(entry.dest, []).append(entry.tail)

        inside = self.children(folder)
        pages = [p for p in inside if p.is_file() and p.suffix == ".md" and p.name not in ("index.md", "README.md")]
        subareas: list[Path] = []
        for child in inside:
            if not child.is_dir() or child.name.startswith(".") or foreign(child):
                continue
            if not os.access(child, os.R_OK | os.X_OK):
                self.children(child)  # reports it once
                continue
            if child.name == "references":
                self.check_references(child)
            elif not self.has_markdown(child):
                if not any(child.iterdir()):
                    rep.warn(self.r(child), "empty folder; a folder is created with its first real page")
                continue
            elif depth >= 2:
                rep.error(self.r(child), "too deep; only one nested level is allowed. Split the parent into two sibling folders instead")
            else:
                subareas.append(child)

        for page in pages:
            description = self.check_page(page)
            lines = listed.get(page, [])
            if not lines:
                msg = f"`{page.name}` is not listed; add `- [title]({page.name}): <its description>` (or run sync-index)"
                (rep.warn if self.worker else rep.error)(self.r(index), msg)
            elif len(lines) > 1:
                rep.error(self.r(index), f"lists `{page.name}` {len(lines)} times; keep one line")
            elif description and norm(lines[0]) != norm(description):
                msg = f"line for `{page.name}` differs from the page's own description; run `sync-index --write`"
                (rep.warn if self.worker else rep.error)(self.r(index), msg)

        for page in pages:
            home = next((sub for sub in subareas if page.stem == sub.name or page.stem.startswith(sub.name + "-")), None)
            if home:
                rep.warn(self.r(page), f"stands beside `{home.name}/`, where its name says it belongs; move it there, or rename it if it is about something else")

        for sub in subareas:
            if (sub / "index.md") not in listed and index.is_file():
                msg = f"does not list `{sub.name}/`; add `- [{sub.name}/]({sub.name}/index.md): <what belongs there>`"
                (rep.warn if self.worker else rep.error)(self.r(index), msg)
            self.check_area(sub, depth + 1, authority)

        if index.is_file():
            entries = len(pages) + len(subareas)
            size = len(index.read_bytes())
            if entries > th["index_entries"] or size > caps["index"]:
                clusters = self.prefix_clusters(pages, th["new_folder_pages"])
                if clusters and depth == 1:
                    hint = "; candidate folders by shared filename prefix: " + ", ".join(f"`{k}/` ({v} pages)" for k, v in clusters)
                elif clusters:
                    hint = "; this folder cannot nest further, so candidates become sibling folders of the parent: " + ", ".join(f"`{k}/` ({v} pages)" for k, v in clusters)
                elif depth == 1 and len(subareas) > len(pages):
                    hint = "; most of them are folders, so what may be split is the whole area, into two at the top level with the same authority"
                else:
                    hint = "; no group of pages shares a prefix, so there may be nothing to split yet"
                rep.warn(self.r(index), f"{entries} entries, {size} bytes: time to look at splitting{hint}. Do it as its own task, never inside another one")
            if depth == 2 and len(pages) < th["dissolve_below"] and not re.search(r"(?im)^Keep:\s*\S", index_visible):
                rep.warn(self.r(index), f"only {len(pages)} page(s); fold them back into the parent, or add a `Keep: <the rule that sets this folder apart>` line")

    @staticmethod
    def prefix_clusters(pages: list[Path], minimum: int) -> list[tuple[str, int]]:
        counts: dict[str, int] = {}
        for page in pages:
            if "-" in page.stem:
                prefix = page.stem.split("-", 1)[0]
                if prefix == "rules":
                    continue  # `rules-<subject>.md` pages define rules only where they are
                counts[prefix] = counts.get(prefix, 0) + 1
        return sorted((k, v) for k, v in counts.items() if v >= minimum)

    def check_page(self, page: Path) -> str | None:
        """Checks one page; returns its description when it has a usable one."""
        rep = self.rep
        text = read(page)
        front, _ = split_frontmatter(text)
        description = usable_description(front)
        if description is None:
            rep.error(self.r(page), "needs frontmatter with a one-line `description:` saying what the page is and when to read it")
        size = len(page.read_bytes())
        cap = self.cfg.caps["page"]
        if size > cap:
            rep.warn(self.r(page), f"{size} bytes, over the {cap}-byte cap; split it by subject or move tables and long examples to references/")
        stale = front.get("stale_after")
        if "stale_after" in front:
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(stale)):
                    raise ValueError(stale)
                if dt.date.fromisoformat(str(stale)) <= self.today:
                    if self.owners(page):
                        rep.warn(self.r(page), f"stale_after {stale} has passed. This page is the owner's word: ask the owner whether it still holds, and move or remove the date on their answer")
                    else:
                        rep.warn(self.r(page), f"stale_after {stale} has passed; check the page against its source, then move the date or remove it")
            except ValueError:
                shown = stale if isinstance(stale, str) and stale else "(empty)"
                rep.error(self.r(page), f"stale_after `{shown}` is not a date (YYYY-MM-DD)")
        if page.name == "other-knowledge-bases.md":
            self.check_elsewhere(page)
        tracks = front.get("tracks")
        if isinstance(tracks, str):
            tracks = [tracks]
        if tracks:
            self.check_tracks(page, tracks, front.get("reviewed"))
        elif front.get("reviewed"):
            rep.error(self.r(page), "`reviewed:` only has meaning beside `tracks:`; remove it")
        return description

    def check_elsewhere(self, page: Path) -> None:
        """The page that names the other knowledge bases: can a reader, or an agent, find the way from it?"""
        set_up = "".join(read(self.root / name) for name in TOOL_SETTINGS if (self.root / name).is_file())
        for entry in re.split(r"(?m)^## ", "\n".join(visible_lines(read(page), mask_inline=False)))[1:]:
            title = entry.split("\n", 1)[0].strip()
            missing = [name for name in ("Answers", "Start at") if not re.search(rf"(?m)^{name}:[ \t]*\S", entry)]
            if missing:
                self.rep.warn(self.r(page), f"the entry `{title}` has no line {' and no line '.join(f'`{name}:`' for name in missing)}; nobody can tell from it what to look up there, or where")
            tool = re.search(r"(?mi)^Tool:.*?\bMCP server `([^`]+)`(.*)$", entry)
            if tool and "(" not in tool.group(2) and not re.search(rf"(?<![\w-]){re.escape(tool.group(1))}(?![\w-])", set_up):
                self.rep.warn(self.r(page), f"the entry `{title}` names the MCP server `{tool.group(1)}`, which this project does not set up ({', '.join(TOOL_SETTINGS)}); add it there, or say in brackets after it how each person sets it up")

    def owners(self, page: Path) -> bool:
        """Is the page under an area whose authority is the owner?"""
        if any(area in page.parents for area in self.owner_areas):
            return True
        try:  # asked before the areas were walked: read the area's own index
            top = self.cfg.kb / page.relative_to(self.cfg.kb).parts[0]
        except (ValueError, IndexError):
            return False
        index = top / "index.md"
        if not top.is_dir() or not index.is_file():
            return False
        visible = "\n".join(visible_lines(read(index), mask_inline=False))
        found = re.search(r"(?im)^Authority:\s*([A-Za-z]+)", visible)
        return bool(found and found.group(1).lower() == "owner")

    def check_tracks(self, page: Path, tracks: list[str], reviewed: object = None) -> None:
        where = self.r(page)
        ask = (". This page is the owner's word: tell the owner, and change `tracks:` only after they confirm what the page should now rest on; then run `kb.py reviewed`"
               if self.owners(page) else "")
        matched: list[tuple[Tracked, list[Path]]] = []
        for item in tracks:
            entry = Tracked(self.root, str(item), self.listings)
            found = entry.found() if entry.usable else None
            slip = None if found is None else case_slip(self.root, self.root, "/".join(entry.parts), self.listings)
            if slip:
                self.rep.error(where, f"tracks `{item}`, which differs in letter case from the real name `{slip}`; it works on Windows and macOS and breaks on Linux. Match the name exactly")
            elif found is None:
                self.rep.error(where, f"tracks `{item}`: name a file or a folder inside the project, written from its root with `/` (a folder takes in everything beneath it; `*` and `?` are not read)")
            elif entry.link:
                self.rep.error(where, f"tracks `{item}`, but `{entry.link}` is a link, and git reports a change under the real path; name the real path")
            elif not found:
                self.rep.error(where, f"tracks `{item}`, which no longer exists; the page describes something that moved or is gone{ask}")
            elif any(m == page or m in page.parents for m in found):
                self.rep.error(where, f"tracks `{item}`, which takes in the page itself; name the code or source the page describes")
            else:
                matched.append((entry, found))
        if not matched:
            return
        self.has_tracks = True
        if reviewed:
            if not re.fullmatch(r"[0-9a-f]{12}", str(reviewed)):
                self.rep.error(where, f"`reviewed:` is written by `kb.py reviewed {where}`, never by hand")
            else:
                try:
                    current = tracks_digest(self.root, [p for entry, _ in matched for p in entry.files(strict=True)])
                except OSError:
                    self.rep.warn(where, "a file it tracks could not be read, so the page cannot be compared with it")
                    return
                if str(reviewed) == current:
                    return  # read against exactly what is there now
        owners = self.owners(page)
        for entry, found in matched:
            if not self.newer_than(entry, found, page):
                continue
            item = entry.text
            if owners:
                self.rep.warn_outdated(where, item, True, f"`{item}` changed after this page did. This page is the owner's word: if the two now disagree, report it to the owner and do not edit the page to match. If they still agree, run `kb.py reviewed {where}` and tell the owner in one line")
            else:
                self.rep.warn_outdated(where, item, False, f"`{item}` changed after this page did; read the page against it and correct what is no longer true. If nothing needs changing, run `kb.py reviewed {where}`")

    def newer_than(self, entry: Tracked, found: list[Path], page: Path) -> bool:
        """Did what the entry tracks change after the page? Under git the
        entry's own rule is put to the names of the files git says changed,
        so a deleted or renamed file counts and the order of commits decides,
        not their times."""
        clock = self.clock
        if clock.git:
            now = clock.changed_now()
            page_changed = self.r(page) in now
            if any(entry.selects(name) for name in now):
                return not page_changed  # edited together is fine
            if page_changed:
                return False
            page_commit = clock.commit(page)
            since = clock.changed_since(page_commit) if page_commit else None
            if since is not None:
                return any(entry.selects(name) for name in since)
        page_time = clock.file_time(page)
        times = [clock.file_time(target) for target in found]
        return bool(page_time and any(t and t > page_time + 1 for t in times))

    def check_references(self, folder: Path) -> None:
        for child in self.children(folder):
            if child.is_dir() and not foreign(child) and self.has_markdown(child):
                self.rep.error(self.r(child), "references/ does not nest")
            elif child.is_file() and child.suffix == ".md":
                self.check_page(child)
                linkers = self.inbound.get(child, set()) - {child}
                if not linkers:
                    self.rep.error(self.r(child), "no page links to this reference; link it from the page that needs it, or remove it with the owner's yes")

    # -- kind folders

    def check_legacy(self, folder: Path) -> None:
        index = folder / "index.md"
        if not index.is_file() or "unverified" not in read(index).lower():
            self.rep.error(self.r(index), "legacy/ needs an index.md that says its pages are unverified and not current")
        count = sum(1 for _ in folder.rglob("*.md")) - (1 if index.is_file() else 0)
        self.rep.warn(self.r(folder), f"{count} unverified page(s) in quarantine; when one is touched, check it and move it into an area or delete it with the owner's yes")

    def check_decisions(self, folder: Path) -> None:
        records: dict[Path, tuple[str, Path | None]] = {}
        for page in sorted(folder.glob("*.md")):
            if page.name == "index.md":
                continue
            where = self.r(page)
            if not DATE_NAME_RE.match(page.name):
                self.rep.warn(where, "name decisions `YYYY-MM-DD-short-title.md` so parallel agents never collide on a number")
            front, _ = split_frontmatter(read(page))
            if usable_description(front) is None:
                self.rep.error(where, "needs frontmatter with a one-line `description:`")
            status = str(front.get("status", "")).lower()
            replaced_by = front.get("superseded_by")
            target = resolve(page.parent, replaced_by) if isinstance(replaced_by, str) and replaced_by else None
            if target is not None and case_slip(self.root, page.parent, replaced_by, self.listings):
                self.rep.error(where, f"`superseded_by: {replaced_by}` differs in letter case from the record's real name; match it exactly")
                target = None
            records[page] = (status, target)
            if status not in ("accepted", "superseded"):
                self.rep.error(where, "needs `status: accepted` or `status: superseded`")
            elif status == "accepted" and replaced_by:
                self.rep.error(where, "has `superseded_by:` but its status is not `superseded`")
        for page, (status, target) in records.items():
            if status != "superseded":
                continue
            if target is None or target == page or target not in records:
                self.rep.error(self.r(page), "is superseded, so `superseded_by:` must name the other decision record that replaced it")
                continue
            seen = {page}
            while target in records and records[target][0] == "superseded" and target not in seen:
                seen.add(target)
                target = records[target][1]
            if target in seen or target not in records or records[target][0] != "accepted":
                self.rep.error(self.r(page), "its chain of `superseded_by` never reaches an accepted record")
                continue
            for source in sorted(self.inbound.get(page, ())):
                if (source == self.cfg.entry or self.is_current_page(source)) and folder not in source.parents and source not in self.inbound.get(target, ()):
                    self.rep.warn(self.r(source), f"links to {self.r(page)}, which {target.name} has replaced; if this line says how things are now, bring it in line with the new decision and link that one")

    def check_sources(self, folder: Path) -> None:
        manifest_path = folder / "manifest.json"
        files = [p for p in sorted(folder.rglob("*"))
                 if p.is_file() and p != manifest_path and not p.name.startswith(".")]
        manifest = load_manifest(manifest_path)
        if manifest is None:
            self.rep.error(self.r(manifest_path), 'must be JSON of the form {"files": {"<name>": {"origin": ..., "retrieved": ..., "sha256": ...}}}')
            return
        if files and not manifest_path.is_file():
            self.rep.error(self.r(manifest_path), "missing; pin each source with `kb.py pin <file> --origin <where it came from>`")
            return
        for path in files:
            name = path.relative_to(folder).as_posix()
            entry = manifest.get(name)
            if not entry:
                self.rep.error(self.r(path), "not in manifest.json; pin it with `kb.py pin`")
            elif (hashlib.sha256(path.read_bytes()).hexdigest() != entry.get("sha256")
                  and not same_but_line_endings(path.read_bytes(), entry.get("sha256"), path.name)):
                self.rep.error(self.r(path), "differs from its pinned hash; sources are never edited. Restore it, or re-pin if you fetched a new version on purpose")
            elif not entry.get("origin"):
                self.rep.warn(self.r(path), "pinned without an origin; record where it came from")
        for name in manifest:
            if not (folder / name).is_file():
                self.rep.error(self.r(manifest_path), f"lists `{name}`, which is not in the folder")

    def check_generated(self, folder: Path) -> None:
        for page in sorted(folder.rglob("*")):
            if not page.is_file():
                continue
            head = "\n".join(read(page).splitlines()[:8]).lower()
            if "generated by" not in head and self.r(page) not in self.cfg.generated:
                self.rep.warn(self.r(page), "should open with a line `Generated by <command>; do not edit`, or be listed with its command under `generated` in kb.json")

    def check_generated_commands(self) -> None:
        for name, command in self.cfg.generated.items():
            target = self.root / name
            if not target.is_file():
                self.rep.error(name, "is listed under `generated` in kb.json but does not exist")
            elif self.run_generated:
                done = subprocess.run(command, shell=True, cwd=self.root, capture_output=True, text=True, timeout=300)
                if done.returncode != 0:
                    self.rep.error(name, f"its command failed: `{command}`")
                elif done.stdout != read(target):
                    self.rep.error(name, f"differs from what `{command}` prints; regenerate it, never edit it by hand")

    def check_log(self, folder: Path) -> None:
        for page in sorted(folder.rglob("*.md")):
            _, body = split_frontmatter(read(page))
            first = next((line for line in body.splitlines() if line.strip() and not line.startswith("#")), "")
            if "dated record" not in first.lower():
                self.rep.warn(self.r(page), "should open with `Dated record; not current.` so nobody cites it as how things are now")
            if not DATE_NAME_RE.match(page.name):
                self.rep.warn(self.r(page), "name log files `YYYY-MM-DD-short-title.md`")

    def check_acceptance_runs(self, folder: Path) -> None:
        limit = self.cfg.thresholds["review_days"]
        dates = []
        for page in (folder.glob("*-acceptance.md") if folder.is_dir() else []):
            if not page.is_file() or not re.fullmatch(r"\d{4}-\d{2}-\d{2}-acceptance\.md", page.name):
                continue
            try:
                when = dt.date.fromisoformat(page.name[:10])
            except ValueError:
                continue
            if when > self.today:
                self.rep.warn(self.r(page), "is dated in the future; name a record for the day of the run")
            else:
                dates.append(when)
        if not dates:
            self.rep.warn(self.r(folder), "acceptance cases exist but no run is recorded; run them and record it as `log/YYYY-MM-DD-acceptance.md`")
        elif (self.today - max(dates)).days > limit:
            self.rep.warn(self.r(folder), f"the last recorded acceptance run was {max(dates).isoformat()}, more than {limit} days ago; a review is due")

    # -- plans

    def check_plans(self) -> None:
        plans = self.cfg.plans
        if not plans.is_dir():
            if not self.cfg.entry.is_file() or f"{self.r(plans)}/" not in read(self.cfg.entry):
                self.rep.warn(self.r(plans), "no plans folder, and the entry file does not name one; work in progress and handoffs have no home every tool can read")
            return
        for place in (plans / "backlog.md", plans / "backlog", plans / "to-ask"):
            files = [place] if place.is_file() else self.item_files(place)
            if sum(len(path.read_bytes()) for path in files) > self.cfg.caps["backlog"]:
                self.rep.warn(self.r(place), "over its cap; close or drop items with the owner")
        old_list = plans / "friction.md"
        notes = [old_list] if old_list.is_file() else []
        notes += self.item_files(plans / "friction")
        if sum(len(path.read_bytes()) for path in notes) > self.cfg.caps["backlog"]:
            self.rep.warn(self.r(notes[0] if len(notes) == 1 else plans / "friction"), "over its cap; turn what happened twice into a rule or a check, tell the owner how often they had to repeat themselves, and delete the notes that led to a fix or never came back")
        folders = [plans / kind for kind in ITEM_FOLDERS]
        for path in (p for folder in folders for p in self.item_files(folder) if not self.item_text(p)):
            self.rep.warn(self.r(path), "says nothing; write the item in it, or delete it")
        limit = self.cfg.thresholds["stale_plan_days"] * 86400
        for plan in sorted(plans.rglob("*.md")):
            if plan.name in ("backlog.md", "friction.md") or any(folder in plan.parents for folder in folders):
                continue
            first = next((line for line in read(plan).splitlines() if line.strip() and not line.startswith("#")), "")
            if "working plan" not in first.lower():
                self.rep.warn(self.r(plan), "should open with `Working plan, not current behaviour.`")
            stamp = self.clock.changed(plan)
            if stamp and time.time() - stamp > limit:
                days = int((time.time() - stamp) // 86400)
                self.rep.warn(self.r(plan), f"untouched for {days} days; finish it, or give each open action a file in {self.r(plans)}/backlog/ and delete it. A plan that is waiting on something says what and until when")

    # -- set-up left open, the owner's words where no agent follows them, open questions

    def check_setup(self) -> None:
        for name in SETUP_PLANS:
            plan = self.cfg.plans / name
            if plan.is_file():
                self.rep.warn_unrecorded(self.r(plan), f"set-up is still open. Finish its steps, give each question still open a file in {self.r(self.cfg.plans)}/to-ask/, and delete it; recording what the owner decides never waits for this. If this plan is about the product and not about setting up the knowledge base, rename it")
        if not self.cfg.entry.is_file():
            return
        headings = 0
        for line in visible_lines(read(self.cfg.entry)):
            headings += bool(re.match(r"^#{1,6}\s", line))
            if headings > 1:
                break  # only what stands under the title speaks for the whole file
            if PROVISIONAL_RE.search(line) and not ENTRY_RE.match(line):
                self.rep.warn_unrecorded(self.r(self.cfg.entry), f"calls itself provisional, so an agent may discount every line in it. Record what the owner has already decided, give each question still open a file in {self.r(self.cfg.plans)}/to-ask/, and remove the line")
                break

    def check_owner_words(self, has_rules: bool) -> None:
        log = self.cfg.kb / "log"
        stray = [page.name for page in (sorted(self.walk_files(log)) if log.is_dir() else [])
                 if page.suffix == ".md" and OWNER_RECORD_RE.match(page.name)
                 and not any(map(self.is_current_page, self.inbound.get(page, ())))]
        if stray:
            names = ", ".join(stray[:3]) + (f" and {len(stray) - 3} more" if len(stray) > 3 else "")
            self.rep.warn_unrecorded(self.r(log), f"{len(stray)} record(s) of the owner's words that no page in an area, and no decision, links to ({names}). A link from {self.r(self.cfg.entry)} is not enough: agents are told nothing in log/ is current. Put each decision that still holds on the rules page, or on the page that describes the subject, and link the record there")
        friction, folder = self.cfg.plans / "friction.md", self.cfg.plans / "friction"
        notes = [path for path in self.item_files(folder) if self.item_text(path)]
        noted = len(self.list_items(friction)) + len(notes)
        if noted >= UNRULED_CORRECTIONS and not has_rules:
            self.rep.warn(self.r(folder if notes else friction), f"{noted} mistake(s) noted here and no rule on any rules page. Agents are not told to follow these notes: move each one that is the owner's decision to the rules page; if none is, leave them")
        self.rep.questions += self.list_items(self.cfg.plans / "backlog.md", under="to ask")
        self.rep.questions += [f"{self.r(path)}: {text}" for path in self.item_files(self.cfg.plans / "to-ask") if (text := self.item_text(path))]

    def is_current_page(self, page: Path) -> bool:
        """True for a page in an area or a decision in force: not an index, a plan or a replaced decision."""
        return (self.cfg.kb in page.parents and self.cfg.plans not in page.parents and page.name != "index.md"
                and str(split_frontmatter(read(page))[0].get("status")).strip().lower() != "superseded")

    @staticmethod
    def item_files(folder: Path) -> list[Path]:
        """The files of an item folder in plans/, one for each item."""
        return [path for path in sorted(folder.rglob("*.md")) if path.is_file() and not path.is_symlink() and path.name not in ("README.md", "index.md")]

    @staticmethod
    def item_text(path: Path) -> str:
        """What an item says, on one line; its heading only when there is nothing else."""
        _, body = split_frontmatter(read(path))
        lines = [line for line in visible_lines(body, mask_inline=False) if line.strip()]
        plain = [ITEM_RE.sub("", line) for line in lines if not re.match(r"^#{1,6}\s", line)]
        return norm(" ".join(plain or [line.lstrip("#") for line in lines]))

    @staticmethod
    def list_items(path: Path, under: str | None = None) -> list[str]:
        """The list items of a file, wrapped lines joined; only those below a heading that starts or ends with `under`, if given."""
        items: list[str] = []
        if not path.is_file():
            return items
        section, item_open, gap = 0, False, False  # section: the level of the `under` heading we are below
        text = read(path).lstrip("\ufeff")
        for line, whole in zip(visible_lines(text), visible_lines(text, mask_inline=False)):
            heading = re.match(r"^(#{1,6})\s+(.*)$", line)
            if heading:
                level, item_open = len(heading.group(1)), False
                name = " ".join(re.sub(r"\W+", " ", whole).lower().split())
                if under and re.search(rf"^{under}\b|\b{under}$", name):
                    section = min(level, section or level)
                elif level <= section:
                    section = 0
            elif (under and not section) or BREAK_RE.match(line):
                item_open = False
            elif ITEM_RE.match(line):
                items.append(norm(ITEM_RE.sub("", whole)))
                item_open, gap = True, False
            elif not line.strip():
                gap = True
            elif item_open and (not gap or whole.startswith(("  ", "\t"))):
                items[-1] += " " + norm(whole)
            else:
                item_open = False
        return [item for item in items if item]

    # -- rule IDs

    def check_ids(self) -> bool:
        """Check rule IDs and red lines; False when no rules page defines a rule."""
        if not self.cfg.prefixes:
            return True  # without IDs the script cannot tell
        alt = "|".join(re.escape(p) for p in self.cfg.prefixes)
        cite_re = re.compile(rf"(?<![\w\-])((?:{alt})-{RULE_NAME})")
        define_re = re.compile(rf"^(#{{1,6}})\s+((?:{alt})-{RULE_NAME})")
        misnamed_re = re.compile(rf"^#{{1,6}}\s+((?:{alt})-[\w\-]*)")
        defined: dict[str, list[Path]] = {}
        red_lines: set[str] = set()
        statements: dict[str, str] = {}  # a rule's `Rule:` line, the owner's wording
        sourced: set[str] = set()
        ended: dict[str, str] = {}  # rules whose named last day is over
        chosen: dict[Path, list[str]] = {}  # rules whose Source says that an agent chose them
        cited: dict[str, set[Path]] = {}
        cited_in_history: dict[str, set[Path]] = {}
        pages = self.kb_markdown()
        page_set = set(pages)
        others: list[Path] = []
        if self.cfg.entry.is_file():
            others.append(self.cfg.entry)
        if self.cfg.plans.is_dir():
            others += sorted(self.cfg.plans.rglob("*.md"))
        for plain in self.cfg.exclude:
            if not os.path.exists(self.root / plain):
                self.rep.warn("kb.json", f"`exclude` entry `{plain}` does not exist; an entry is the path of a file or folder, read from the project root")
        for pattern in self.cfg.id_scan:
            found = expand(self.root, pattern)
            if not found:
                self.rep.warn("kb.json", f"`id_scan` entry `{pattern}` does not exist; fix the path (it is read from the project root) or remove it")
            else:
                others += files_under(found)
        decisions = self.cfg.kb / "decisions"
        done: set[Path] = set()
        for path in pages + others:
            if path in done:
                continue
            done.add(path)
            try:
                if not is_text(path.read_bytes()):
                    continue
                text = read(path)
            except OSError:
                continue
            # comments, fenced examples and inline code neither define nor cite a rule
            lines = visible_lines(text) if path.suffix == ".md" else text.splitlines()
            raw = visible_lines(text, mask_inline=False) if path.suffix == ".md" else lines
            is_page = path in page_set
            is_rules_page = (is_page and (path.name == "rules.md" or path.name.startswith("rules-"))
                             and path.parent in self.owner_areas)
            bucket = cited_in_history if decisions in path.parents else cited
            current, depth = None, 0
            for line, whole in zip(lines, raw):
                match = define_re.match(line) if is_page else None
                if match and is_rules_page:
                    current, depth = match.group(2), len(match.group(1))
                    defined.setdefault(current, []).append(path)
                    continue
                if match and decisions in path.parents:
                    match = None  # a decision record is history; its heading is a citation
                if match:
                    self.rep.error(self.r(path), f"has a heading that starts with {match.group(2)}; rules are defined only on a rules page (`rules.md` or `rules-<subject>.md`) in an area whose authority is owner. Reword the heading or move the rule")
                    current = None
                    continue
                misnamed = misnamed_re.match(line) if is_rules_page else None
                if misnamed:
                    self.rep.error(self.r(path), f"has a heading that starts with {misnamed.group(1)}, which is not a rule ID, so what follows counts as no rule. After the prefix comes a number, or two or more lower-case words joined by hyphens (`{self.cfg.prefixes[0]}-refund-approval`)")
                    current = None
                heading = re.match(r"^(#{1,6})\s", line)
                if heading and len(heading.group(1)) <= depth:
                    current = None  # a deeper heading is still part of the rule
                if current and re.match(r"(?i)^\W*red line\W+yes", line.strip()):
                    red_lines.add(current)
                stated = re.match(r"(?i)^[\s*_]*rule[\s*_]*:[\s*_]*(.+)$", whole) if current else None
                if stated:
                    statements.setdefault(current, stated.group(1))
                if current and re.match(r"(?i)^[\s*_]*source[\s*_]*:[\s*_]*\S", whole):
                    sourced.add(current)
                    if re.match(r"(?i)^[\s*_]*source[\s*_]*:[\s*_]*(?:an? |the )?agent\b", whole):
                        chosen.setdefault(path, []).append(current)
                last = re.match(r"(?i)^[\s*_]*until[\s*_]*:[\s*_]*(?:until |through )?(\d{4}-\d{2}-\d{2})[\s.*_]*$", whole) if current else None
                if last and last.group(1) < self.today.isoformat():
                    ended[current] = last.group(1)
                for found_id in cite_re.findall(line):
                    bucket.setdefault(found_id, set()).add(path)
        for rule, places in sorted(defined.items()):
            if len(places) > 1:
                self.rep.error(self.r(places[0]), f"{rule} is defined {len(places)} times ({', '.join(self.r(p) for p in places)}); one home for each rule")
        nameless: dict[Path, list[str]] = {}
        for rule in sorted(set(statements) - sourced):
            nameless.setdefault(defined[rule][0], []).append(rule)
        for path, rules in sorted(nameless.items()):
            self.rep.warn(self.r(path), f"{', '.join(rules[:8])}{f' and {len(rules) - 8} more' if len(rules) > 8 else ''}: no `Source:` line, so nobody can tell whether the owner said it. Look in git's history or ask them; never guess")
        for path, rules in sorted(chosen.items()):
            self.rep.warn(self.r(path), f"{', '.join(rules[:8])}{f' and {len(rules) - 8} more' if len(rules) > 8 else ''}: an agent chose this, and the rules page holds only what the owner decided. Ask the owner, or move it to the page about that subject")
        for rule, day in sorted(ended.items()):
            self.rep.warn(self.r(defined[rule][0]), f"{rule} held until {day}, which is over. Tell the owner in one line, then take it out with whatever cites it, or write the new day they name")
        for rule, places in sorted(cited.items()):
            if rule not in defined:
                where = sorted(places)
                listing = ", ".join(self.r(p) for p in where[:8]) + (f" and {len(where) - 8} more" if len(where) > 8 else "")
                self.rep.error(self.r(where[0]), f"{rule} is cited but no rules page defines it (cited in: {listing}). Fix the ID, or ask the owner whether the rule was withdrawn. If `{rule.split('-')[0]}-` means something else in this project, change `rule_prefixes` in kb.json")
        for rule, places in sorted(cited_in_history.items()):
            if rule not in defined:
                self.rep.warn(self.r(sorted(places)[0]), f"cites {rule}, which is no longer defined; a decision record is history and stays as written")
        red_items: dict[str, list[str]] = {}  # what each item under `Red lines` says after its leading ID
        lead_re = re.compile(rf"^\s*[-*+]\s+[*_]*((?:{alt})-{RULE_NAME})[\s:*_]*(.*)$")
        in_section = 0  # the level of the `Red lines` heading we are under
        entry_text = read(self.cfg.entry) if self.cfg.entry.is_file() else ""
        seen, raw = visible_lines(entry_text), visible_lines(entry_text, mask_inline=False)
        for number, line in enumerate(seen):
            heading = re.match(r"^(#{1,6})\s+(.*)$", line)
            if heading:
                level = len(heading.group(1))
                if re.search(r"\bred lines?\b", heading.group(2).lower()):
                    in_section = min(level, in_section) if in_section else level
                elif in_section and level <= in_section:
                    in_section = 0  # a deeper heading stays inside the section
            elif in_section and ENTRY_RE.match(line):
                item, after = raw[number], number + 1
                while after < len(seen) and seen[after].strip() and not ENTRY_RE.match(seen[after]) and not seen[after].startswith("#"):
                    item += " " + raw[after]  # an item wrapped onto more lines
                    after += 1
                lead = lead_re.match(item)
                if lead:
                    red_items.setdefault(lead.group(1), []).append(norm(lead.group(2)))
        for rule in sorted(red_lines):
            entry, home = self.r(self.cfg.entry), self.r(defined[rule][0])
            stated = norm(statements.get(rule, ""))
            if not stated:
                self.rep.error(home, f"{rule} is marked a red line, so its entry needs a `Rule:` line: the one statement the entry file repeats word for word")
            elif rule not in red_items:
                self.rep.error(entry, f"{rule} is marked a red line but no item under the `Red lines` heading of the entry file starts with its ID; add `- {rule}: ` and the `Rule:` line from {home}, word for word")
            elif any(said != stated and not said.startswith(stated + " Enforced by") for said in red_items[rule]):
                self.rep.error(entry, f"the red line {rule} does not repeat the `Rule:` line of {home} word for word (only `Enforced by ...` may follow it). The rules page is the owner's wording: copy it here. If this file has the wording the owner wants, ask the owner to change the rules page")
        return bool(defined)


# ---------------------------------------------------------------- commands

def checker_for(args: argparse.Namespace) -> Checker:
    checker = Checker(Path(args.root), worker=args.worker, ancestors=not args.skip_ancestors,
                   run_generated=args.run_generated)
    checker.brief = args.hook
    return checker


def make_page(checker: Checker, rep: Report) -> str:
    """Make the page for people anew when the project has `kb_page.py` beside this
    script; what to print about it, or "". A fault there never touches the check."""
    beside = Path(__file__).resolve().parent
    if checker.retired or not (beside / "kb_page.py").is_file() or checker.root not in beside.parents:
        return ""  # the skill's own copy checks other projects and writes nothing in them
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(beside))
        sys.modules.setdefault("kb", sys.modules[__name__])  # this script, whatever the project calls it
        import kb_page
        checker.rep = copy.deepcopy(rep)  # the check is over: what reading for the page meets no longer counts
        return f"Page for people: {rel(kb_page.make(checker, rep), checker.root)} (made anew just now; it is not for agents to read or edit)"
    except Exception as problem:
        return f"The page for people could not be made ({type(problem).__name__}: {problem})"


def print_for_hook(args: argparse.Namespace) -> None:
    """What a session needs at its start, cut short; nothing when there is nothing to say."""
    try:  # the tool that reads this expects UTF-8, whatever the console uses
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError, OSError):
        pass
    try:
        checker = checker_for(args)
        rep = checker.run()
        make_page(checker, rep)
    except Exception as problem:  # a fault in this script must not get in the way of the session
        print(f"The knowledge base check could not run ({type(problem).__name__}: {problem}). Run it by hand before you finish.")
        return
    found = [(title, items) for title, items in (
        ("ERRORS", rep.errors), ("WARNINGS", rep.unrecorded), ("TO ASK", rep.questions)) if items]
    if found:
        print("Knowledge base check, run at the start of the session. The user's task comes first: act on a line only where the task touches it.")
    for title, items in found:
        print(title)
        for item in items[:HOOK_ITEMS]:
            print(f"  {item if len(item) <= HOOK_WIDTH else item[:HOOK_WIDTH - 3] + '...'}")
        if len(items) > HOOK_ITEMS:
            print(f"  and {len(items) - HOOK_ITEMS} more; run the check to see them")
    others = len(rep.warnings) - len(rep.unrecorded)
    if found and others:
        print(f"{others} other warning(s); run the check to see them")


def cmd_check(args: argparse.Namespace) -> int:
    if args.hook:
        print_for_hook(args)
        return 0
    checker = checker_for(args)
    rep = checker.run()
    if checker.retired:
        print("This project is retired: only competing instruction files were checked.")
    for title, items in (("ERRORS", rep.errors), ("WARNINGS (each asks for a look; none blocks)", rep.warning_lines()),
                         ("TO ASK (raise one when the work reaches it)", rep.questions)):
        if items:
            print(f"{title}")
            for item in items:
                print(f"  {item}")
            print()
    to_ask = f", {len(rep.questions)} to ask" if rep.questions else ""
    print(f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s){to_ask}. kb.py {__version__}")
    page = make_page(checker, rep)
    if page:
        print(page)
    print(NOT_CHECKED)
    failed = bool(rep.errors) or (args.strict and bool(rep.warnings))
    return 1 if failed else 0


def load_config(root: Path) -> Config | None:
    """Settings for a command that writes; None (after saying why) when kb.json is unusable."""
    report = Report()
    cfg = Config(root, report)
    if report.errors:
        for item in report.errors:
            print(item)
        print("Fix kb.json first; nothing was changed.")
        return None
    return cfg


def title_of(page: Path) -> str:
    """The page's own title when it has one that fits in a link, otherwise the words of its file name."""
    for line in visible_lines(split_frontmatter(read(page))[1], mask_inline=False):
        found = re.match(r"^#\s+(.+?)\s*#*$", line)
        if found and len(found.group(1)) <= 80 and not re.search(r"[\[\]<>`]", found.group(1)):
            return found.group(1)
        if line.strip():
            break
    return page.stem.replace("-", " ").capitalize()


def cmd_sync_index(args: argparse.Namespace) -> int:
    root = Path(str(Path(args.root).resolve()))
    cfg = load_config(root)
    if cfg is None:
        return 2
    changes = by_hand = 0
    walker = Checker(root)
    indexes = [p for p in walker.walk_files(cfg.kb) if p.name == "index.md"] if cfg.kb.is_dir() else []
    for index in indexes:
        folder = index.parent
        parts = folder.relative_to(cfg.kb).parts
        if not parts or parts[0] in KIND_DIRS + ("legacy",) or "references" in parts or cfg.excluded(index):
            continue
        if index.is_symlink() or root not in Path(str(index.resolve())).parents:
            print(f"{rel(index, root)}: is a link out of this folder; left alone")
            continue
        with index.open(encoding="utf-8", newline="") as handle:
            text = handle.read()
        lines = text.splitlines(keepends=True)
        updated = list(lines)
        listed = set()
        groups: list[list[tuple[int, str]]] = [[]]  # the pages listed, by line; a heading starts a new group
        inserts: list[tuple[int, bool, str]] = []  # the line to go before, whether that is only for want of a group, the text
        entries, seen = index_entries(folder, text), visible_lines(text)
        for entry in entries:
            dest = entry.dest
            if groups[-1] and any(re.match(r"^#{1,6}\s", line) for line in seen[groups[-1][-1][0]:entry.line]):
                groups.append([])
            if dest.parent != folder or dest.suffix != ".md" or is_index(dest) or not dest.is_file():
                continue
            listed.add(dest)
            groups[-1].append((entry.line, dest.stem))
            if cfg.excluded(dest):
                continue
            description = usable_description(split_frontmatter(read(dest))[0])
            if description is None or norm(entry.tail) == norm(description):
                continue
            if not entry.plain:
                by_hand += 1
                print(f"{rel(index, root)}: line for {dest.name} holds another link or a comment; correct it by hand")
                continue
            body = lines[entry.line].rstrip("\r\n")
            ending = lines[entry.line][len(body):]
            updated[entry.line] = f"{body[:entry.end]}: {description}{ending}"
            changes += 1
            print(f"{rel(index, root)}: line for {dest.name} updated")
        newline = "\r\n" if text.count("\r\n") * 2 > text.count("\n") else "\n"
        for page in sorted(folder.glob("*.md")):
            if page in listed or page.name in ("index.md", "README.md") or cfg.excluded(page):
                continue
            description = usable_description(split_frontmatter(read(page))[0])
            if description is None:
                by_hand += 1
                print(f"{rel(page, root)}: has no one-line description, so it was not added")
                continue
            title = title_of(page)
            line = f"- [{title}]({page.name}): {description}{newline}"
            place = place_in_index(page.stem, groups, seen)
            if place is not None:
                tried = [text.rstrip("\r\n") for text in lines]
                tried.insert(place, line.rstrip("\r\n"))
                if not any(entry.dest == page for entry in index_entries(folder, "\n".join(tried))):
                    place = None  # it would stand inside a comment or a code block
            inserts.append((len(lines) if place is None else place, place is None, line))
            changes += 1
            print(f"{rel(index, root)}: {page.name} added " + ("at the end; move the line to where it belongs" if place is None else "in the order of the file names; move it if another group suits a reader better"))
        if any(place == len(lines) for place, *_ in inserts) and updated and not updated[-1].endswith(("\n", "\r")):
            updated[-1] += newline
        for place, _, line in reversed(sorted(inserts, key=lambda insert: insert[:2])):  # bottom up; pages with one place keep their order
            updated.insert(place, line)
        if args.write and updated != lines:
            with index.open("w", encoding="utf-8", newline="") as handle:
                handle.write("".join(updated))
    verb = "made" if args.write else "needed (run with --write to make them)"
    print(f"{changes} change(s) {verb}; {by_hand} to correct by hand.")
    if args.write:
        return 1 if by_hand else 0
    return 1 if changes or by_hand else 0


def cmd_pin(args: argparse.Namespace) -> int:
    root = Path(str(Path(args.root).resolve()))
    cfg = load_config(root)
    if cfg is None:
        return 2
    folder = cfg.kb / "sources"
    given = Path(args.file)
    target = Path(str((given if given.is_absolute() else root / given).resolve()))
    if not target.is_file() or folder not in target.parents:
        print(f"{args.file} is not a file under {rel(folder, root)}/ (give the path from the project root)")
        return 1
    manifest_path = folder / "manifest.json"
    unresolved = given if given.is_absolute() else root / given
    if manifest_path.is_symlink() or unresolved.is_symlink() or folder.is_symlink():
        print("a link stands where a file is expected; pin works only on real files in this project")
        return 1
    files = load_manifest(manifest_path)
    if files is None:
        print(f"{rel(manifest_path, root)} is malformed; repair it before pinning")
        return 1
    name = target.relative_to(folder).as_posix()
    previous = files.get(name, {})
    files[name] = {
        "origin": args.origin or previous.get("origin", ""),
        "retrieved": dt.date.today().isoformat(),
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }
    manifest_path.write_text(json.dumps({"files": files}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"pinned {name}")
    return 0


def cmd_reviewed(args: argparse.Namespace) -> int:
    """Record that a page was read against what it tracks and needs no change."""
    root = Path(str(Path(args.root).resolve()))
    cfg = load_config(root)
    if cfg is None:
        return 2
    status = 0
    for name in args.pages:
        given = Path(name)
        page = Path(str((given if given.is_absolute() else root / given).resolve()))
        if not page.is_file() or cfg.kb not in page.parents:
            print(f"{name}: not a page under {rel(cfg.kb, root)}/ (give the path from the project root)")
            status = 1
            continue
        unresolved = given if given.is_absolute() else root / given
        between = [parent for parent in page.parents if cfg.kb in parent.parents]
        if unresolved.is_symlink() or any(foreign(parent) for parent in between) or cfg.excluded(page):
            print(f"{name}: is not a page this project owns (a link, another repository, or excluded in kb.json)")
            status = 1
            continue
        top = page.relative_to(cfg.kb).parts[0]
        if top in KIND_DIRS + ("legacy",) or page.name == "index.md" or page.suffix != ".md" or page.parent == cfg.kb:
            print(f"{name}: only a page in an area can be marked reviewed")
            status = 1
            continue
        with page.open(encoding="utf-8", newline="") as handle:
            text = handle.read()
        tracks = split_frontmatter(text)[0].get("tracks")
        tracks = [tracks] if isinstance(tracks, str) else tracks
        if not tracks:
            print(f"{name}: has no `tracks:`, so there is nothing to review it against")
            status = 1
            continue
        matches: list[Path] = []
        entries = [Tracked(root, str(item)) for item in tracks]
        for item, entry in zip(tracks, entries):
            found = entry.found()
            if not found:
                print(f"{name}: tracks `{item}`, which does not exist; fix that first")
                matches = []
                break
            matches += found
        if not matches:
            status = 1
            continue
        if any(m == page or m in page.parents for m in matches):
            print(f"{name}: tracks itself; name the code or source the page describes, then run this again")
            status = 1
            continue
        try:
            digest = tracks_digest(root, [p for entry in entries for p in entry.files(strict=True)])
        except OSError as exc:
            print(f"{name}: a file it tracks could not be read ({exc.filename}); nothing was changed")
            status = 1
            continue
        lines = text.splitlines(keepends=True)
        close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
        ending = lines[0][len(lines[0].rstrip("\r\n")):] or "\n"
        kept = [line for line in lines[1:close] if not re.match(r"reviewed\s*:", line)]
        lines = [lines[0], *kept, f"reviewed: {digest}{ending}", *lines[close:]]
        with page.open("w", encoding="utf-8", newline="") as handle:
            handle.write("".join(lines))
        print(f"{rel(page, root)}: recorded as reviewed against what it tracks ({digest})")
    return status


def cmd_inventory(args: argparse.Namespace) -> int:
    """List every agent-facing file so each can be given a destination."""
    root = Path(str(Path(args.root).resolve()))
    cfg = Config(root)
    checker = Checker(root)
    instruction_names = {"AGENTS.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md", "AGENTS.override.md",
                         "copilot-instructions.md", ".cursorrules", ".windsurfrules"}
    instruction, markdown = [], []
    for path in checker.walk_files(root, everything=True):
        parts = path.relative_to(root).parts
        tool_dir = len(parts) > 1 and parts[0] in (".claude", ".agents", ".agent", ".cursor", ".codex", ".gemini", ".github")
        if cfg.excluded(path) and path.name not in instruction_names and not tool_dir:
            continue
        if path.name in instruction_names or (tool_dir and path.suffix in (".md", ".mdc", ".toml", ".json")):
            instruction.append(path)
        elif (path.suffix.lower() in (".md", ".mdx", ".rst", ".txt", ".pdf", ".doc", ".docx", ".odt", ".rtf")
              and path.name.lower() not in ("license.md", "license.txt", "cmakelists.txt", "robots.txt")
              and not re.fullmatch(r"requirements[\w.\-]*\.txt", path.name.lower())):
            markdown.append(path)
    print("INSTRUCTION AND TOOL FILES (each tool may load these; move what must hold into AGENTS.md. Settings that enforce something, and skills, stay)")
    for path in instruction:
        print(f"  {len(path.read_bytes()):>8} bytes  {rel(path, root)}")
    print("\nDOCUMENTS (give each a destination: entry file, rules page, an area, plans/, legacy/, or delete with the owner's yes)")
    for path in markdown:
        depth = len(path.relative_to(root).parts) - 1
        inside = "kb" if cfg.kb in path.parents else ("plans" if cfg.plans in path.parents else "-")
        print(f"  {len(path.read_bytes()):>8} bytes  depth {depth}  {inside:<5}  {rel(path, root)}")
    print(f"\n{len(instruction)} instruction/tool file(s), {len(markdown)} document(s).")
    for item in checker.rep.warnings:
        print(item)
    print("Also look outside the repository: each tool's memory for this project, and instruction files in folders above this one.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a knowledge base against the knowledge-base-builder standard.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="report errors and warnings")
    check.add_argument("--root", default=".")
    check.add_argument("--worker", action="store_true", help="a page missing from its index is a warning (the integrating agent edits indexes)")
    check.add_argument("--strict", action="store_true", help="warnings also fail")
    check.add_argument("--skip-ancestors", action="store_true", help="do not look for instruction files above the project")
    check.add_argument("--run-generated", action="store_true", help="run the commands in kb.json `generated` and compare their output")
    check.add_argument("--hook", action="store_true", help="for a session-start hook: a short report, nothing when there is nothing to say, always exit 0")
    check.set_defaults(func=cmd_check)

    sync = sub.add_parser("sync-index", help="make index lines match page descriptions")
    sync.add_argument("--root", default=".")
    sync.add_argument("--write", action="store_true")
    sync.set_defaults(func=cmd_sync_index)

    pin = sub.add_parser("pin", help="record a source file's origin, date and hash")
    pin.add_argument("file")
    pin.add_argument("--origin", default="")
    pin.add_argument("--root", default=".")
    pin.set_defaults(func=cmd_pin)

    reviewed = sub.add_parser("reviewed", help="record that a page was read against what it tracks")
    reviewed.add_argument("pages", nargs="+")
    reviewed.add_argument("--root", default=".")
    reviewed.set_defaults(func=cmd_reviewed)

    inventory = sub.add_parser("inventory", help="list every agent-facing file")
    inventory.add_argument("--root", default=".")
    inventory.set_defaults(func=cmd_inventory)

    for stream in (sys.stdout, sys.stderr):
        try:  # a name the console's encoding lacks is shown escaped, never a crash
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError, OSError):
            pass
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
