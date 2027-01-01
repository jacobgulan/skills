#!/usr/bin/env python3
# /// script
# requires-python = ">=3.8"
# dependencies = []
# ///
"""Make one web page from which a person can read a knowledge base.

    python3 tools/kb_page.py              write kb-overview/index.html
    python3 tools/kb_page.py --open       write it and open it in the browser
    python3 tools/kb_page.py --site DIR   write DIR/index.html, to be put on a website

The page is built from the project's own files each time `kb.py check` runs,
so nobody edits it and it is never committed: its folder tells git to ignore
it, and two branches cannot clash over it. It is one file that loads nothing
from elsewhere. Copy this script beside `kb.py`; without it the check makes
no page.

All the text stands in the file as plain HTML, for a browser without scripts,
for printing and for search engines. SCRIPT, at the end, shows it one page at a
time, with the ring, the menu and the search.
"""

from __future__ import annotations

import sys

__version__ = "2.0.0"

sys.dont_write_bytecode = True  # leave no __pycache__ in the project's tools folder

import argparse
import base64
import datetime as dt
import hashlib
import html
import json
import os
import re
import subprocess
import tempfile
import textwrap
import time
import webbrowser
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402  the check script beside this one; that script passes itself on when it has another name

FOLDER = "kb-overview"
MARK = "<!-- made by kb_page.py; do not edit -->"
SHOWN = 10  # of a long list, how many items stand open before the rest folds away
DAYS_SHOWN = 8  # days with changes that are listed
WEEKS_SHOWN = 16
ABOUT_RULES = ("Decided", "Red line reworded", "Red line taken out", "Rule reworded", "Rule taken out")  # what changed, in the order of its weight
NOW = "now"  # stands for a date where git has not recorded a change yet
TEXT_LIMIT = 4_000_000  # characters of page text carried along; past this a page is listed without its text
PICTURE_LIMIT, PICTURES_LIMIT = 400_000, 4_000_000  # bytes of one picture, and of all of them
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}
FIELDS = {"rule", "why", "source", "until", "example", "examples", "ask the owner when", "red line"}
ANY_NAME = r"[A-Za-z0-9][\w\-]*"  # of a rule; also one the check does not accept, which a reader should still see
GENERIC_ROLES = {"owner", "team", "manager", "client", "customer", "lead", "treasurer", "editor", "designer", "developer", "administrator"}
MONTHS = "January February March April May June July August September October November December".split()
START_PAGES = ("purpose", "overview", "parts", "start")  # file names that come first in their folder


# ---------------------------------------------------------------- what the page shows

@dataclass
class Question:
    text: str
    who: str = ""  # the person who can answer, "" when the question does not say
    when: str = ""
    written: str = ""  # the question as it stands in its file
    more: str = ""  # what follows its first paragraph, such as the choices
    path: Path | None = None  # its file, when it has one of its own


@dataclass
class Rule:
    ident: str
    title: str
    page: Path
    fields: dict[str, str]
    body: str  # the whole entry, for one that is not written in fields
    more: str = ""  # what stands between or after the fields

    @property
    def statement(self) -> str:
        return self.fields.get("rule", "")

    @property
    def red(self) -> bool:
        return self.fields.get("red line", "").lower().startswith("yes")

    @property
    def date(self) -> str:
        found = re.search(r"\d{4}-\d{2}-\d{2}", self.fields.get("source", ""))
        return found.group(0) if found else ""


@dataclass
class Page:
    path: Path
    title: str
    description: str = ""  # what it holds
    when: str = ""  # when to read it
    date: str = ""  # the one in its name
    changed: str = ""  # the day of its last change
    old: str = ""  # why it may be out of date
    detail: bool = False  # it stands in references/
    replaced: bool = False  # a decision that a later one overruled
    by: Path | None = None  # that later one
    rules: list[Rule] = field(default_factory=list)
    rest: str = ""  # of a page with rules: what stands outside them
    also: str = ""  # words a reader may search for that the page itself does not use


@dataclass
class Area:
    title: str
    authority: str
    about: str
    pages: list[Page] = field(default_factory=list)
    parts: list["Area"] = field(default_factory=list)
    name: str = ""  # of its folder
    owner: str = ""  # who decides here, when that is not simply the owner


@dataclass
class Item:
    text: str
    title: str = ""
    date: str = ""
    repeated: bool = False
    path: Path | None = None  # its file, when it has one of its own


@dataclass
class Day:
    date: str
    changes: list[tuple[str, str, Path]]  # what happened, to what, the file


@dataclass
class Elsewhere:
    """Another knowledge base, as `other-knowledge-bases.md` describes it."""
    title: str
    answers: str
    start: str
    kept_by: str
    tool: str
    rest: str


@dataclass
class Overview:
    root: Path
    title: str
    intro: str
    start: list[Path]  # what a newcomer reads first
    questions: list[Question]
    never: list[str]
    limits: list[tuple[str, str]]
    rules: list[Page]  # the pages that hold rules; each also stands in its area
    decisions: list[Page]
    replaced: list[Page]
    plans: list[Page]
    backlog: list[Item]
    mistakes: list[Item]
    days: list[Day]
    weeks: list[tuple[str, int]]  # a Monday, and how many pages changed from then on
    areas: list[Area]
    elsewhere: tuple[Path, str, list[Elsewhere]] | None  # the page, what it says itself, its entries
    records: list[Page]
    files: list[tuple[str, list[Path]]]  # outside material and what a script builds: named, not shown
    unchecked: list[Page]
    errors: list[str]
    warnings: list[str]
    made: dt.datetime


# ---------------------------------------------------------------- reading the files

def words(name: str) -> str:
    """`2026-12-31-shared-phone.md` as `Shared phone`."""
    stem = re.sub(r"^\d{4}-\d{2}-\d{2}-?", "", re.sub(r"\.md$", "", name))
    text = re.sub(r"[-_]+", " ", stem).strip() or name
    return text[0].upper() + text[1:]


def dated(name: str) -> str:
    found = re.match(r"\d{4}-\d{2}-\d{2}", name)
    return found.group(0) if found else ""


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def heading(line: str) -> tuple[int, str] | None:
    """The level and the words of a heading; None for any other line."""
    found = re.match(r"^(#{1,6})(?:\s+(\S.*)|\s*)$", line)
    if not found:
        return None
    text = (found.group(2) or "").rstrip()
    bare = text.rstrip("#")
    return len(found.group(1)), bare.rstrip() if not bare or bare[-1].isspace() else text


def heading_of(body: str) -> str:
    found = next((found for found in map(heading, kb.visible_lines(body, mask_inline=False)) if found and found[0] == 1), None)
    return re.sub(r"[*_`]", "", found[1]) if found else ""


def for_people(description: object) -> str:
    """A description without its second half, which tells an agent when to open the page."""
    text = " ".join(description.split()) if isinstance(description, str) else ""
    return re.sub(r"\s*[;.]\s*(?:read|run|open|use|look|check)\b.*$", "", text.strip(), flags=re.I | re.S).rstrip(".")


def words_of(value: object) -> str:
    """A line or a list of words as one line."""
    return ", ".join(map(str, value)) if isinstance(value, list) else value if isinstance(value, str) else ""


def reading_time(description: object) -> str:
    """The half of a description that says when to open the page: `Read before changing a line`."""
    text = " ".join(description.split()) if isinstance(description, str) else ""
    found = re.search(r"[;.]\s*((?:read|use|look|check)\b.*)$", text, re.I)
    return capital(found.group(1).rstrip(".")) if found else ""


def shortened(text: str, most: int = 260) -> str:
    """Cut at a word, with a mark that something follows."""
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(",;:.") + " …"


def first_paragraph(body: str) -> str:
    """The first ordinary paragraph below the title."""
    taken: list[str] = []
    for line in kb.visible_lines(body, mask_inline=False):
        plain = line.strip()
        if re.match(r"^#{1,6}\s", plain):
            if taken:
                break
        elif not plain:
            if taken:
                break
        elif not re.match(r"(?i)^(\W*canary\b|working plan\b|dated record\b)", plain) or taken:
            taken.append(plain)
    return " ".join(taken)


def intro_of(body: str) -> str:
    """What stands between the title of the entry file and its first section."""
    kept: list[str] = []
    for line in kb.visible_lines(body, mask_inline=False):
        if re.match(r"^##", line) or (kept and re.match(r"^#\s", line)):
            break
        if not re.match(r"^#\s", line) and not re.match(r"(?i)^\W*canary\b", line):
            kept.append(line)
    return "\n".join(kept).strip()


def section_items(text: str, wanted: str) -> list[str]:
    """The list items below a heading that holds these words, wrapped lines joined."""
    items: list[str] = []
    level = 0
    for line in kb.visible_lines(text, mask_inline=False):
        found = heading(line)
        if found:
            depth, title = found
            if re.search(wanted, title, re.I):
                level = level or depth
            elif level and depth <= level:
                level = 0
        elif level and re.match(r"^\s{0,3}[-*+]\s+", line):
            items.append(re.sub(r"^\s*[-*+]\s+", "", line).strip())
        elif level and items and line.strip() and line.startswith((" ", "\t")):
            items[-1] += " " + line.strip()
    return items


def item_body(path: Path) -> str:
    """What a small file says, without its heading unless there is nothing else."""
    _, body = kb.split_frontmatter(kb.read(path))
    lines = kb.hide_comments(body).strip().splitlines()
    head = heading(lines[0]) if lines else None
    rest = "\n".join(lines[1:] if head else lines).strip()
    return rest or (head[1] if head else "")


def first_part(text: str) -> tuple[str, str]:
    """The first paragraph on one line, and what follows it."""
    lines = text.splitlines()
    end = next((i for i, line in enumerate(lines) if i and (not line.strip() or re.match(r"^\s*([-*+]\s|\d{1,3}[.)]\s|```|~~~|>|\|)", line))), len(lines))
    return re.sub(r"^\s*[-*+]\s+", "", " ".join(line.strip() for line in lines[:end])), "\n".join(lines[end:]).strip("\n")


def split_limit(item: str) -> tuple[str, str]:
    """`Do freely: edit pages` in its two parts; the first is empty when the item names none."""
    found = re.match(r"^[*_]*([A-Z][^:*_]{2,30})[*_]*:[*_]*\s+(\S.*)$", item, re.S)
    return (found.group(1), found.group(2)) if found else ("", item)


def split_question(text: str) -> Question:
    """`Owner, before sign-in is built: whose account ...?` in its three parts."""
    found = re.match(r"^([^\W\d_][^:,?!]{0,60}?)(?:,\s*([^:?!]{3,200}?))?:\s+(\S.*)$", text, re.S)
    if not found or len(found.group(1).split()) > 9:
        return Question(text)
    return Question(capital(found.group(3)), capital(found.group(1)), capital(found.group(2) or ""), text)


def known_people(questions: list[Question]) -> list[Question]:
    """Take the first words of a question for a person only when something else speaks for it."""
    times = Counter(q.who for q in questions if q.who)
    return [q if not q.who or q.when or times[q.who] > 1 or q.who.lower() in GENERIC_ROLES
            else Question(q.written) for q in questions]


def read_rules(path: Path, prefixes: list[str], text: str | None = None) -> tuple[list[Rule], str]:
    """The rules of a page (or of what it said once), and the text that belongs to none of them."""
    alt = "|".join(re.escape(prefix) for prefix in prefixes) or r"(?!)"
    start = re.compile(rf"^(#{{1,6}})\s+((?:{alt})-{ANY_NAME})\W*(.*)$")
    _, body = kb.split_frontmatter(kb.read(path) if text is None else text)
    rules: list[Rule] = []
    lines: list[str] = []
    rest: list[str] = []
    depth = 0

    def close() -> None:
        if rules and lines:
            rules[-1].body = "\n".join(lines).strip()
            rules[-1].fields, rules[-1].more = read_fields(lines)
        lines.clear()

    for line, visible in zip(kb.hide_comments(body).splitlines(), kb.visible_lines(body, mask_inline=False)):
        found = start.match(visible)
        other = re.match(r"^(#{1,6})\s", visible)
        if found:
            close()
            depth = len(found.group(1))
            rules.append(Rule(found.group(2), capital(found.group(3).strip()) or found.group(2), path, {}, ""))
        elif other and len(other.group(1)) <= depth:
            close()
            depth = 0
            rest.append(line)
        elif depth:
            lines.append(line)
        else:
            rest.append(line)
    close()
    return rules, "\n".join(rest)


def read_fields(lines: list[str]) -> tuple[dict[str, str], str]:
    """`Rule: ...`, `Source: ...` and the like, and the text that belongs to none of them.

    A line without a name goes on from the one before; after an empty line it stands on its own.
    In a list only the usual names count, since `- Default: 30` is an ordinary item."""
    fields: dict[str, str] = {}
    more: list[str] = []
    name = ""
    for line, visible in zip(lines, kb.visible_lines("\n".join(lines), mask_inline=False)):
        fenced = bool(line.strip()) and not visible.strip()
        found = None if fenced else re.match(r"^\s*([-*]\s+)?[*_]*([A-Z][A-Za-z ]{1,28}?)[*_]*:[*_]*(?:\s+(.*))?$", line)
        if found and (not found.group(1) or found.group(2).lower() in FIELDS):
            name = found.group(2).lower()
            fields[name] = (fields[name] + "\n" if name in fields else "") + (found.group(3) or "").strip()
        elif name and (line.strip() or len(re.findall(r"(?m)^\s*(?:```|~~~)", fields[name])) % 2):  # an empty line inside a fence
            fields[name] += "\n" + line.rstrip()
        else:
            more.append(line)
            name = ""
    return {name: text.strip() for name, text in fields.items()}, "\n".join(more).strip()


def pages_of(area: Area) -> list[Page]:
    """All pages of an area, those of its folders included."""
    return area.pages + [page for part in area.parts for page in pages_of(part)]


class Reader:
    """Turns the files of one project into an Overview. It decides nothing about how that looks."""

    def __init__(self, checker: kb.Checker, report: kb.Report) -> None:
        self.checker, self.report = checker, report
        self.cfg, self.root = checker.cfg, checker.root
        self.history = self.read_history()
        today = dt.date.today().isoformat()
        self.changed: dict[Path, str] = {}  # the last day each file changed
        for day, files in self.history.items():
            for path in files:
                self.changed.setdefault(path, today if day == NOW else day)
        self.behind: dict[str, list[str]] = {}  # pages older than something they describe
        for entry in report.outdated:
            self.behind.setdefault(entry.page, []).append(entry.item)

    def overview(self) -> Overview:
        entry = kb.read(self.cfg.entry) if self.cfg.entry.is_file() else ""
        areas = [area for area in self.areas() if area.pages or area.parts]
        rules = self.rules(areas)
        decisions, replaced = self.decisions()
        limits = section_items(entry, r"^yours to do")
        return Overview(
            root=self.root, title=heading_of(entry) or words(self.root.name), intro=intro_of(entry), start=self.start(areas),
            questions=self.questions(), never=section_items(entry, r"\bred lines?\b"),
            limits=[split_limit(item) for item in limits],
            rules=rules, decisions=decisions, replaced=replaced,
            plans=self.plans(), backlog=self.backlog(), mistakes=self.mistakes(), days=self.days(rules, decisions + replaced), weeks=self.weeks(),
            areas=areas, elsewhere=self.elsewhere(areas),
            files=[(name, paths) for name, paths in (("Outside material", self.files("sources")), ("Made by a script", self.files("generated"))) if paths],
            records=self.dated_pages("log"), unchecked=self.dated_pages("legacy"),
            errors=self.report.errors, warnings=self.report.warnings, made=dt.datetime.now())

    def start(self, areas: list[Area]) -> list[Path]:
        """The pages on the line `Start here:` of the top index; otherwise three that are named like a start, or come first in their area."""
        index = self.cfg.kb / "index.md"
        said = re.search(r"(?im)^Start here:\s*(.+)$", "\n".join(kb.visible_lines(kb.read(index), mask_inline=False)) if index.is_file() else "")
        pages = [page.path for area in areas for page in pages_of(area) if not page.detail]
        named = [kb.resolve(self.cfg.kb, target) for target in re.findall(r"\]\(([^)\s#]+)", said.group(1))] if said else []
        likely = sorted((path for path in pages if path.stem in START_PAGES), key=lambda path: START_PAGES.index(path.stem))
        firsts = [pages_of(area)[0].path for area in areas if pages_of(area)]
        return [path for path in named if path in pages][:5] or list(dict.fromkeys(likely + firsts + pages))[:3]

    def elsewhere(self, areas: list[Area]) -> tuple[Path, str, list[Elsewhere]] | None:
        """The page that names the other knowledge bases, in its parts."""
        path = next((page.path for area in areas for page in pages_of(area) if page.path.name == "other-knowledge-bases.md"), None)
        if not path:
            return None
        own: list[str] = []
        entries: list[tuple[str, list[str]]] = []
        for line in kb.hide_comments(kb.split_frontmatter(kb.read(path))[1]).splitlines():
            found = heading(line)
            if found and found[0] == 2:
                entries.append((re.sub(r"[*_`]", "", found[1]), []))
            else:
                (entries[-1][1] if entries else own).append(line)
        out = []
        for title, lines in entries:
            fields: dict[str, str] = {}
            rest = []
            for line in lines:
                found = re.match(r"^(Answers|Start at|Kept by|Tool):\s*(.*)$", line)
                if found and found.group(1) not in fields:
                    fields[found.group(1)] = found.group(2).strip()
                else:
                    rest.append(line)
            out.append(Elsewhere(title, fields.get("Answers", ""), fields.get("Start at", ""), fields.get("Kept by", ""), fields.get("Tool", ""), "\n".join(rest).strip()))
        return path, "\n".join(own), out

    # -- plans

    def item_files(self, kind: str) -> list[Path]:
        return [path for path in self.checker.item_files(self.cfg.plans / kind) if self.ours(path)]

    def questions(self) -> list[Question]:
        parts = [(text, "", None) for text in self.checker.list_items(self.cfg.plans / "backlog.md", "to ask")]
        parts += [(*first_part(item_body(path)), path) for path in self.item_files("to-ask")]
        found = known_people([split_question(text) for text, _, _ in parts])
        for question, (_, more, path) in zip(found, parts):
            question.more, question.path = more, path
        return [question for question in found if question.text or question.more]

    def backlog(self) -> list[Item]:
        old = self.cfg.plans / "backlog.md"
        asked = set(self.checker.list_items(old, "to ask"))
        items = [Item(text) for text in self.checker.list_items(old) if text not in asked]
        return items + [Item(item_body(path), words(path.name), path=path) for path in self.item_files("backlog")]

    def mistakes(self) -> list[Item]:
        found = [("", text) for text in self.checker.list_items(self.cfg.plans / "friction.md")]
        found += [(dated(path.name), item_body(path)) for path in self.item_files("friction")]
        items = []
        for date, text in found:
            lead = re.match(r"^(?:[-*]\s+)?(?:(\d{4}-\d{2}-\d{2})[\s:,.()-]*)?(?:[*_]*(repeat)[*_]*\s*[:,-][*_]*\s*)?(.*)$", text, re.I | re.S)
            items.append(Item(capital(lead.group(3)), date=date or lead.group(1) or "", repeated=bool(lead.group(2))))
        return sorted((item for item in items if item.text), key=lambda item: item.date, reverse=True)

    def plans(self) -> list[Page]:
        """Each plan with its first paragraph as the description and the day it last changed."""
        items = []
        folders = [self.cfg.plans / kind for kind in kb.ITEM_FOLDERS]
        for path in sorted(self.cfg.plans.rglob("*.md")) if self.cfg.plans.is_dir() else []:
            if path.name in ("backlog.md", "friction.md", "README.md") or any(folder in path.parents for folder in folders) or not self.ours(path):
                continue
            _, body = kb.split_frontmatter(kb.read(path))
            title = "Setting up these notes" if path.name in kb.SETUP_PLANS else heading_of(body) or words(path.name)
            stamp = self.checker.clock.changed(path)
            items.append(Page(path, title, shortened(first_paragraph(body)), changed=dt.date.fromtimestamp(stamp).isoformat() if stamp else ""))
        return sorted(items, key=lambda item: item.changed, reverse=True)

    # -- the knowledge base folder

    def page(self, path: Path, title: str = "") -> Page:
        front, body = kb.split_frontmatter(kb.read(path))
        name, until = kb.rel(path, self.root), str(front.get("stale_after", ""))
        old = ("It was to be looked at again before now." if dated(until) and until <= dt.date.today().isoformat()
               else f"Something it describes changed after it: {', '.join(self.behind[name][:3])}." if name in self.behind else "")
        return Page(path, title or heading_of(body) or words(path.name), for_people(front.get("description")), reading_time(front.get("description")),
                    dated(path.name), self.changed.get(path, ""), old, also=words_of(front.get("also")))

    def markdown(self, folder: Path) -> list[Path]:
        if not folder.is_dir() or kb.foreign(folder):
            return []
        return [path for path in self.checker.children(folder)
                if path.is_file() and path.suffix == ".md" and path.name not in ("index.md", "README.md") and self.ours(path)]

    def ours(self, path: Path) -> bool:
        """False for a link to a file outside the project, which must not be copied into the page."""
        return not path.is_symlink() or self.root.resolve() in path.resolve().parents

    def areas(self) -> list[Area]:
        if not self.cfg.kb.is_dir():
            return []
        special = (*kb.KIND_DIRS, "legacy")
        folders = [path for path in self.checker.children(self.cfg.kb)
                   if path.is_dir() and path.name not in special and not path.name.startswith(".") and not kb.foreign(path)]
        areas = [self.area(folder) for folder in folders if self.checker.has_markdown(folder)]
        areas.sort(key=lambda area: area.authority != "owner")  # what was decided comes before how things are
        loose = [self.page(path) for path in self.markdown(self.cfg.kb)]
        return areas + ([Area("Other pages", "", "", loose)] if loose else [])

    def area(self, folder: Path) -> Area:
        index = folder / "index.md"
        text = kb.read(index) if index.is_file() else ""
        visible = "\n".join(kb.visible_lines(text, mask_inline=False))
        authority = re.search(r"(?im)^Authority:\s*([A-Za-z]+)", visible)
        about = re.search(r"(?im)^Belongs here:\s*(.+)$", visible)
        owner = re.search(r"(?m)^Owner:\s*(.+)$", visible)
        names = {}
        for found in re.finditer(r"(?m)^\s*[-*+]\s+\[([^\]]+)\]\(([^)\s#]+)", visible):
            names.setdefault(kb.resolve(folder, found.group(2)), re.sub(r"[*_`]", "", found.group(1)))
        area = Area(heading_of(text) or words(folder.name), authority.group(1).lower() if authority else "", about.group(1).strip() if about else "",
                    name=folder.name, owner=owner.group(1).strip() if owner else "")
        area.pages = [self.page(path, names.get(path, "")) for path in self.markdown(folder)]
        area.pages.sort(key=lambda page: (START_PAGES.index(page.path.stem) if page.path.stem in START_PAGES else len(START_PAGES), page.title.lower()))
        for path in self.markdown(folder / "references"):
            area.pages.append(self.page(path))
            area.pages[-1].detail = True
        area.parts = [self.area(path) for path in self.checker.children(folder)
                      if path.is_dir() and path.name != "references" and not path.name.startswith(".")
                      and not kb.foreign(path) and self.checker.has_markdown(path)]
        return area

    def rules(self, areas: list[Area]) -> list[Page]:
        """The pages that hold rules, with their rules read."""
        found = []
        for page in (page for area in areas for page in pages_of(area)):
            if page.path.name == "rules.md" or page.path.name.startswith("rules-"):
                page.rules, page.rest = read_rules(page.path, self.cfg.prefixes)
                if page.rules:
                    found.append(page)
        return found

    def decisions(self) -> tuple[list[Page], list[Page]]:
        standing, replaced = [], []
        for path in reversed(self.markdown(self.cfg.kb / "decisions")):
            front, _ = kb.split_frontmatter(kb.read(path))
            page = self.page(path)
            page.replaced = str(front.get("status", "")).lower() == "superseded"
            page.by = path.parent / Path(str(front.get("superseded_by") or "-")).name if page.replaced else None
            (replaced if page.replaced else standing).append(page)
        return standing, replaced

    def files(self, kind: str) -> list[Path]:
        folder = self.cfg.kb / kind
        if not folder.is_dir() or kb.foreign(folder):
            return []
        return [path for path in self.checker.walk_files(folder)
                if path.name not in ("index.md", "README.md", "manifest.json") and not path.name.startswith(".") and self.ours(path)]

    def dated_pages(self, kind: str) -> list[Page]:
        paths = [path for path in self.files(kind) if path.suffix == ".md"]
        return [self.page(path) for path in sorted(paths, key=lambda path: path.name, reverse=kind == "log")]

    # -- what changed lately

    def days(self, rules: list[Page], decisions: list[Page]) -> list[Day]:
        """The newest days with changes: files from git, rules and decisions by the date they carry."""
        days: dict[str, list[tuple[str, str, Path]]] = {}
        for date, files in list(self.history.items())[:DAYS_SHOWN + 1]:
            days.setdefault(date, []).extend(self.changes(files))
        for rule in (rule for page in rules for rule in page.rules):
            if rule.date:
                days.setdefault(rule.date, []).append(("Decided", rule.title, Path(rule.ident)))
        for page in decisions:
            if page.date:
                days.setdefault(page.date, []).append(("Decided", page.title + (" (replaced since)" if page.replaced else ""), page.path))
        for date, *change in self.rule_changes({rule.ident for page in rules for rule in page.rules}):
            days.setdefault(date, []).append(tuple(change))
        newest = sorted((date for date in days if days[date]), key=lambda date: (date == NOW, date), reverse=True)
        return [Day(date, sorted(days[date], key=lambda change: (change[0] not in ABOUT_RULES, change[0], change[1]))) for date in newest[:DAYS_SHOWN]]

    def rule_changes(self, standing: set[str]) -> list[tuple[str, str, str, Path]]:
        """Rules that were taken out or worded anew: when, what happened, the rule, and its ID. A rule has no
        other way to leave without anyone noticing, since a page that is gone breaks no link once those are gone too."""
        if not self.checker.clock.git:
            return []
        places = [f":(glob){kb.rel(self.cfg.kb, self.root)}/**/rules{rest}.md" for rest in ("", "-*")]
        how = ("-U1000000", "--no-renames", "--no-color", "--no-ext-diff", "--relative", "--", *places)  # with all lines around a change, both versions of a page can be read from it
        commits = [f"{NOW}\n{self.git('diff', 'HEAD', *how)}", *self.git("log", "-n", "60", "--date=short", "--format=%x01%ad", "-p", *how).split("\x01")]
        out = []
        for date, _, changes in (commit.partition("\n") for commit in commits):
            before: dict[str, Rule] = {}
            after: dict[str, Rule] = {}
            for page in re.split(r"(?m)^diff --git .*$", changes)[1:]:
                lines = page.partition("\n@@ ")[2].split("\n")[1:]
                for rules, sign in ((before, "-"), (after, "+")):
                    rules.update((rule.ident, rule) for rule in read_rules(Path(), self.cfg.prefixes, "\n".join(line[1:] for line in lines if line[:1] in (" ", sign)))[0])
            for ident, old in before.items():
                kind = "Red line" if old.red else "Rule"
                new = after.get(ident)
                if not new and ident not in standing:
                    out.append((date.strip(), f"{kind} taken out", f"{old.title} ({ident})", Path(ident)))
                elif new and (kb.norm(old.statement or old.body) != kb.norm(new.statement or new.body) or old.red and not new.red):
                    out.append((date.strip(), f"{kind} reworded", new.title, Path(ident)))
        return out

    def weeks(self) -> list[tuple[str, int]]:
        """How many pages of the knowledge base changed in each of the last weeks."""
        monday = dt.date.today() - dt.timedelta(days=dt.date.today().weekday())
        counts = {(monday - dt.timedelta(weeks=back)).isoformat(): 0 for back in range(WEEKS_SHOWN - 1, -1, -1)}
        for date, files in self.history.items():
            day = dt.date.today() if date == NOW else dt.date.fromisoformat(date)
            week = (day - dt.timedelta(days=day.weekday())).isoformat()
            if week in counts:
                counts[week] += sum(self.cfg.kb in path.parents and path.name != "index.md" for path in files)
        return list(counts.items()) if self.history else []

    def read_history(self) -> dict[str, dict[Path, str]]:
        """For each day, the newest first, the files of the knowledge base that were added (A), changed (M) or removed (D)."""
        places = [self.cfg.entry, self.cfg.kb, self.cfg.plans]
        clock, days = self.checker.clock, {}
        if not clock.git:
            return days
        inside = lambda path: path.suffix == ".md" and any(place == path or place in path.parents for place in places)
        waiting = [path for path in (self.root / name for name in clock.changed_now()) if inside(path)]
        if waiting:
            new = set(self.git("ls-files", "--others", "--exclude-standard").splitlines())
            days[NOW] = {path: "D" if not path.exists() else "A" if kb.rel(path, self.root) in new else "M" for path in waiting}
        dates: dict[str, dict[Path, str]] = {}
        for line in self.git("log", "-n", "5000", "--date=short", "--format=%x01%ad", "--name-status", "--no-renames", "--relative", "--",
                             *(str(place) for place in places)).splitlines():
            if line.startswith("\x01"):
                day = dates.setdefault(line[1:], {})
            elif "\t" in line:
                kind, name = line.split("\t", 1)
                path = self.root / name.strip('"')
                if path.suffix == ".md":  # git tells the newest first: what happened last that day stands, unless the file was new that day
                    day[path] = "A" if kind == "A" and day.get(path) == "M" else day.get(path, kind[0])
        return {**days, **{date: dates[date] for date in sorted(dates, reverse=True)}}

    def changes(self, files: dict[Path, str]) -> list[tuple[str, str, Path]]:
        said = {"to-ask": {"A": "New question", "D": "Question settled"}, "backlog": {"A": "To do later", "D": "Taken off the list"},
                "friction": {"A": "Mistake noted", "D": "Mistake dealt with"}, "log": {"A": "Recorded"}}
        usual = {"A": "New", "D": "Removed", "M": "Changed"}
        out = []
        for path, kind in files.items():
            if path.name == "index.md" or (path.parent == self.cfg.kb / "decisions" and kind == "A"):
                continue  # an index follows its pages; a decision stands at its own date
            out.append((said.get(path.parent.name, {}).get(kind) or usual.get(kind, "Changed"), self.name_of(path), path))
        return out

    def name_of(self, path: Path) -> str:
        if path == self.cfg.entry:
            return "Instructions for AI helpers"
        if path.parent == self.cfg.plans and path.name in ("backlog.md", "friction.md"):
            return "List of open work and questions" if path.name == "backlog.md" else "List of mistakes"
        title = heading_of(kb.split_frontmatter(kb.read(path))[1]) if path.is_file() else ""
        return title or words(path.name)

    def git(self, *args: str) -> str:
        try:
            done = subprocess.run(["git", "-C", str(self.root), "-c", "core.quotepath=off", *args], capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return ""
        return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else ""


# ---------------------------------------------------------------- markdown to HTML

def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def slug(text: str) -> str:
    """A heading as the last part of an address, the way GitHub writes it."""
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", re.sub(r"[*_`]", "", text).strip().lower()))


# ---------------------------------------------------------------- a drawing from the text of a flowchart

NODE = r"(\w+)(\[\[.*?\]\]|\(\[.*?\]\)|\[\(.*?\)\]|\(\(.*?\)\)|\[[^\]]*\]|\([^)]*\)|\{[^}]*\}|>[^\]]*\])?"
ARROW = r"\s*(?:--\s+([^|>]{1,60}?)\s+-->|--+>|---+|-\.+->|-\.+-|==+>|===+)\s*(?:\|([^|]{0,60})\|)?\s*"
GAP, ROW = 64, 26  # between two columns; half the height of a box and more


def read_flow(source: str) -> tuple[dict[str, str], dict[tuple[str, str], str]] | None:
    """The boxes and the arrows of a mermaid flowchart; None when it holds something this script cannot draw."""
    lines = [line.strip().rstrip(";") for line in source.splitlines() if line.strip() and not line.strip().startswith("%%")]
    if not lines or not re.match(r"(?:flowchart|graph)\b", lines[0]) or len(lines) > 100:
        return None
    names: dict[str, str] = {}
    arrows: dict[tuple[str, str], str] = {}
    for line in lines[1:]:
        if re.match(r"(?:classDef|class|style|linkStyle|click|direction)\b", line):
            continue
        at, before, said = 0, [], ""
        while True:
            group = []
            while True:
                found = re.compile(NODE).match(line, at)
                if not found:
                    return None
                name, box = found.groups()
                shown = re.sub(r"<br\s*/?>", " ", (box or "").strip("[](){}>")).strip().strip('"').strip()
                names[name] = shown or names.get(name, name)
                group.append(name)
                more = re.compile(r"\s*&\s*").match(line, found.end())
                at = more.end() if more else found.end()
                if not more:
                    break
            for one in before:
                for other in group:
                    if one != other:
                        arrows[one, other] = said
            link = re.compile(ARROW).match(line, at)
            if not link:
                if line[at:].strip():
                    return None
                break
            at, before, said = link.end(), group, (link.group(1) or link.group(2) or "").strip().strip('"')
    return (names, arrows) if 1 < len(names) <= 40 and 0 < len(arrows) <= 80 else None


def forward(names: dict[str, str], arrows: dict[tuple[str, str], str]) -> list[tuple[str, str, bool]]:
    """Every arrow in a direction that never leads back to where it began; True for one that had to be turned."""
    after: dict[str, list[str]] = {name: [other for one, other in arrows if one == name] for name in names}
    state: dict[str, int] = {}
    turned: set[tuple[str, str]] = set()
    for first in names:
        path = [(first, iter(after[first]))] if first not in state else []
        state.setdefault(first, 1)
        while path:
            name, rest = path[-1]
            other = next(rest, None)
            if other is None:
                state[name] = 2
                path.pop()
            elif state.get(other) == 1:
                turned.add((name, other))
            elif other not in state:
                state[other] = 1
                path.append((other, iter(after[other])))
    return [(b, a, True) if (a, b) in turned else (a, b, False) for a, b in arrows]


def drawing(source: str) -> str:
    """A flowchart as a picture, from left to right; "" when it cannot be drawn."""
    read = read_flow(source)
    if not read:
        return ""
    names, arrows = read
    edges = forward(names, arrows)
    step = dict.fromkeys(names, 0)
    for _ in names:
        for a, b, _turned in edges:
            step[b] = max(step[b], step[a] + 1)
    # an arrow that passes a column gets a place of its own there, so that it never runs through a box
    rows: list[list[object]] = [[name for name in names if step[name] == k] for k in range(max(step.values()) + 1)]
    ways = []
    for number, (a, b, turned) in enumerate(edges):
        way: list[object] = [a, *((number, k) for k in range(step[a] + 1, step[b])), b]
        for k, stop in enumerate(way[1:-1], step[a] + 1):
            rows[k].append(stop)
        ways.append((way, turned))
    pairs = [pair for way, _ in ways for pair in zip(way, way[1:])]
    for turn in range(6):
        for k in range(1, len(rows)) if turn % 2 == 0 else range(len(rows) - 2, -1, -1):
            place = {stop: i - (len(row) - 1) / 2 for row in rows for i, stop in enumerate(row)}
            beside = {stop: [place[a] for a, b in pairs if b == stop] if turn % 2 == 0 else [place[b] for a, b in pairs if a == stop] for stop in rows[k]}
            rows[k].sort(key=lambda stop: sum(beside[stop]) / len(beside[stop]) if beside[stop] else place[stop])
    texts = {name: textwrap.wrap(shown, 24)[:3] or [name] for name, shown in names.items()}
    tall = 26 + 20 * max(map(len, texts.values()))
    wide = [max([len(line) for stop in row if stop in texts for line in texts[stop]] or [2]) * 8.4 + 34 for row in rows]
    said = [max([len(arrows[(b, a) if turned else (a, b)]) for a, b, turned in edges if step[b] == k + 1] or [0]) for k in range(len(rows))]
    gaps = [GAP + (length * 7.4 if length else 0) for length in said]
    left = [sum(wide[:k]) + sum(gaps[:k]) for k in range(len(rows))]
    high = max(map(len, rows))
    at = {stop: (left[k], (i + (high - len(row)) / 2) * (tall + ROW)) for k, row in enumerate(rows) for i, stop in enumerate(row)}
    counts = Counter(name for a, b, _ in edges for name in (a, b)).most_common(2)
    main = counts[0][0] if len(names) > 3 and counts[0][1] > max(2, counts[1][1]) else ""
    wires = boxes = labels = ""
    for way, turned in ways:
        first, last = way[0], way[-1]
        x, y = at[first][0] + wide[step[first]], at[first][1] + tall / 2
        line = f"M{x:.0f} {y:.0f}"
        text = arrows[(last, first) if turned else (first, last)]
        for k, stop in enumerate(way[1:], step[first] + 1):
            to_x, to_y = at[stop][0], at[stop][1] + tall / 2
            line += f"H{to_x - gaps[k - 1] + 26:.0f}V{to_y:.0f}H{to_x if stop == last else to_x + wide[k]:.0f}"
        end_x, end_y = at[last][0], at[last][1] + tall / 2
        head = f"M{x + 9:.0f} {y - 5:.0f}l-7 5 7 5" if turned else f"M{end_x - 9:.0f} {end_y - 5:.0f}l7 5-7 5"
        wires += f'<path d="{line}"/><path d="{head}"/>'
        if text:
            labels += f'<text class="on" x="{end_x - gaps[step[last] - 1] + 34:.0f}" y="{end_y - 8:.0f}">{esc(text)}</text>'
    for name, lines in texts.items():
        x, y = at[name]
        w = wide[step[name]]
        inside = "".join(f'<text x="{x + w / 2:.0f}" y="{y + tall / 2 + 5 + 20 * (i - (len(lines) - 1) / 2):.0f}">{esc(line)}</text>' for i, line in enumerate(lines))
        boxes += f'<g class="{"main" if name == main else "node"}"><rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{tall}" rx="6"/>{inside}</g>'
    width, height = left[-1] + wide[-1], high * (tall + ROW) - ROW
    told = "; ".join(f"{names[a]} leads to {names[b]}{f' ({text})' if text else ''}" for (a, b), text in arrows.items())
    return (f'<figure class="fig" tabindex="0" role="group" aria-label="{esc(f"Drawing. {told}.")}"><svg viewBox="-2 -2 {width + 4:.0f} {height + 4:.0f}" '
            f'style="min-width:{min(width, max(620, width * .8)):.0f}px;max-width:{width * 1.25:.0f}px" aria-hidden="true"><g class="wire">{wires}</g>{boxes}{labels}</svg></figure>')


# ---------------------------------------------------------------- the rest of the text

class Markdown:
    """The part of markdown these files use. All text is escaped: nothing in a page can become markup of its own."""

    # Every repeat has a limit: a line of ten thousand brackets must not keep a check waiting.
    CODE = re.compile(r"(?<!`)(`{1,3})(?!`)(.{1,1000}?)(?<!`)\1(?!`)", re.S)
    LINK = re.compile(r"(!?)\[([^\[\]]{0,500})\]\(\s{0,5}(?:<([^<>\n]{1,2000})>|([^()\s]{1,2000}(?:\([^()\s]{0,200}\)[^()\s]{0,200})?))(?:\s{1,5}\"[^\"]{0,300}\")?\s{0,5}\)")
    KEPT = re.compile("\x00(\\d+)\x00")
    LONGEST, DEEPEST = 20_000, 12  # a longer paragraph is shown as plain text; deeper lists and quotes too
    ITEM = re.compile(r"^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$")

    def __init__(self, root: Path, places: dict[Path, str], rules: dict[str, tuple[str, str]], prefixes: list[str], files_at: str | None = "../") -> None:
        """`places` gives the address of a page here, `rules` the title and the address of a rule. `files_at` is what
        stands before the path of a file that is not shown here; None when nobody could open it."""
        self.root, self.places, self.rules, self.files_at = root, places, rules, files_at
        self.pictures = PICTURES_LIMIT
        self.under, self.heads = "", Counter()  # the address of the page being read, and its headings so far
        alt = "|".join(re.escape(prefix) for prefix in prefixes) or r"(?!)"
        self.ident = re.compile(rf"(?<![\w\-/])((?:{alt})-{ANY_NAME})")

    # -- inside a line

    def inline(self, text: str, base: Path | None = None, links: bool = True) -> str:
        """`base` is the folder the text's links start from; the project's root when left out.
        Without `links` only their words are kept, for text that stands inside a link already."""
        if len(text) > self.LONGEST:
            return esc(text)
        kept: list[tuple[str, str]] = []  # what is finished, and how it was written

        def keep(markup: str, written: str) -> str:
            kept.append((markup, written))
            return f"\x00{len(kept) - 1}\x00"

        def as_written(part: str) -> str:
            return self.KEPT.sub(lambda m: as_written(kept[int(m.group(1))][1]), part)

        def code(found: re.Match) -> str:
            inner = found.group(2).strip()
            place = self.places.get(kb.resolve(self.root, inner)) if links and re.fullmatch(r"[\w./\-]+", inner) else None
            shown = f"<code>{esc(inner)}</code>"
            return keep(f'<a href="{esc(place)}">{shown}</a>' if place else shown, found.group(0))

        def link(found: re.Match) -> str:
            address = as_written(found.group(3) or found.group(4))
            shown = self.inline(as_written(found.group(2)), base, links=False) if found.group(2) else esc(address)
            if found.group(1) and links:
                seen = self.picture(address, base or self.root, as_written(found.group(2)))
                if seen:
                    return keep(seen, found.group(0))
            target = self.target(address, base or self.root)
            if not target or not links:
                return keep(shown, found.group(0))
            return keep(f'<a href="{esc(target)}">{shown}</a>', found.group(0))

        text = self.CODE.sub(code, text.replace("\x00", ""))
        text = self.LINK.sub(link, self.LINK.sub(link, text))  # twice, for a picture inside a link
        if links:
            text = self.addresses(text, keep)
        text = esc(text)
        if links:
            text = self.ident.sub(self.rule_link, text)
        text = re.sub(r"(\*\*|__)(?=\S)(.{1,1000}?)(?<=\S)\1", r"<strong>\2</strong>", text)
        text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.{1,1000}?)(?<=[^\s*])\*(?![\w*])|(?<![\w_])_(?=[^\s_])(.{1,1000}?)(?<=[^\s_])_(?![\w_])",
                      lambda m: f"<em>{m.group(1) or m.group(2)}</em>", text)
        text = re.sub(r"~~(?=\S)(.{1,1000}?)(?<=\S)~~", r"<del>\1</del>", text)
        return self.KEPT.sub(lambda m: kept[int(m.group(1))][0] if int(m.group(1)) < len(kept) else "", text)

    @staticmethod
    def addresses(text: str, keep) -> str:
        """Bare web addresses as links."""
        def link(found: re.Match) -> str:
            address = esc(found.group(1) or found.group(2))
            return keep(f'<a href="{address}">{address}</a>', found.group(0))
        return re.sub(r"<(https?://[^\s<>\x00]{1,2000})>|(?<![\w/\"])(https?://[^\s<>\x00]{0,2000}[^\s<>\x00.,;:!?)\"'])", link, text)

    def rule_link(self, found: re.Match) -> str:
        """A rule's name as its title, which says something to a person."""
        name = found.group(1)
        if name not in self.rules:
            return name
        title, place = self.rules[name]
        return f'<a href="{esc(place)}" title="{esc(name)}">{esc(re.sub("[*_`" + chr(0) + "]", "", title))}</a>'

    def picture(self, address: str, base: Path, said: str) -> str:
        """A picture of the project, carried inside the page; "" when it is not one, or too large to carry."""
        plain = kb.clean_target(address)
        path = kb.resolve(base, plain) if plain else self.root
        kind = PICTURES.get(path.suffix.lower())
        if not kind or self.root not in path.parents or not path.is_file():
            return ""
        size = path.stat().st_size
        if size > min(PICTURE_LIMIT, self.pictures):
            return ""
        self.pictures -= size
        return f'<img src="data:{kind};base64,{base64.b64encode(path.read_bytes()).decode("ascii")}" alt="{esc(said)}">'

    def target(self, raw: str, base: Path) -> str | None:
        """Where a link leads from this page; None for anything but a web address, a mail address or a file of the project."""
        if re.match(r"(?i)^(https?|mailto):", raw):
            return raw
        plain = kb.clean_target(raw)
        if not plain:
            return None
        path = kb.resolve(base, plain)
        if path in self.places:
            place, part = self.places[path], raw.partition("#")[2]
            return f"{place}/{part if part in self.rules else slug(part)}" if part and place.startswith("#p/") else place
        if path != self.root and self.root in path.parents and path.exists():
            return self.file(path)
        return None

    def file(self, path: Path) -> str | None:
        """The address of a file that is not shown here."""
        return None if self.files_at is None else self.files_at + quote(kb.rel(path, self.root))

    # -- blocks

    def blocks(self, text: str, base: Path, level: int = 4, under: str = "") -> str:
        """The body of a file; its own title is left out and its headings start at `level`.
        With `under`, the address of its page, each heading gets an address of its own."""
        self.under, self.heads = under, Counter()
        lines = kb.hide_comments(text).expandtabs(4).splitlines()
        heads = [len(m.group(1)) for m in (re.match(r"^(#{1,6})\s", line) for line in kb.visible_lines(text)) if m]
        if heads and re.match(r"^#\s", next((line for line in lines if line.strip()), "")):
            lines = lines[next(i for i, line in enumerate(lines) if line.strip()) + 1:]
            heads = heads[1:]
        top = min(heads, default=1)
        return self.run(lines, base, lambda depth: min(6, level + depth - top))

    def run(self, lines: list[str], base: Path, level, depth: int = 0) -> str:
        if depth > self.DEEPEST:
            return f"<p>{esc(' '.join(line.strip() for line in lines))}</p>"
        out: list[str] = []
        i = 0
        while i < len(lines):
            line = lines[i]
            fence = re.match(r"^\s*(```+|~~~+)", line)
            head = heading(line)
            if not line.strip():
                i += 1
            elif fence:
                end = next((j for j in range(i + 1, len(lines)) if lines[j].strip().startswith(fence.group(1))), len(lines))
                inside = chr(10).join(lines[i + 1:end])
                said = re.match(r"[\w+#.-]*", line.strip().lstrip("`~").strip()).group(0).lower()
                language = f' data-lang="{esc(said)}"' if said else ""
                out.append((drawing(inside) if said == "mermaid" else "") or f'<pre tabindex="0"{language}><code>{esc(inside)}</code></pre>')
                i = end + 1
            elif head:
                size = level(head[0])
                out.append(f"<h{size}{self.place(head[1])}>{self.inline(head[1], base)}</h{size}>" if head[1] else "")
                i += 1
            elif kb.BREAK_RE.match(line):
                out.append("<hr>")
                i += 1
            elif line.lstrip().startswith(">"):
                end = i
                while end < len(lines) and lines[end].strip():
                    end += 1
                out.append(f"<blockquote>{self.run([re.sub(r'^ *> ?', '', each) for each in lines[i:end]], base, level, depth + 1)}</blockquote>")
                i = end
            elif "|" in line and i + 1 < len(lines) and len(lines[i + 1]) < 2000 and re.match(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$", lines[i + 1]) and "|" in lines[i + 1]:
                end = i + 2
                while end < len(lines) and "|" in lines[end] and lines[end].strip():
                    end += 1
                out.append(self.table([lines[i], *lines[i + 2:end]], base))
                i = end
            elif self.ITEM.match(line):
                end = self.list_end(lines, i)
                out.append(self.listed(lines[i:end], base, level, depth + 1))
                i = end
            else:
                end = i + 1
                while end < len(lines) and lines[end].strip() and not re.match(r"^\s*(```|~~~|>|#{1,6}\s)", lines[end]) and not self.ITEM.match(lines[end]):
                    end += 1
                out.append(f"<p>{self.inline(self.joined(lines[i:end]), base)}</p>".replace("\n", "<br>"))
                i = end
        return "\n".join(out)

    def place(self, title: str) -> str:
        name = slug(title)
        if not self.under or not name:
            return ""
        self.heads[name] += 1
        return f' id="{esc(self.under)}/{esc(name)}{f"-{self.heads[name] - 1}" if self.heads[name] > 1 else ""}"'

    @staticmethod
    def joined(lines: list[str]) -> str:
        """Wrapped lines as one, except where two spaces, or a `Name:` at the start, ask for a new line."""
        text = lines[0].strip()
        for before, line in zip(lines, lines[1:]):
            new_line = before.endswith("  ") or re.match(r"^[A-Z][A-Za-z ]{1,28}:\s", line)
            text += ("\n" if new_line else " ") + line.strip()
        return text

    def table(self, rows: list[str], base: Path) -> str:
        cells = [[self.inline(cell.replace("\\|", "|").strip(), base) for cell in re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", row.strip()))] for row in rows]
        head = "".join(f'<th scope="col">{cell}</th>' for cell in cells[0])
        body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in cells[1:])
        return f'<div class="wide-table" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def list_end(self, lines: list[str], start: int) -> int:
        """A list goes on over blank lines as long as an item or an indented line follows."""
        i, end = start, start
        while i < len(lines):
            if not lines[i].strip():
                i += 1
                continue
            if i > end and not (self.ITEM.match(lines[i]) or lines[i].startswith("  ")):
                break
            if i == end and i != start and re.match(r"^#{1,6}\s", lines[i]):
                break
            i += 1
            end = i
        return end

    def listed(self, lines: list[str], base: Path, level, depth: int) -> str:
        first = self.ITEM.match(lines[0])
        indent, ordered = len(first.group(1)), first.group(2)[0].isdigit()
        items: list[list[str]] = []
        for line in lines:
            found = self.ITEM.match(line)
            if found and len(found.group(1)) <= indent + 1:
                items.append([found.group(3)])
            else:
                items[-1].append(line)
        out = []
        for item in items:
            rest = [each for each in item[1:]]
            split = next((i for i, each in enumerate(rest) if not each.strip() or self.ITEM.match(each) or re.match(r"^\s*(```|~~~)", each)), len(rest))
            said = " ".join([item[0], *(each.strip() for each in rest[:split])])
            box = re.match(r"^\[([ xX])\]\s+(.*)$", said, re.S)
            if box:
                said = f"{'Done: ' if box.group(1) != ' ' else 'Open: '}{box.group(2)}"
            margin = min((len(each) - len(each.lstrip()) for each in rest[split:] if each.strip()), default=0)
            inner = self.run([each[margin:] for each in rest[split:]], base, level, depth) if any(each.strip() for each in rest[split:]) else ""
            out.append(f"<li>{self.inline(said, base)}{inner}</li>")
        name = "ol" if ordered else "ul"
        start = f' start="{int(re.sub(r"[^0-9]", "", first.group(2)))}"' if ordered and not first.group(2).startswith("1") else ""
        return f"<{name}{start}>{''.join(out)}</{name}>"


# ---------------------------------------------------------------- the page

def spoken_date(iso: str) -> str:
    """`2026-12-31` as `31 December 2026`."""
    try:
        day = dt.date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def many(count: int, one: str, more: str | None = None) -> str:
    return f"{count} {one if count == 1 else more or one + 's'}"


def person(who: str) -> str:
    """How a person or a role stands in a sentence."""
    return f"the {who.lower()}" if who.lower() in GENERIC_ROLES else who


# who has the last word about what the pages of a subject say, and what gives way when page and world differ
SETTLES = {"owner": ("{}", "If the work differs from what is written here, the work has to change."),
           "code": ("the code", "If it differs from what is written here, the page has to change."),
           "practice": ("the people who do the work", "If they do it differently, the page has to change."),
           "sources": ("the original documents", "If they say something else, the page has to change.")}
# the colour of each subject on dark, then on light: its hue, and its lightness and strength; on light also a darker tone for words.
# Neighbours are told apart by colour-blind readers too.
HUES = [((88, ".86 .155"), (84, ".72 .148", ".44 .088")), ((190, ".84 .1"), (186, ".64 .112", ".44 .076")), ((52, ".76 .15"), (44, ".64 .184", ".44 .128")),
        ((238, ".72 .13"), (256, ".62 .204", ".44 .148")), ((152, ".79 .15"), (150, ".6 .164", ".44 .12")), ((300, ".68 .17"), (304, ".64 .232", ".44 .228")),
        ((22, ".7 .17"), (20, ".68 .208", ".44 .176")), ((122, ".87 .17"), (130, ".6 .16", ".44 .116")), ((350, ".78 .14"), (352, ".66 .232", ".44 .18")),
        ((265, ".74 .13"), (268, ".62 .204", ".44 .232"))]
SUBJECT_ICONS = {
    "shield": "security safety privacy compliance", "flag": "product platform vision goals strategy", "code": "technical engineering code api architecture development",
    "pulse": "operations running reliability incidents", "net": "network networking infrastructure hosting", "laptop": "devices hardware workplace",
    "chat": "support help service", "person": "identity people team members accounts staff", "grid": "applications apps software",
    "paper": "suppliers contracts legal vendors finance", "data": "data database analytics reporting"}
ICONS = {
    "home": "M4 11.5 12 4.5l8 7M6.5 9.8V19.5h11V9.8", "find": "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.2 15.2 20 20", "fold": "M9 6l6 6-6 6",
    "menu": "M4 7h16M4 12h16M4 17h16", "close": "M6 6l12 12M18 6 6 18", "copy": "M8.5 8.5h11v11h-11zM15.5 8.5v-4h-11v11h4", "warn": "M12 4.5 20.5 19h-17zM12 10v4.2M12 16.6v.2",
    "next": "M5 12h14M13 6l6 6-6 6", "prev": "M19 12H5M11 6l-6 6 6 6", "check": "M5 12.5l4.5 4.5L19 7.5",
    "shield": "M12 3.5l7 2.5v5.5c0 4.3-2.9 7.4-7 9-4.1-1.6-7-4.7-7-9V6z", "flag": "M6 21V4.5M6 5h12l-2.5 4 2.5 4H6", "code": "M8.5 7l-5 5 5 5M15.5 7l5 5-5 5M13.5 5l-3 14",
    "pulse": "M3 12h4l2.5-6 4.5 12 2.5-6H21",
    "net": "M10 5a2 2 0 1 0 4 0 2 2 0 1 0-4 0M3.5 18.5a2 2 0 1 0 4 0 2 2 0 1 0-4 0M16.5 18.5a2 2 0 1 0 4 0 2 2 0 1 0-4 0M12 7v5M5.5 16.5V12h13v4.5",
    "laptop": "M5.5 5.5h13v9.5h-13zM2.5 18.5h19", "chat": "M4 5h16v11h-8L7.5 19.5V16H4z", "person": "M12 4.2a3.6 3.6 0 1 0 0 7.2 3.6 3.6 0 1 0 0-7.2M5 20c.6-4 3.4-6 7-6s6.4 2 7 6",
    "grid": "M4.5 4.5h6v6h-6zM13.5 4.5h6v6h-6zM4.5 13.5h6v6h-6zM13.5 13.5h6v6h-6z", "paper": "M6.5 3.5H14l4 4v13H6.5zM14 3.5v4h4M9.5 12h5M9.5 15.5h5",
    "data": "M5 6.5c0-3.3 14-3.3 14 0v11c0 3.3-14 3.3-14 0zM5 6.5c0 3.3 14 3.3 14 0M5 12c0 3.3 14 3.3 14 0",
    "book": "M12 6.5C10 5 7 4.7 4 5v13c3-.3 6 0 8 1.5 2-1.5 5-1.8 8-1.5V5c-3-.3-6 0-8 1.5zM12 6.5v13", "clock": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 7.8V12l3 2",
    "stop": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM8 12h8", "plug": "M9 3.5v5M15 3.5v5M6.5 8.5h11v3a5.5 5.5 0 0 1-11 0zM12 17v4",
    "globe": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM4 12h16M12 4c-5 5-5 11 0 16 5-5 5-11 0-16z",
    "ask": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM9.7 9.6c.2-2.9 4.8-2.7 4.6 0-.1 1.6-2.3 1.7-2.3 3.4M12 16v.2",
    "sun": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.5 1.5M17.2 17.2l1.5 1.5M18.7 5.3l-1.5 1.5M6.8 17.2l-1.5 1.5",
    "moon": "M19.5 14.2A8 8 0 0 1 9.8 4.5a8 8 0 1 0 9.7 9.7z"}


def icon(name: str) -> str:
    return f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def spoken_date(iso: str, year: bool = True) -> str:
    """`2026-12-31` as `31 December 2026`."""
    try:
        day = dt.date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{day.day} {MONTHS[day.month - 1]}{f' {day.year}' if year else ''}"


def many(count: int, one: str, more: str | None = None) -> str:
    return f"{count} {one if count == 1 else more or one + 's'}"


def person(who: str) -> str:
    """How a person or a role stands in a sentence."""
    return f"the {who.lower()}" if who.lower() in GENERIC_ROLES else who


def ended(text: str) -> str:
    return text if not text or text[-1] in ".!?…" else text + "."


class Writer:
    """Turns an Overview into HTML. What has nothing to say is left out."""

    def __init__(self, view: Overview, cfg: kb.Config, files_at: str | None = "../") -> None:
        self.view, self.cfg, self.files_at = view, cfg, files_at
        self.room, self.left_out = TEXT_LIMIT, 0
        self.used: set[str] = set()
        self.keys: dict[Path, str] = {}  # each page, and the part of its address after `p/`
        self.subjects = [self.subject(number, area) for number, area in enumerate(view.areas)]
        self.home: dict[Path, tuple[str, str]] = {}  # each page of the knowledge base: its subject and its folder
        for subject in self.subjects:
            for folder, area in subject["parts"]:
                for page in area.pages:
                    self.home[page.path] = (subject["id"], folder)
                    self.name(page.path, kb.rel(page.path, cfg.kb))
        self.items: dict[Path, str] = {}  # questions and tasks with a file of their own, and where each stands on the page
        self.others = [("Decided", "now/decided", view.decisions), ("Earlier choices", "more", view.replaced), ("Under way", "now/work", view.plans),
                       ("Records", "more", view.records), ("Old pages", "more", view.unchecked)]
        for _, _, pages in self.others:
            for page in pages:
                self.name(page.path, kb.rel(page.path, view.root if page in view.plans else cfg.kb))
        places = {path: f"#p/{key}" for path, key in self.keys.items()}
        places.update({cfg.plans: "#now", cfg.plans / "backlog.md": "#now/later", cfg.kb / "index.md": "#home", cfg.kb / "decisions": "#now/decided", cfg.kb / "log": "#more",
                       cfg.plans / "friction.md": "#now/mistakes", cfg.plans / "to-ask": "#now/ask", cfg.plans / "backlog": "#now/later", cfg.plans / "friction": "#now/mistakes"})
        for subject in self.subjects:
            for folder, area in subject["parts"]:
                if area.name:
                    at = cfg.kb.joinpath(subject["id"], *folder.split("/")) if folder else cfg.kb / subject["id"]
                    places[at] = places[at / "index.md"] = "#s/" + "/".join(filter(None, (subject["id"], folder)))
        rules = {rule.ident: (rule.title, f"#p/{self.keys[page.path]}/{rule.ident}") for page in view.rules for rule in page.rules}
        self.places = places
        self.md = Markdown(view.root, places, rules, cfg.prefixes, files_at)

    def name(self, path: Path, written: str) -> None:
        """The address of a page: its path without `.md`, which stays the same as long as the file stays where it is."""
        key = first = re.sub(r"[^\w./-]+", "-", re.sub(r"\.md$", "", written))
        while key in self.keys.values():
            key = f"{first}-{sum(each.startswith(first) for each in self.keys.values()) + 1}"
        self.keys[path] = key

    def subject(self, number: int, area: Area) -> dict:
        """An area of the knowledge base as the page shows it: a name, a colour, and its folders side by side."""
        parts = [("", area)]

        def below(inside: Area, path: str) -> None:
            for part in sorted(inside.parts, key=lambda part: part.title.lower()):
                parts.append((path + part.name, part))
                below(part, f"{path}{part.name}/")
        below(area, "")
        asked = set(re.findall(r"[a-z]+", f"{area.name} {area.title}".lower()))
        (hue, dark), (light_hue, light, words) = HUES[number % len(HUES)]
        settles, otherwise = SETTLES.get(area.authority, ("", ""))
        settles = settles.format(person(area.owner) if area.owner else "the owner")
        return {"id": area.name or "other-pages", "t": area.title, "a": self.about(area), "e": settles, "y": otherwise, "parts": parts,
                "i": next((name for name, words_ in SUBJECT_ICONS.items() if asked & set(words_.split())), "paper"), "style": f"--h:{hue};--d:{dark};--j:{light_hue};--w:{light};--v:{words}"}

    @staticmethod
    def about(area: Area) -> str:
        return ended(capital(plain(area.about)))

    def once(self, ident: str) -> str:
        """`id="..."`, or nothing when the page has that one already (a rule defined twice)."""
        if ident in self.used:
            return ""
        self.used.add(ident)
        return f' id="{esc(ident)}"'

    def item(self, path: Path | None, ident: str) -> str:
        """The `id` of a question or a task, remembered so that other places can lead to it."""
        if path:
            self.items[path] = "#" + ident
        return self.once(ident)

    # -- pieces

    def folded(self, items: list[str], kind: str = "", shown: int = SHOWN) -> str:
        """A list; what goes past `shown` is folded away."""
        def whole(part: list[str]) -> str:
            return f'<ul{f" class={chr(34)}{kind}{chr(34)}" if kind else ""}>{"".join(part)}</ul>'
        if len(items) <= shown + 2:  # never fold away one or two
            return whole(items)
        return whole(items[:shown]) + f'<details class="rest"><summary>{icon("fold")}Show {len(items) - shown} more</summary>{whole(items[shown:])}</details>'

    def link(self, page: Page) -> str:
        return f'<a href="#p/{esc(self.keys[page.path])}">{esc(page.title)}</a>'

    def file_link(self, path: Path, shown: str = "") -> str:
        address, text = self.md.file(path), esc(shown or kb.rel(path, self.view.root))
        return f'<a href="{esc(address)}">{text}</a>' if address else text

    @staticmethod
    def copy(text: str, label: str) -> str:
        return f'<button type="button" class="copy" data-copy="{esc(text)}">{icon("copy")}{label}</button>'

    # -- a page

    def article(self, page: Page) -> str:
        """One page of the knowledge base with its whole text; its headings start at 4."""
        key, base = self.keys[page.path], page.path.parent
        _, body = kb.split_frontmatter(kb.read(page.path))
        extra = ""
        if len(body) > self.room:
            self.left_out += 1
            text = f'<p>The text of this page is not carried along, to keep this file small. It stands in {self.file_link(page.path)}.</p>'
        else:
            self.room -= len(body)
            if page.rules:
                body = page.rest
                extra = f'<div class="rules">{"".join(self.rule(rule, key) for rule in page.rules)}</div>'
            elif self.view.elsewhere and self.view.elsewhere[0] == page.path:
                body = self.view.elsewhere[1]
                extra = f'<div class="kept">{"".join(self.entry(entry, key, base) for entry in self.view.elsewhere[2])}</div>'
            text = self.md.blocks(body, base, 4, f"p/{key}")
        what = f'<p class="what">{esc(ended(plain(page.description)))}</p>' if page.description else ""
        facts = " ".join(filter(None, (ended(esc(plain(page.when))), f"Changed {spoken_date(page.changed)}." if page.changed else "", "It was replaced by a later one." if page.replaced else "", esc(page.old))))
        return (f'<article{self.once(f"p/{key}")}><h3>{esc(page.title)}</h3>{what}{f"<p>{facts}</p>" if facts else ""}'
                f'<div class="body"><div class="prose">{text}</div>{extra}</div><p class="file">File: {self.file_link(page.path)}</p></article>')

    @staticmethod
    def over(until: str) -> str:
        """The last day of a rule when that is all `Until` says and it has passed, otherwise nothing."""
        found = re.fullmatch(r"\W*(?:until |through )?(\d{4}-\d{2}-\d{2})\W*", until, re.I)
        return found.group(1) if found and found.group(1) < dt.date.today().isoformat() else ""

    def rule(self, rule: Rule, key: str) -> str:
        base, fields = rule.page.parent, rule.fields
        source = fields.get("source", "")
        who = re.split(r"[,;.(]", source, maxsplit=1)[0].strip() if source else ""
        said = [capital(plain(who)) if who and not re.match(r"^\d{4}-", who) else "", spoken_date(rule.date) if rule.date else ""]
        out = [f"<h4>{self.md.inline(rule.title, base)}</h4>"]
        if rule.red:
            out.append(f'<p class="never">{icon("stop")}Red line: never to be crossed</p>')
        elif self.over(fields.get("until", "")):
            out.append(f'<p class="now">{icon("clock")}<span>It held until {spoken_date(self.over(fields["until"]))}, which is over</span></p>')
        elif fields.get("until"):
            out.append(f'<p class="now">{icon("clock")}<span>For now, until {self.md.inline(re.sub(r"^until ", "", fields["until"], flags=re.I).rstrip("."), base)}</span></p>')
        out.append(self.md.blocks(rule.statement or rule.body, base, 5))
        if rule.statement:
            if fields.get("why"):
                out.append(f'<div class="why">{self.md.blocks("**Why:** " + fields["why"], base, 5)}</div>')
            if rule.more:
                out.append(self.md.blocks(rule.more, base, 5))
            rest = [(name, text) for name, text in fields.items() if text and name not in ("rule", "why", "red line", *(() if rule.red else ("until",)))]
            told = "".join(f"<dt>{esc(capital(name))}</dt><dd>{self.md.blocks(text, base, 5)}</dd>" for name, text in rest)
            out.append(f'<details><summary>{icon("fold")}{esc(", ".join(filter(None, said)) or "Details")}</summary><dl>{told}<dt>Name</dt><dd>{esc(rule.ident)}</dd></dl></details>')
        return f'<section{self.once(f"p/{key}/{rule.ident}")}{" class=" + chr(34) + "red" + chr(34) if rule.red else ""}>{"".join(out)}</section>'

    def entry(self, entry: Elsewhere, key: str, base: Path) -> str:
        """Another knowledge base: what it answers, and how people and AI helpers get there."""
        away = "http" in entry.start
        tool = re.match(r"`([^`]+)`|([\w./-]+)", entry.tool)
        helpers = f"ask with the tool <code>{esc(tool.group(1) or tool.group(2))}</code>" if tool else "no tool; they open the same address" if away else "read the same file"
        rows = [("person", "People", self.md.inline(entry.start, base) or "not written down"), ("plug", "AI helpers", helpers), ("chat", "Kept by", self.md.inline(entry.kept_by.rstrip("."), base))]
        listed = "".join(f"<div><dt>{icon(name)}{label}</dt><dd>{text}</dd></div>" for name, label, text in rows if text)
        about = f"<p>{self.md.inline(capital(entry.answers), base)}</p>" if entry.answers else ""
        return f'<section{self.once(f"p/{key}/{slug(entry.title)}")}><h4>{icon("globe" if away else "paper")}{esc(entry.title)}</h4>{about}<dl>{listed}</dl>{self.md.blocks(entry.rest, base, 5)}</section>'

    # -- the knowledge

    def knowledge(self) -> str:
        out = []
        for subject in self.subjects:
            for folder, area in subject["parts"]:
                if folder:
                    about = f'<p class="what">{esc(self.about(area))}</p>' if area.about else ""
                    head = f'<h2>{esc(subject["t"])}: {esc(area.title)}</h2>{about}'
                else:
                    said = " ".join(filter(None, (subject["a"], f'Last word: {subject["e"]}. {subject["y"]}' if subject["e"] else "")))
                    head = f'<h2>{esc(subject["t"])}</h2>' + (f'<p class="what">{esc(said)}</p>' if said else "")
                place = "/".join(filter(None, ("s", subject["id"], folder)))
                out.append(f'<section{self.once(place)} style="{subject["style"]}">{head}{"".join(map(self.article, area.pages))}</section>')
        return "".join(out)

    def contents(self) -> str:
        """The list of everything, for a browser without scripts."""
        items = []
        for subject in self.subjects:
            inside = ""
            for folder, area in subject["parts"]:
                pages = "".join(f"<li>{self.link(page)}</li>" for page in area.pages)
                inside += f'<li><a href="#s/{esc(subject["id"])}/{esc(folder)}">{esc(area.title)}</a><ul>{pages}</ul></li>' if folder else pages
            items.append(f'<li><a href="#s/{esc(subject["id"])}">{esc(subject["t"])}</a><ul>{inside}</ul></li>')
        items.append('<li><a href="#now">Where things stand</a></li>')
        return f'<nav aria-label="Contents"><h2>Contents</h2><ul>{"".join(items)}</ul></nav>'

    # -- the project

    def board(self) -> str:
        """Where everything stands, in four groups. `few` shows on the home page, `all` on the page of the project."""
        view = self.view
        ask, work, later, decided = [], [], [], []
        for q in sorted(view.questions, key=lambda q: q.who.lower() != "owner"):  # the owner reads this page: their own come first
            who = person(q.who) if q.who else ""
            when = capital(q.when) if q.when else "When it comes up"
            told = f"{ended(self.md.inline(when))}{f'<span class="who"> {esc(capital(who))} decides.</span>' if who else ''}"
            more = f'<div class="all">{self.md.blocks(q.more, view.root)}</div>' if q.more else ""
            ask.append(f'<li{self.item(q.path, f"now/ask/{slug(plain(q.text))[:60]}")} data-who="{esc(who)}"><b>{self.md.inline(q.text)}</b><span class="few">{self.md.inline(when)}</span>{more}<span class="all">{told}</span>'
                       f'<p class="all">{self.copy(f"About the open question {chr(34)}{plain(q.text)}{chr(34)}: my answer is ", "Copy to answer")}</p></li>')
        for plan in view.plans:
            work.append(f'<li><b>{self.link(plan)}</b><p class="all">{self.md.inline(plan.description, plan.path.parent)}</p>'
                        + (f'<span class="all">Last changed {spoken_date(plan.changed, False)}</span>' if plan.changed else "") + "</li>")
        for item in view.backlog:
            first, rest = first_part(item.text)
            named = item.title and not slug(plain(first)).startswith(slug(item.title))  # a name that is only the start of the sentence says less than the sentence
            head, text = (item.title, item.text) if named else (first, rest)
            more = self.md.blocks(text, view.root) if plain(text) != plain(head) else ""
            later.append(f'<li{self.item(item.path, f"now/later/{slug(plain(head))[:60]}")}><b>{self.md.inline(head)}</b>{f"<div class={chr(34)}all{chr(34)}>{more}</div>" if more else ""}</li>')
        def same(one: str, other: str) -> bool:
            return plain(one).rstrip(".").lower() == plain(other).rstrip(".").lower()
        settled = [(page.date, self.link(page), "" if same(page.description, page.title) else self.md.inline(page.description, page.path.parent, links=False), "") for page in view.decisions]
        for page in view.rules:
            for rule in page.rules:
                title = f'<a href="#p/{esc(self.keys[page.path])}/{esc(rule.ident)}">{esc(plain(rule.title))}</a>'
                said = shortened(first_part(rule.statement or rule.body)[0])
                settled.append((rule.date, title, "" if same(said, rule.title) else self.md.inline(said, page.path.parent, links=False), "over since then" if self.over(rule.fields.get("until", "")) else "for now" if rule.fields.get("until") else ""))
        for date, title, text, until in sorted(settled, key=lambda one: one[0], reverse=True):
            told = capital(", ".join(filter(None, (spoken_date(date) if date else "", until))))
            decided.append(f'<li data-on="{month_of(date)}"><b>{title}</b>{f"<p class={chr(34)}all{chr(34)}>{text}</p>" if text else ""}{f"<span class={chr(34)}all{chr(34)}>{told}</span>" if told else ""}</li>')
        groups = [("ask", "ask", "Needs an answer", ask, "No question is waiting."), ("work", "pulse", "Under way", work, "Nothing is being worked on."),
                  ("later", "clock", "Not started", later, "Nothing is waiting to be picked up."), ("decided", "check", "Decided", decided, "Nothing has been written down yet.")]
        return '<div class="kan">' + "".join(
            f'<section class="col {name}"{self.once(f"now/{name}")}><h3>{icon(sign)}{label}<b>{len(items) or ""}</b></h3>{self.folded(items) if items else f"<p>{none}</p>"}</section>'
            for name, sign, label, items, none in groups) + "</div>"

    def lately(self) -> str:
        """What happened on the newest days, and how many pages changed in each week."""
        rows = []
        for day in self.view.days:
            grouped: dict[str, list[str]] = {}
            for what, name, path in day.changes:
                place = self.md.rules[str(path)][1] if str(path) in self.md.rules else self.places.get(path) or (self.items.get(path) or self.places.get(path.parent) if path.is_file() else None)
                grouped.setdefault(what, []).append(f'<a href="{esc(place)}">{esc(plain(name))}</a>' if place else esc(plain(name)))
            for what, names in grouped.items():
                shown = ", ".join(names[:5]) + (f'<details class="rest"><summary>and {len(names) - 5} more</summary><span>, {", ".join(names[5:])}</span></details>' if len(names) > 5 else "")
                date = "Not saved yet" if day.date == NOW else spoken_date(day.date, False)
                rows.append(f'<li{" class=" + chr(34) + "done" + chr(34) if what == "Decided" else ""}><time>{date}</time><span>{esc(what)}</span><div>{shown}</div></li>')
        if not rows:
            return ""
        past = f'<section class="past"{self.once("now/changed")}><h3>What changed</h3>{self.folded(rows, shown=16)}</section>'
        most = max([count for _, count in self.view.weeks] or [0])
        if not most:
            return f'<div class="then">{past}</div>'
        bars = "".join(f'<i tabindex="0" role="img" data-tip="{many(count, "page")}" data-more="Week of {spoken_date(week, False)}" aria-label="Week of {spoken_date(week, False)}: {many(count, "page")}">'
                       f'<u style="height:{100 * count / most:.0f}%"></u></i>' for week, count in self.view.weeks)
        return (f'<div class="then">{past}<section class="act"><h3>Pages changed each week</h3><div class="bars">{bars}</div>'
                f'<p><span>{spoken_date(self.view.weeks[0][0], False)}</span><span>Week of {spoken_date(self.view.weeks[-1][0], False)}</span></p></section></div>')

    def limits(self) -> str:
        """What must never happen here, and how far AI helpers may go."""
        view, parts = self.view, []
        if view.never:
            name = re.compile(r"^\W*" + self.md.ident.pattern + r"\W*")
            parts.append("<h4>Never</h4>" + self.folded([f'<li>{icon("stop")}<span>{self.md.inline(name.sub("", item))}</span></li>' for item in view.never], "never"))
        names = {"do freely": "AI helpers do on their own", "ask first": "AI helpers do only after asking", "when blocked": "When AI helpers are stuck"}
        parts += [f"<h4>{esc(names.get(name.lower(), name))}</h4><p>{self.md.inline(capital(text))}</p>" for name, text in view.limits if name]
        rest = "".join(f"<li>{self.md.inline(capital(text))}</li>" for name, text in view.limits if not name)
        parts += [f"<h4>Also agreed</h4><ul>{rest}</ul>"] if rest else []
        return f'<section{self.once("now/limits")}><h3>Limits</h3>{"".join(parts)}</section>' if parts else ""

    def mistakes(self) -> str:
        items = self.view.mistakes
        if not items:
            return ""
        again = sum(item.repeated for item in items)
        rows = []
        for item in items:
            told = ". ".join(filter(None, (spoken_date(item.date) if item.date else "", "Pointed out before" if item.repeated else "")))
            rows.append(f'<li>{self.md.blocks(item.text, self.view.root)}{f"<span>{told}</span>" if told else ""}</li>')
        return (f'<section{self.once("now/mistakes")}><h3>What went wrong</h3><p>Mistakes AI helpers made here, kept so that they are not made twice.'
                f'{f" {again} of them had been pointed out before." if again else ""}</p>{self.folded(rows, "told", 5)}</section>')

    def health(self) -> str:
        view = self.view
        if view.errors:
            lead = f"The check found {many(len(view.errors), 'mistake')} in how these notes are kept. Ask your AI helper to run the check and fix {'it' if len(view.errors) == 1 else 'them'}."
        else:
            lead = "The check found no mistakes in how these notes are kept. It cannot tell whether what they say is still true."
        parts = [f"<p>{lead}</p>"]
        for name, lines in (("mistake", view.errors), ("remark", view.warnings)):
            if lines:
                items = "".join(f"<li>{self.md.inline(line)}</li>" for line in lines[:100])
                items += f"<li>And {len(lines) - 100} more; the check itself names them all.</li>" if len(lines) > 100 else ""
                parts.append(f'<details class="rest"><summary>{icon("fold")}Show {many(len(lines), name)}</summary><ul class="told">{items}</ul></details>')
        if self.left_out:
            parts.append(f'<p>{capital(many(self.left_out, "page"))} listed without the text, to keep this file small.</p>')
        return f'<section{self.once("now/health")}><h3>State of these notes</h3>{"".join(parts)}</section>'

    def project(self) -> str:
        return (f'<section{self.once("now")}><h2>Where things stand</h2><p class="what">What needs an answer, what is being worked on, and what was decided.</p>'
                f'<div class="inside">{self.board()}{self.lately()}<div class="notes">{self.limits()}{self.mistakes()}{self.health()}</div></div></section>')

    # -- what is neither a subject nor the project

    def more(self) -> str:
        view, parts = self.view, []
        for title, about, pages in (("Records", "What was seen or done on one day. Not updated afterwards.", view.records),
                                    ("Earlier choices", "Each was replaced by a later one.", view.replaced),
                                    ("Old pages nobody has checked", "They may be wrong. Do not rely on them.", view.unchecked)):
            if pages:
                rows = [f"<li>{self.link(page)}{f'<span>{spoken_date(page.date)}</span>' if page.date else ''}</li>" for page in pages]
                parts.append(f"<section><h3>{title}</h3><p>{about}</p>{self.folded(rows)}</section>")
        for title, paths in view.files:
            rows = [f"<li>{self.file_link(path, path.name)}</li>" for path in paths]
            parts.append(f"<section><h3>{title}</h3><p>Opens the file itself.</p>{self.folded(rows)}</section>")
        return (f'<section{self.once("more")}><h2>Records and sources</h2><p class="what">What was kept beside the knowledge: dated records, outside material and earlier choices.</p>'
                f'<div class="inside"><div class="notes">{"".join(parts)}</div></div></section>') if parts else ""

    # -- the whole

    def data(self, articles: dict[str, str]) -> str:
        """What the script of the page needs to know of each page: where it belongs, and what it goes with."""
        view, keys = self.view, self.keys
        rules = {self.keys[page.path]: page for page in view.rules}
        elsewhere = keys[view.elsewhere[0]] if view.elsewhere else ""
        entries = [{"id": slug(entry.title), "t": entry.title, "a": plain(entry.answers), "k": plain(entry.kept_by).rstrip(".")} for entry in view.elsewhere[2]] if view.elsewhere else []
        names = {entry["id"] for entry in entries}
        out: dict[str, dict] = {}

        def add(page: Page, subject: str, folder: str, beside: list[str] | None = None) -> None:
            key = keys[page.path]
            near, rule_links, away = [], [], []
            for address in dict.fromkeys(html.unescape(found) for found in re.findall(r'href="#p/([^"]+)"', articles.get(key, ""))):
                target = next((address.rsplit("/", back)[0] for back in range(address.count("/") + 1) if address.rsplit("/", back)[0] in articles), "")
                part = address[len(target) + 1:]
                if target == elsewhere and part in names:
                    away.append(part)
                elif target and target not in (key, elsewhere):
                    near.append(target)
                    rule = next((rule for rule in rules[target].rules if rule.ident == part), None) if target in rules else None
                    if rule and key not in rules:
                        rule_links.append([plain(rule.title), int(rule.red), address])
            later = [next((other.title for other in view.decisions + view.replaced if other.path == page.by), ""), keys.get(page.by, "")] if page.replaced else None
            row = {"v": later, "t": page.title, "w": plain(page.description), "a": page.also, "b": plain(page.when), "f": self.md.file(page.path) or "", "p": kb.rel(page.path, view.root),
                   "c": page.changed, "o": page.old, "s": subject, "d": folder, "z": beside, "l": list(dict.fromkeys(near)), "x": away, "r": rule_links, "n": [], "up": ""}
            out[key] = {name: value for name, value in row.items() if value or name in ("t", "w", "s", "d", "l", "x", "n")}

        for subject in self.subjects:
            for folder, area in subject["parts"]:
                for page in area.pages:
                    add(page, subject["id"], folder)
        for label, place, pages in self.others:
            for page in pages:
                add(page, "", "", [label, place])
        details = {keys[page.path] for area in view.areas for page in pages_of(area) if page.detail}
        for key, page in out.items():  # a page in references/ stands under the first page of its folder that sends a reader there
            for below in page["l"]:
                if below in details and key not in details and "up" not in out[below] and (out[below]["s"], out[below]["d"]) == (page["s"], page["d"]):
                    out[below]["up"] = key
                    page["n"].append(below)
        for page in out.values():
            page["n"].sort(key=lambda key: out[key]["t"].lower())
        for key, page in out.items():
            page["l"] = [other for other in page["l"] if other not in page["n"] and page.get("up") != other]
        for key, page in list(out.items()):  # a link counts from both sides
            for other in page["l"]:
                if key not in out[other]["l"] and key not in out[other]["n"]:
                    out[other]["l"].append(key)
        subjects = []
        for subject in self.subjects:
            folders = [{"id": folder, "t": area.title, "a": self.about(area), "pages": [keys[page.path] for page in area.pages if "up" not in out[keys[page.path]]]} for folder, area in subject["parts"]]
            subjects.append({**{name: subject[name] for name in ("id", "t", "a", "e", "y", "i", "style")}, "pages": folders[0]["pages"], "folders": [one for one in folders[1:] if one["pages"]]})
        about = {"name": view.title, "made": view.made.date().isoformat(), "start": [keys[path] for path in view.start], "subjects": subjects, "pages": out, "ext": entries,
                 "other": elsewhere, "icons": ICONS, "errors": len(view.errors), "questions": len(view.questions), "never": len(view.never), "work": len(view.plans), "later": len(view.backlog),
                 "decided": len(view.decisions) + sum(len(page.rules) for page in view.rules), "more": len(view.records) + len(view.unchecked) + len(view.replaced) + sum(len(paths) for _, paths in view.files)}
        return json.dumps(about, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    def document(self) -> str:
        view = self.view
        knowledge = self.knowledge()
        project = self.project()
        more = self.more()
        rest = "".join(self.article(page) for _, _, pages in self.others for page in pages)
        rest = f'<section><h2>Decisions, plans and records in full</h2>{rest}</section>' if rest else ""
        intro = self.md.blocks(view.intro, view.root) if view.intro else ""
        made = f"{spoken_date(view.made.date().isoformat())}, {view.made:%H:%M}"
        body = (f'<header id="home"><h1>{esc(view.title)}</h1><div class="intro">{intro}</div></header>{self.contents()}{knowledge}{project}{more}{rest}'
                f'<footer><p>Made on <time datetime="{view.made.isoformat(timespec="minutes")}">{made}</time><span id="age"></span> from the files of this knowledge base. A change belongs in the files, not here.</p>{self.repository()}</footer>')
        body = self.without_dead_links(body)
        articles = {key: text for key, text in re.findall(r'<article id="p/([^"]+)">(.*?)</article>', body, re.S)}
        articles = {html.unescape(key): text for key, text in articles.items()}
        policy = (f"default-src 'none'; img-src data:; style-src '{digest(STYLE)}'; style-src-attr 'unsafe-inline'; "
                  f"script-src '{digest(FIRST_SCRIPT)}' '{digest(SCRIPT)}'; base-uri 'none'; form-action 'none'")
        summary = plain(first_part(view.intro)[0]) if view.intro else ""
        text = f"""<!DOCTYPE html>
{MARK}
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<meta name="description" content="{esc(shortened(summary, 200))}">
<title>{esc(view.title)}</title>
<link rel="icon" href="data:,">
<style>{STYLE}</style>
<script>{FIRST_SCRIPT}</script>
</head>
<body>
<div id="app"></div>
<main id="everything">
{body}
</main>
<script type="application/json" id="data">{self.data(articles)}</script>
<script>{SCRIPT}</script>
</body>
</html>
"""
        return re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)

    def repository(self) -> str:
        """On a website: the way to the project itself, for someone who came to the page first."""
        found = re.match(r"(https?://.+?)/blob/", self.files_at or "")
        return f'<p><a href="{esc(found.group(1))}" rel="noopener">The repository of this knowledge base</a></p>' if found else ""

    @staticmethod
    def without_dead_links(body: str) -> str:
        """A link to a part that is not there leads to its page instead, and one that leads nowhere loses its link."""
        ids = {html.unescape(found) for found in re.findall(r' id="([^"]+)"', body)}

        def mended(found: re.Match) -> str:
            place = html.unescape(found.group(1))
            while place and place not in ids:
                place = place.rpartition("/")[0]
            return f'<a href="#{esc(place)}"{found.group(2)}>{found.group(3)}</a>' if "/" in place or place in ("now", "more", "home") else found.group(3)
        return re.sub(r'<a href="#([^"]+)"([^>]*)>(.*?)</a>', mended, body, flags=re.S)


def plain(text: str) -> str:
    """The words of a line of markdown, without its marks."""
    return html.unescape(re.sub(r"<[^>]+>", "", Markdown(Path("/"), {}, {}, []).inline(text, links=False)))


def month_of(iso: str) -> str:
    return f"{MONTHS[int(iso[5:7]) - 1]} {iso[:4]}" if re.match(r"\d{4}-(0[1-9]|1[0-2])-", iso) else ""


def digest(text: str) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


# ---------------------------------------------------------------- how it looks and behaves

LIGHT = "color-scheme:light;--g:oklch(.99 .003 250);--s:oklch(.958 .008 250);--p:oklch(.945 .01 250);--i:oklch(.24 .03 258);--t:oklch(.36 .03 255);--m:oklch(.46 .03 255);--l:oklch(.86 .016 255);--f:oklch(.62 .03 256);--a:oklch(.45 .13 250);--ink:oklch(.99 .003 250);--k1:.915 .065;--k2:.87 .09;--k3:.4 .07;--k4:.27 .04;--k5:.7 .13;--wait:oklch(.52 .11 75);--wait-b:oklch(.935 .055 88);--wait-t:oklch(.4 .08 75);--red:oklch(.52 .17 25);--red-b:oklch(.9 .05 22);--red-t:oklch(.4 .13 25);--red-p:oklch(.955 .02 22);--red-m:oklch(.45 .05 25);--go:oklch(.5 .12 240);--ok:oklch(.47 .12 152);--bar:oklch(.55 .13 240);--line:oklch(.56 .06 255);--dark:oklch(.96 .006 255);--tip:oklch(.84 .02 255)"

STYLE = """
*{box-sizing:border-box}[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
:root{color-scheme:dark;
--g:oklch(.185 .03 258);--s:oklch(.15 .025 258);--p:oklch(.232 .033 258);--i:oklch(.955 .008 250);--t:oklch(.86 .02 250);--m:oklch(.765 .026 252);--l:oklch(.315 .034 256);--f:oklch(.5 .04 256);--a:oklch(.86 .1 225);--ink:oklch(.17 .03 258);
--k1:.262 .05;--k2:.32 .06;--k3:.8 .05;--k4:.92 .02;--k5:.42 .07;
--wait:oklch(.84 .14 85);--wait-b:oklch(.3 .055 80);--wait-t:oklch(.92 .08 90);--red:oklch(.75 .15 25);--red-b:oklch(.36 .1 25);--red-t:oklch(.93 .05 25);--red-p:oklch(.265 .06 22);--red-m:oklch(.84 .035 25);--go:oklch(.76 .1 235);--ok:oklch(.79 .14 152);
--bar:oklch(.72 .12 235);--line:oklch(.64 .05 250);--dark:oklch(.13 .02 258);--tip:oklch(.38 .03 258);
--text:"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,"Helvetica Neue","Noto Sans",sans-serif;--sign:Bahnschrift,"DIN Alternate","Avenir Next","Segoe UI",system-ui,sans-serif;--code:ui-monospace,"Cascadia Mono","SF Mono",Consolas,monospace}
:root.light{@LIGHT@}
/* --c is the colour of a subject, --x the same for words: on dark one tone does both, on light words need a darker one */
[style*="--h:"]{--c:oklch(var(--d) var(--h));--x:var(--c)}.light [style*="--h:"]{--h:var(--j)!important;--c:oklch(var(--w) var(--h));--x:oklch(var(--v) var(--h))}
body{margin:0;background:var(--g);color:var(--i);font:1rem/1.55 var(--text);overflow-wrap:break-word}
h1,h2,h3,h4,h5,h6,p,ul,ol,dl,dd,figure{margin:0}ul,ol{padding:0;list-style:none}h1,h2,h3,h4,h5,h6{text-wrap:balance;line-height:1.2;font-size:1rem}p,li{text-wrap:pretty}i,u,em{font-style:normal;text-decoration:none}
a{color:inherit;text-underline-offset:.2em;text-decoration-thickness:1px}a:hover{text-decoration-thickness:2px}button,select{font:inherit;color:inherit}button{background:none;border:0;padding:0;cursor:pointer;text-align:left}
:focus-visible{outline:3px solid var(--a);outline-offset:2px;border-radius:4px}main:focus{outline:none}::selection{background:var(--a);color:var(--ink)}
.ic{width:1.2em;height:1.2em;flex:none;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
summary{display:flex;align-items:center;gap:.4rem;cursor:pointer;list-style:none}summary::-webkit-details-marker{display:none}summary .ic{width:1rem;height:1rem}details[open]>summary .ic{transform:rotate(90deg)}

/* everything on one page: what a browser without scripts shows */
.js #everything{display:none}#everything{max-width:50rem;margin:0 auto;padding:2.5rem 1.5rem 4rem}#everything button{display:none}
#everything>section,#everything>nav{margin-top:3.5rem;padding-top:1.75rem;border-top:1px solid var(--l)}#everything h2{font:600 2rem/1.15 var(--sign);color:var(--x,inherit)}#everything article{margin-top:2.5rem}#everything h3{font:600 1.5rem/1.2 var(--sign);margin-bottom:.6rem}#everything h4{font-size:1.125rem;margin-top:1.5rem}
#everything .rules h4,#everything .kept h4{margin-top:0}#everything .intro>*+*{margin-top:.6rem}#everything nav ul ul{margin-left:1.25rem}#everything nav li{margin-top:.25rem}#everything .body{margin-top:1rem}#everything .file,#everything .few,#everything footer{color:var(--m);margin-top:1rem;font-size:.9375rem}#everything .few,#everything .copy{display:none}

.d{display:grid;grid-template-columns:18.5rem minmax(0,1fr)}
.d>main{--px:3;min-height:100dvh;min-width:0;display:flex;flex-direction:column}.inner{padding:1.75rem calc(var(--px)*1rem) 3rem}
.d footer{margin-top:auto;padding:1rem calc(var(--px)*1rem) 1.5rem;color:var(--m);font-size:.9375rem}.d footer a{color:var(--a)}

/* the menu: coloured blocks that open and close */
.top{display:none}.brand{font:600 1.375rem/1.2 var(--sign);text-decoration:none}
.side{position:sticky;top:0;height:100dvh;background:var(--s);display:flex;flex-direction:column;padding:1.15rem .75rem .75rem}
.head{padding:0 .35rem}.title{display:flex;align-items:start;justify-content:space-between;gap:.75rem}.shade{flex:none;display:grid;place-items:center;width:2rem;height:2rem;margin:-.2rem -.2rem 0 0;border-radius:7px;color:var(--m)}.shade:hover,.shut:hover{color:var(--i);background:var(--p)}.shut{display:none}
.find{position:relative;margin-top:.8rem}.find label,.count{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.find>div{display:flex;align-items:center;gap:.5rem;border:1px solid var(--f);border-radius:7px;padding:0 .65rem;color:var(--m);background:var(--g)}.find>div:focus-within{outline:3px solid var(--a);outline-offset:1px}.find input::placeholder{color:var(--m);opacity:1}.find input{flex:1;min-width:0;height:2.3rem;font:inherit;color:var(--i);background:none;border:0;outline:0}
.found q{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;quotes:none;margin-top:.15rem;font-size:.875rem;color:var(--m)}.found mark{background:none;color:var(--i);font-weight:600}.hit{background:var(--wait-b);color:var(--wait-t);border-radius:4px;box-shadow:0 0 0 .3rem var(--wait-b)}.hit a{color:inherit!important}.found{position:absolute;z-index:8;top:100%;left:0;width:26rem;max-width:calc(100vw - 2.5rem);margin-top:.4rem;background:var(--p);border:1px solid var(--f);border-radius:8px;padding:.35rem}.found a{display:block;padding:.45rem .65rem;border-radius:5px;text-decoration:none;line-height:1.35}.found a:hover{background:var(--l)}.found b{display:block;font-weight:600}.found span{font-size:.875rem;color:var(--x,var(--m))}.found .none{padding:.5rem .65rem;color:var(--m)}
.home{display:flex;align-items:center;gap:.6rem;margin:.7rem -.1rem 0;padding:.45rem .6rem;border-radius:7px;text-decoration:none;font-weight:600}.home:hover{background:var(--p)}.home[aria-current]{background:var(--i);color:var(--ink)}
.know{flex:1;min-height:6rem;overflow-y:auto;scrollbar-width:thin;scrollbar-color:var(--l) transparent;margin:.6rem -.25rem .6rem 0;padding-right:.25rem}.label{display:flex;justify-content:space-between;align-items:baseline;padding:.2rem .45rem .45rem;font-size:.875rem;color:var(--m)}.label h2{font-size:inherit;font-weight:400}.label button{text-decoration:underline;text-underline-offset:.2em;text-decoration-thickness:1px}.label button:hover{color:var(--i)}
.block{background:oklch(var(--k1) var(--h));border-radius:8px;margin-bottom:.35rem;padding:.2rem}.bar{display:flex;align-items:center;border-radius:6px}.bar:hover{background:oklch(var(--k2) var(--h))}.bar>a{flex:1;min-width:0;padding:.36rem .1rem;text-decoration:none;font:600 1.0625rem/1.3 var(--sign);color:var(--x)}.bar>span{padding:0 .6rem;font-size:.875rem;color:oklch(var(--k3) var(--h));font-variant-numeric:tabular-nums}
.fold{width:2rem;height:2.1rem;display:grid;place-items:center;flex:none;color:oklch(var(--k3) var(--h))}.fold .ic{width:1.05rem;height:1.05rem}.fold[aria-expanded=true] .ic{transform:rotate(90deg)}
.light .block:not(.project,.extra){background:color-mix(in oklab,var(--c) 17%,white)}.light .block:not(.project,.extra)>.bar{background:color-mix(in oklab,var(--c) 38%,white)}.light .block:not(.project,.extra)>.bar:hover{background:color-mix(in oklab,var(--c) 52%,white)}.light .block>.bar>.fold{align-self:stretch;height:auto;border-radius:6px 0 0 6px;background:var(--c);color:var(--ink)}.light .block>.bar>.fold+a{padding-left:.6rem}.light .block>.bar .fold .ic{stroke-width:2.4}
.block ul{padding:0 0 .3rem}.block li>a{display:block;padding:.3rem .6rem .3rem 2.05rem;border-radius:6px;text-decoration:none;line-height:1.4;font-size:.9688rem;color:oklch(var(--k4) var(--h))}.block li>a:hover{background:oklch(var(--k2) var(--h))}
.folder{margin:.15rem 0 .15rem 1.15rem}.folder .bar>a{font:560 .9688rem/1.4 var(--text);color:oklch(var(--k4) var(--h));padding:.24rem 0}.folder>ul{margin-left:1rem;border-left:2px solid oklch(var(--k5) var(--h));padding:0 0 .1rem .1rem}.folder li>a{padding-left:1.1rem}
.below{padding:0 0 .15rem!important;margin-left:2.05rem;border-left:2px solid oklch(var(--k5) var(--h))}.below li>a{padding-left:.75rem!important;font-size:.9375rem!important}.folder .below{margin-left:1.1rem}
.block [aria-current]{background:var(--x)!important;color:var(--ink)!important;font-weight:640!important;border-radius:6px}.bar>a[aria-current]{padding-left:.5rem}
.project,.block.extra{--h:258;--c:var(--i);--x:var(--i);background:var(--p)}.project{margin:0;flex:none}.project .bar>a,.extra .bar>a{padding:.36rem .6rem}.project li>a{padding:.26rem .6rem;display:flex;justify-content:space-between}.project li b{font-weight:400;color:var(--m)}.project [aria-current] b{color:inherit}.project .bar:hover,.project li>a:hover,.extra .bar:hover{background:var(--l)}

.crumbs ol{display:flex;flex-wrap:wrap;align-items:center;font-size:.9375rem;color:var(--t)}.crumbs li{display:flex;align-items:center}.crumbs li+li::before{content:"";width:.42rem;height:.42rem;border:solid color-mix(in oklab,var(--c) 55%,var(--g));border-width:1.5px 1.5px 0 0;rotate:45deg;margin:0 .75rem 0 .55rem}.crumbs a{display:inline-flex;align-items:center;gap:.4rem;padding:.3rem 0;color:var(--i)}
#tip{position:fixed;z-index:20;max-width:19rem;background:var(--i);color:var(--ink);border-radius:7px;padding:.5rem .75rem;font-size:.9375rem;line-height:1.4;pointer-events:none;box-shadow:0 8px 24px rgb(0 0 0/.35)}#tip b{display:block;font-weight:650}#tip span{color:var(--tip)}
h1{font:600 2.5rem/1.1 var(--sign);letter-spacing:-.01em}.what{font-size:1.1875rem;line-height:1.5;margin-top:.6rem;max-width:58ch;color:var(--t)}
.copy{display:inline-flex;align-items:center;gap:.55rem;border:1px solid var(--f);border-radius:7px;padding:.35rem .7rem;font-size:.9375rem;line-height:1.35}.copy:hover{background:var(--p);border-color:var(--m)}
.go{display:inline-flex;align-items:center;gap:.7rem;padding:.5rem .95rem;border-radius:8px;background:var(--x,var(--i));color:var(--ink);font-weight:640;text-decoration:none}.go:hover{text-decoration:underline}
.rest{margin-top:.75rem;font-size:.9688rem}.rest>summary{color:var(--a);padding:.2rem 0}.rest>summary:hover{text-decoration:underline;text-underline-offset:.2em}.rest>a,p.rest a,li.rest a{color:var(--a)!important}

/* the coloured head of every subject and page */
.band{position:relative;overflow:hidden;background:color-mix(in oklab,var(--c) 17%,var(--g));padding:1.1rem calc(var(--px)*1rem) 1.75rem}.light .band{background:color-mix(in oklab,var(--c) 24%,var(--g))}.band.plain{--c:oklch(.7 .05 250);--x:var(--c)}.light .band.plain{--c:oklch(.55 .05 250)}.band>*{position:relative;z-index:1}.band h1{margin-top:1.4rem}.band .mark{position:absolute;z-index:0;right:calc(var(--px)*1rem);top:50%;translate:0 -50%;color:color-mix(in oklab,var(--c) 42%,var(--g))}.mark .ic{width:9.5rem;height:9.5rem;stroke-width:1.1;display:block}
.facts{display:flex;flex-wrap:wrap;gap:.45rem 1.75rem;margin-top:1.15rem;font-size:.9688rem}.facts li{display:flex;align-items:start;gap:.5rem}.facts .ic{color:var(--x);margin-top:.15rem}
.ride{display:flex;margin:1.35rem 0 -.2rem}.ride li{flex:0 1 3.25rem;position:relative}.ride li:last-child{flex:none}.ride li::before{content:"";position:absolute;left:0;right:-5px;top:9px;height:4px;background:var(--c)}.ride li:last-child::before{display:none}.ride a{position:relative;display:block;width:22px;height:22px}.ride i{display:block;width:14px;height:14px;margin:4px;border-radius:50%;background:color-mix(in oklab,var(--c) 17%,var(--g));border:3.5px solid var(--c)}.ride a:hover i,.ride [aria-current] i{background:var(--i)}.ride [aria-current] i{width:22px;height:22px;margin:0;border-width:5px}

/* the text of a page */
.sheet{display:grid;grid-template-columns:minmax(0,47rem) 13.5rem;grid-template-rows:auto 1fr;gap:2.5rem 4rem;padding-top:2.25rem}
.prose{font-size:1.0938rem;line-height:1.65}.prose>*+*,.rules section>*+*,.kept section>*+*{margin-top:1.25rem}.prose>p,.prose>ul:not(.tiles){max-width:66ch}.d .prose>p:first-child{font-size:1.25rem;line-height:1.55}.d .prose h2{font:600 1.5rem/1.2 var(--sign);margin-top:2.75rem}.d .prose>h2:first-child{margin-top:0}.d .prose h3{font-size:1.125rem;font-weight:640;margin-top:2rem}.d .prose h2+*{margin-top:1rem}.d .prose h3+*{margin-top:.65rem}
.prose ul:not([class]),.told ul,dd ul,.rules ul,.kept ul{list-style:disc;padding-left:1.35rem}.prose ol:not([class]),.rules ol,.kept ol{list-style:decimal;padding-left:1.6rem}.prose li li,.prose ul:not([class]) li+li{margin-top:.45rem}.prose li::marker{color:var(--x,var(--m))}.prose a,.info a,.kept a,.rules a,.notes a,#everything a{color:var(--a)}
code{font:.9em/1.5 var(--code);background:var(--l);padding:.12em .4em;border-radius:4px;overflow-wrap:anywhere}blockquote{margin:0;padding:1.1rem 1.4rem;background:var(--p);border-radius:8px}.prose img{display:block;max-width:100%;height:auto;border-radius:8px}hr{border:0;border-top:1px solid var(--l)}
pre{margin:0;padding:1rem 1.2rem 1.15rem;overflow-x:auto;background:var(--dark);border-radius:10px}pre code{font:.9688rem/1.75 var(--code);background:none;padding:0;overflow-wrap:normal}
.steps li{position:relative;padding:.35rem 0 1.35rem 3.75rem;min-height:3.5rem}.steps{counter-reset:n}.steps>li::before{counter-increment:n;content:counter(n);position:absolute;left:0;top:0;width:2.4rem;height:2.4rem;border-radius:50%;display:grid;place-items:center;background:color-mix(in oklab,var(--c) 24%,var(--g));border:2px solid var(--c);font:600 1.125rem/1 var(--sign);z-index:1}.steps>li:not(:last-child)::after{content:"";position:absolute;left:calc(1.2rem - 1.5px);top:2.4rem;bottom:0;width:3px;background:color-mix(in oklab,var(--c) 45%,var(--g))}.steps>li:last-child{padding-bottom:0}.steps li li{padding:0;min-height:0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(12.5rem,1fr));gap:.75rem}.tiles li{background:var(--p);border-radius:10px;padding:1.05rem 1.2rem 1.15rem;font-size:1rem;line-height:1.5}.tiles strong:first-child{display:block;font:600 1.1875rem/1.25 var(--sign);color:var(--x);margin-bottom:.35rem}
.wide-table{background:var(--p);border-radius:10px;overflow-x:auto;padding:.3rem 1.35rem .45rem}table{border-collapse:collapse;width:100%;font-size:1.0313rem;line-height:1.45}th,td{text-align:left;vertical-align:top;padding:.75rem 1.5rem .75rem 0;border-bottom:1px solid var(--l);min-width:6rem}tr:last-child td{border-bottom:0}th{color:var(--m);font-weight:400;font-size:.9375rem}td:first-child{font-weight:620}.val{display:grid;grid-template-columns:3.2rem minmax(4rem,9rem);align-items:center;gap:.6rem}.val b{font-weight:500;text-align:right;font-variant-numeric:tabular-nums}.val i{height:.6rem}.val u{display:block;height:100%;background:var(--c);border-radius:0 3px 3px 0}
.term{border-radius:10px;overflow:hidden;background:var(--dark);border:1px solid var(--l)}.term>div{display:flex;justify-content:space-between;align-items:center;background:var(--p);padding:.4rem .75rem .4rem 1.2rem;font-size:.9375rem;color:var(--m)}.term button{display:flex;align-items:center;gap:.4rem;color:var(--i);padding:.2rem .5rem;border-radius:5px}.term button:hover{background:var(--l)}.term pre{background:none;border-radius:0}.term pre i{color:var(--m)}
.fig{overflow-x:auto;background:var(--p);border-radius:10px;padding:1.75rem}.fig svg{display:block;width:100%;height:auto}.fig .wire path{fill:none;stroke:color-mix(in oklab,var(--c,var(--m)) 60%,var(--m));stroke-width:2}.fig rect{fill:var(--g);stroke:color-mix(in oklab,var(--c,var(--m)) 50%,var(--g));stroke-width:1.75}.fig .main rect{fill:var(--x,var(--m));stroke:none}.fig text{fill:var(--i);font:560 15px var(--text);text-anchor:middle}.fig .main text{fill:var(--ink);font-weight:700}.fig .on{text-anchor:start;font-size:13.5px;font-weight:400;fill:var(--t)}
.old a{color:inherit;font-weight:600}.sheet a.self{color:inherit;text-decoration:none}.sheet a.self:hover{text-decoration:underline}.toc-top{display:none}.skip{position:absolute;left:-99rem;z-index:20;padding:.6rem 1rem;border-radius:7px;background:var(--i);color:var(--g)}.skip:focus{left:1rem;top:1rem}.tell .never .ic,.hello .never .ic{color:var(--red)}.old{display:flex;gap:.6rem;align-items:start;margin-bottom:1.6rem;padding:.75rem 1.1rem;border-radius:8px;background:var(--wait-b);color:var(--wait-t)}.old .ic{margin-top:.15rem}
.rules,.kept{display:grid;gap:.9rem}.prose+.rules:not(:first-child),.prose+.kept{margin-top:1.75rem}.prose:empty+*{margin-top:0}.rules section,.kept section{background:var(--p);border-radius:10px;padding:1.35rem 1.5rem 1.25rem;min-width:0}.d .rules h2,.d .kept h2{font:600 1.375rem/1.2 var(--sign)}.rules section>*+*{margin-top:.6rem}.rules section>p{font-size:1.125rem;line-height:1.55;max-width:62ch}.rules .why{color:var(--m)}.rules .why strong{color:var(--i);font-weight:600}.rules section>p.never,.rules section>p.now{display:inline-flex;align-items:start;gap:.45rem;padding:.25rem .7rem .25rem .5rem;border-radius:6px;font-size:.9375rem;line-height:1.4}.rules .never .ic,.rules .now .ic{margin-top:.1rem}.rules p.never{background:var(--red-b);color:var(--red-t)}.rules p.now{background:var(--wait-b);color:var(--wait-t)}.rules .now a{color:inherit}.rules .red{background:var(--red-p)}.rules .red .why,.rules .red summary,.rules .red dt{color:var(--red-m)}
.rules summary{font-size:.9375rem;color:var(--m);width:fit-content}.rules summary:hover{color:var(--i)}.rules dl{display:grid;grid-template-columns:minmax(6rem,auto) minmax(0,1fr);gap:.4rem 1.25rem;margin-top:.7rem;font-size:.9688rem}.rules dt{color:var(--m)}
.kept h2,.kept h4{display:flex;align-items:center;gap:.6rem}.kept h2 .ic,.kept h4 .ic{color:var(--m)}.kept section>*+*{margin-top:.75rem}.kept dl{display:grid;gap:.55rem}.kept dl div{display:grid;grid-template-columns:9rem minmax(0,1fr);gap:1rem}.kept dt{display:flex;align-items:center;gap:.55rem;color:var(--m)}
.info{grid-row:1/3;grid-column:2;font-size:.9688rem;line-height:1.45;position:sticky;top:2rem;align-self:start}.info section+section{margin-top:1.9rem}.info h2{font-weight:640;margin-bottom:.6rem}.info li+li,.info .rest li{margin-top:.55rem}.info li span{color:var(--m)}.info a.jump{color:var(--i);text-decoration:none}.info a.jump:hover{text-decoration:underline}.with li{position:relative;padding-left:1.35rem}.with li::before{content:"";position:absolute;left:0;top:.34rem;width:.72rem;height:.72rem;border-radius:50%;background:var(--c,var(--m))}.with .away::before{background:none;border:2px solid var(--m)}.with span{display:block;font-size:.9063rem}.must li{display:grid;grid-template-columns:auto 1fr;gap:.55rem}.must .ic{margin-top:.1rem}.must .red .ic{color:var(--red)}
/* previous and next: one row, both halves always the same size */
.way{grid-column:1;display:grid;grid-template-columns:1fr 1fr;gap:1rem;border-top:1px solid var(--l);padding-top:.75rem;align-self:start}.way a{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 .8rem;align-items:center;padding:.6rem .8rem;margin-left:-.8rem;border-radius:9px;text-decoration:none;line-height:1.4}.way a:hover{background:var(--p)}.way .ic{grid-row:1/3;color:var(--x);width:1.35rem;height:1.35rem}.way span{font-size:.9375rem;color:var(--m)}.way .next{grid-column:2;grid-template-columns:minmax(0,1fr) auto;text-align:right;margin:0 -.8rem 0 0}.way .next .ic{grid-column:2}.way .next span,.way .next b{grid-column:1}.way .next span{grid-row:1}

/* home: the ring, with an explanation beside it */
.hello h1{font-size:3rem}.hello .intro{color:var(--t);font-size:1.1875rem;line-height:1.5;margin-top:.5rem;max-width:62ch}.hello .intro>*+*{margin-top:.6rem}.hello .intro ul{list-style:disc;padding-left:1.35rem}.hello .intro a{color:var(--a)}.hello details{margin-top:.5rem;font-size:1rem}.hello summary{color:var(--a);width:fit-content}.hello h2{font-weight:400;color:var(--m);margin-top:1.3rem}.hello ol{display:flex;flex-wrap:wrap;gap:.6rem;margin-top:.55rem}.hello ol a{display:flex;align-items:center;gap:.7rem;padding:.5rem .85rem .5rem .55rem;border-radius:8px;background:var(--p);text-decoration:none;font-weight:600}.hello ol a:hover{background:var(--l)}.hello ol i,.first i{width:1.6rem;height:1.6rem;flex:none;border-radius:50%;display:grid;place-items:center;background:var(--i);color:var(--ink);font:600 1rem/1 var(--sign)}.hello ol .ic{color:var(--m);width:1.05rem;height:1.05rem}
.pair{display:grid;gap:1.25rem;margin-top:1.6rem}.pair.wide{grid-template-columns:minmax(0,1fr) var(--side);gap:1.6rem}.wide .tell{contain:size;overflow:hidden}
.round{min-width:0}.named{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 1rem;margin:1rem 0 .75rem}.named a{display:flex;align-items:baseline;gap:.6rem;padding:.4rem .2rem;color:var(--x);font:600 1rem/1.25 var(--sign);text-decoration:none}.named a:hover{text-decoration:underline}.named i{flex:none;width:.7rem;height:.7rem;border-radius:50%;background:var(--c)}.round figcaption{color:var(--m);font-size:.9375rem;text-align:center;max-width:60ch;margin:.35rem auto 0}.ring{display:block;overflow:visible}.ring path{fill:none}.ring .whole{stroke:var(--c);stroke-width:12}.ring .part{stroke:var(--c);stroke-width:3;stroke-opacity:.75}.l{stroke:var(--line);stroke-width:var(--n);stroke-opacity:var(--o)}.l.out{stroke-dasharray:2 6;stroke-linecap:round}.dim .links{opacity:calc(.07/var(--o))}.dim .sums{opacity:0}.on .l{stroke:var(--c);stroke-opacity:1}.sum .l{stroke-opacity:.8}.on{pointer-events:none}
.dot{fill:var(--c)}.dot.out{fill:var(--g);stroke:var(--m);stroke-width:2.5}.links,.marks{will-change:opacity}.dim .marks{opacity:.3}.dot.me{fill:var(--i);stroke:var(--i);stroke-width:4}.ring text{font-family:var(--sign);font-weight:600;text-anchor:middle;fill:var(--x)}.ring text.soft{fill:var(--m);font-family:var(--text);font-weight:400}.ring a:hover text{text-decoration:underline}
.tell{background:var(--s);border-radius:12px;padding:1.15rem 1.3rem 1.25rem;line-height:1.45;display:flex;flex-direction:column}.tell>div{display:flex;flex-direction:column;flex:1}.tell h2{font:600 1.5rem/1.2 var(--sign)}.tell h2+p{margin-top:.35rem;color:var(--t)}.tell>div>h2{color:var(--x)}.tell .facts{gap:.5rem;margin-top:.8rem;color:var(--t);flex-wrap:nowrap}.tell h3{font-weight:400;font-size:.9375rem;color:var(--m);margin:1.15rem 0 .3rem}.tell p:has(.go){margin-top:auto;padding-top:1.25rem}
.back{display:inline-flex;align-self:start;align-items:center;gap:.45rem;color:var(--m);font-size:.9375rem;margin:-.2rem 0 .7rem -.2rem;padding:.2rem .5rem .2rem .2rem;border-radius:6px}.back:hover{color:var(--i);background:var(--p)}.back .ic{width:1.05rem;height:1.05rem}
.subs{margin:.55rem -.6rem 0}.subs a{display:block;position:relative;padding:.36rem .6rem .4rem 1.75rem;border-radius:7px;text-decoration:none;line-height:1.35}.subs a::before{content:"";position:absolute;left:.6rem;top:.72rem;width:.7rem;height:.7rem;border-radius:50%;background:var(--c)}.subs .away a::before{background:none;border:2px solid var(--m)}.subs a:hover{background:var(--p)}.subs b{display:block;font:600 1.0625rem/1.35 var(--sign)}.subs span{display:block;color:var(--m);font-size:.9375rem}.subs.bare a{padding-left:.6rem}.subs.bare a::before,.first a::before{display:none!important}.subs.bare b{font:620 1rem/1.35 var(--text)}.subs .sub a{margin-left:1.1rem}.first a{padding-left:2.6rem}.first i{position:absolute;left:.6rem;top:.42rem;width:1.45rem;height:1.45rem;font-size:.9375rem}
.dots li a{display:block;position:relative;padding:.2rem .5rem .2rem 1.35rem;border-radius:6px;text-decoration:none}.dots li a::before{content:"";position:absolute;left:0;top:.58rem;width:.66rem;height:.66rem;border-radius:50%;background:var(--c,var(--m))}.dots .away a::before{background:none;border:2px solid var(--m)}.dots li a:hover{text-decoration:underline}
.names{margin:.9rem -.6rem 0}.names a{display:block;padding:.2rem .6rem;border-radius:6px;text-decoration:none}.names a:hover,.bins a:hover{background:var(--p)}
.bins{margin:.7rem -.6rem 0;padding-top:.6rem;border-top:1px solid var(--l)}.bins a{display:flex;align-items:center;gap:.6rem;padding:.26rem .6rem;border-radius:6px;text-decoration:none}.bins b{flex:1;font:600 1.0313rem/1.35 var(--sign);color:var(--x)}.bins span{color:var(--m);font-size:.9375rem}.bins .ic{width:.95rem;height:.95rem;color:var(--m)}
.tell li.rest{margin:0}.tell li.rest a{display:block;padding:.22rem .6rem;text-decoration:underline}.tell .dots li.rest a{padding-left:1.35rem}.tell li.rest a::before{display:none}
.mark:has(.mini){top:0!important;bottom:0;translate:none!important;display:grid;align-items:center;color:inherit!important}.mini{width:10.5rem;height:10.5rem;display:block}.mini path{fill:none;stroke:var(--c);stroke-width:6;opacity:.32}.mini .me{stroke-width:11;opacity:1}.mini .to path{stroke-width:2;opacity:.85}

/* the project */
.ask{--k:var(--wait)}.work{--k:var(--go)}.later{--k:var(--m)}.decided{--k:var(--ok)}
.below-ring{margin-top:2.75rem;padding-top:1.75rem;border-top:1px solid var(--l)}.below-ring>h2{font:600 1.5rem/1.2 var(--sign);margin-bottom:1.1rem}h2 a{text-decoration:none}h2 a:hover{text-decoration:underline}
.d .kan{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2.25rem 1rem;align-items:start}.col{--b:var(--p)}.col.ask{--b:var(--wait-b)}.d .col>h2,.d .col>h3{display:flex;align-items:center;gap:.55rem;font:600 1.25rem/1.2 var(--sign);padding:0 .2rem .8rem}.col>h2>b,.col>h3>b{color:var(--m);font-weight:400}.col>h2 .ic,.col>h3 .ic{color:var(--k)}.col li{background:var(--b);border-radius:9px;padding:.85rem 1rem;line-height:1.42;min-width:0}.col li+li,.col .rest li{margin-top:.55rem}.col li b{font-weight:600}.col li p,.col li .all{margin-top:.3rem;font-size:.9688rem;color:var(--t)}.col li>span{display:block;margin-top:.35rem;font-size:.9063rem;color:var(--m)}.col.ask li>span{color:var(--wait-t)}.col li .copy{border:0;padding:.1rem 0 0;color:var(--wait-t);text-decoration:underline;text-underline-offset:3px}.col li .copy:hover{background:none;color:var(--i)}.col .copy .ic{width:1rem;height:1rem}.col>p{color:var(--m);padding:0 .2rem}.col li li{background:none;padding:0;margin:.2rem 0 0;list-style:disc}.col li ul{padding-left:1.2rem}
.few{display:none!important}.brief .few{display:block!important}.brief .all{display:none!important}
.brief h3 a{display:flex;flex:1;align-items:center;gap:.55rem;text-decoration:none}.brief h3 a:hover span{text-decoration:underline}.brief h3 b{color:var(--m);font-weight:400}.brief li b a{text-decoration-color:var(--f)}
.tabs{display:flex;flex-wrap:wrap;gap:.3rem;margin:1.25rem 0 -.5rem -.7rem}.tabs a{padding:.34rem .62rem;font-size:.9688rem;border-radius:7px;text-decoration:none;color:var(--i)}.tabs a:hover{background:var(--l)}.tabs b{font-weight:400;margin-left:.45rem;color:var(--t)}.tabs [aria-current]{background:var(--i)!important;color:var(--ink);font-weight:640}.tabs [aria-current] b{color:inherit}
.d .cards>h2{margin-top:2.25rem}.d .cards>h2:first-child{margin-top:0}.cards ul:not(li ul){display:grid;grid-template-columns:repeat(auto-fill,minmax(min(23rem,100%),1fr));gap:.75rem}.cards li:not(li li){margin:0;padding:1rem 1.2rem}.cards li b{font-size:1.0625rem}.cards .who{display:none}.cards .here{outline:3px solid var(--k)}.d .one{grid-template-columns:minmax(0,60rem)}.d .inner>.then{margin-top:0;padding-top:0;border-top:0}.d .kan+.then{margin-top:3rem;padding-top:2.25rem;border-top:1px solid var(--l)}
.d .then{display:grid;grid-template-columns:minmax(0,1fr) 22rem;gap:4rem;margin-top:3rem;padding-top:2.25rem;border-top:1px solid var(--l)}.d .then h2,.d .notes h2{font:600 1.25rem/1.2 var(--sign);margin-bottom:1rem}.past li{display:grid;grid-template-columns:7.5rem 8.5rem minmax(0,1fr);gap:1rem;padding:.42rem 0;line-height:1.45}.past time,.past span,.past div{color:var(--m)}.past a{color:var(--i)}.past .done span{color:var(--ok)}.past .done a{font-weight:600}
.bars{display:flex;align-items:flex-end;gap:2px;height:6rem;border-bottom:1px solid var(--f)}.bars i{flex:1;height:100%;display:flex;align-items:flex-end}.bars u{display:block;width:100%;min-height:2px;background:var(--bar);border-radius:3px 3px 0 0}.bars i:hover u{background:var(--i)}.act p{display:flex;justify-content:space-between;color:var(--m);font-size:.9063rem;margin-top:.35rem}
.d .notes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(20rem,100%),1fr));gap:2.5rem 4rem}.d .then+.notes,.d .kan+.notes{margin-top:3rem;padding-top:2.25rem;border-top:1px solid var(--l)}.notes h3,.notes h4{font-weight:640;margin:1.2rem 0 .4rem}.d .notes h3{margin-top:1.75rem}.d .notes h2+h3,.d .notes section>:first-child{margin-top:0}.notes p{color:var(--t)}.notes h2+p,.notes p+ul{margin-bottom:.6rem}.notes li{padding:.3rem 0}.notes ul.never li{display:grid;grid-template-columns:auto minmax(0,1fr);gap:.6rem}.notes .never .ic{color:var(--red);margin-top:.18rem}.told li,.notes li{overflow-wrap:anywhere}.notes li>span{color:var(--m);font-size:.9375rem}.notes li>a+span{margin-left:.75rem}.told li>span{display:block}.told li li{padding:0}

/* a subject: its pages in groups, and a look at the one that was chosen */
.look{display:grid;grid-template-columns:19rem minmax(0,1fr);gap:2.5rem;align-items:start}
.rows section+section{margin-top:.85rem}.rows h2{font:600 1.1875rem/1.25 var(--sign);color:var(--x)}.rows h2>*{font:inherit;border-radius:6px;padding:.22rem .5rem;margin-left:-.5rem;color:inherit;text-decoration:none;display:inline-block}.rows h2>*:hover{background:var(--p)}.rows .on{background:color-mix(in oklab,var(--c) 26%,var(--g))!important}
.rows ol{border-left:3px solid color-mix(in oklab,var(--c) 45%,var(--g));padding-left:.6rem;margin-top:.2rem}.rows li a{display:block;padding:.22rem .75rem;border-radius:6px;text-decoration:none;line-height:1.4}.rows li a:hover{background:var(--p)}.rows li .on{font-weight:640}.rows li a span{display:none}.rows .sub a{margin-left:1.1rem;font-size:.9688rem;color:var(--t)}
.folds{position:relative}.folds section+section{margin-top:.2rem}.folds [data-open]{display:flex;width:100%;margin:0;align-items:center;gap:.5rem;padding:.38rem .6rem .38rem .3rem}.folds h2 b{font-weight:600;flex:1}.folds h2 i{font:400 .9375rem/1 var(--text);color:var(--m)}.folds h2 .ic{width:1rem;height:1rem;color:var(--m)}.folds [aria-expanded=true] .ic{transform:rotate(90deg)}.folds ol{margin:.1rem 0 .55rem .72rem}.folds .own h2>*{margin-left:-.2rem;padding-left:.3rem}
.every{position:absolute;right:.6rem;top:.2rem;font-size:.9375rem;color:var(--m)}.every button{text-decoration:underline;text-underline-offset:.2em;text-decoration-thickness:1px}.every button:hover{color:var(--i)}
.peek{position:sticky;top:1.5rem;background:var(--s);border-radius:12px;padding:1.6rem 1.85rem 1.5rem;min-height:22rem;display:flex;flex-direction:column}.peek>h2{font:600 1.875rem/1.15 var(--sign)}.peek>.facts{flex-wrap:nowrap;gap:.5rem;margin-top:.8rem;color:var(--t)}.peek>p:last-child{margin-top:auto}
.cut{max-height:21rem;overflow:hidden;margin:1.4rem 0 1.25rem}.cut.more{mask-image:linear-gradient(#000 72%,transparent)}.d .cut .prose{font-size:1rem}.d .cut .prose>p:first-child{font-size:1.0625rem}.d .cut .prose h2{font-size:1.25rem;margin-top:1.75rem}.cut .fig{padding:1.1rem}.cut .fig svg{min-width:0!important}
.lines{margin:1.2rem 0 1.4rem;display:grid;gap:.15rem}.lines li{display:grid;grid-template-columns:minmax(0,13rem) minmax(0,1fr);gap:1.25rem;padding:.5rem 0;border-top:1px solid var(--l);line-height:1.42}.lines a{font-weight:620;text-decoration:none}.lines a:hover{text-decoration:underline}.lines span{color:var(--m)}

@media(min-width:56.01rem){.band:has(.mini) .facts,.band:has(.mini) .what{max-width:calc(100% - 12rem)}}
@media(max-width:84rem){.toc-top{display:block;margin-bottom:-1.1rem}.info .toc{display:none}.sheet{grid-template-columns:minmax(0,47rem);grid-template-rows:none;gap:2.5rem}.info{grid-row:auto;grid-column:1;position:static;display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:1.75rem 2.5rem}.info section+section{margin-top:0}}
@media(max-width:73.99rem){.d .kan{grid-template-columns:repeat(2,minmax(0,1fr))}.d .then{grid-template-columns:minmax(0,1fr);gap:2.5rem}.act{max-width:24rem}.look{grid-template-columns:16rem minmax(0,1fr);gap:1.75rem}.mini{width:8.5rem;height:8.5rem}.lines li{grid-template-columns:minmax(0,1fr);gap:.1rem}}
@media(max-width:56rem){.d{display:block}.top{display:flex;justify-content:space-between;align-items:center;gap:1rem;position:sticky;top:0;z-index:6;background:var(--s);padding:.3rem 1.25rem}.top .brand{font-size:1.125rem}.menu{display:flex;align-items:center;gap:.5rem;min-height:2.75rem}.side{display:none;position:fixed;top:0;right:0;z-index:12;width:min(20rem,86vw);border-left:1px solid var(--l);overflow-y:auto;overscroll-behavior:contain}.d.open .side{display:flex}.d.open::before{content:"";position:fixed;inset:0;z-index:11;background:rgb(0 0 0/.55)}.title{align-items:center}.title .brand{flex:1;min-width:0}.shade,.shut{display:grid;place-items:center;flex:none;width:2.5rem;height:2.5rem;margin:0;border-radius:7px;color:var(--m)}.shade+.shut{margin:0 -.5rem 0 -.5rem}.find{margin-top:.5rem}.block li>a,.home{padding-block:.55rem}.fold{height:2.6rem}.found{width:100%}
.d>main{--px:1.25}.inner{padding-top:1.25rem}h1,.hello h1{font-size:2.125rem}.hello .intro,.what{font-size:1.0625rem}.hello ol{display:grid}.band .mark,.band .mark:has(.mini){display:none}.kept dl div,.rules dl{grid-template-columns:minmax(0,1fr);gap:.1rem}.wide-table{padding-inline:1rem}td,th{padding-right:1rem}.val{grid-template-columns:2.8rem minmax(3rem,6rem)}.ride li{flex:0 1 2.4rem;min-width:0}
.look{grid-template-columns:minmax(0,1fr)}.peek{display:none}.look .rows li a span{display:block;font-weight:400;color:var(--m);font-size:.9688rem}.look .rows li a{padding:.5rem .75rem;font-weight:600}.rows .on{background:none!important}}
@media(max-width:40rem){.d .kan{grid-template-columns:minmax(0,1fr)}.past li{grid-template-columns:6.5rem minmax(0,1fr);gap:0 1rem}.past li>:last-child{grid-column:2}}
/* too low for a list that scrolls inside the menu: the whole menu scrolls */
@media(max-width:56rem) and (max-height:40rem){.know{flex:none;overflow:visible}}
@keyframes in{from{transform:translateX(100%)}}@keyframes dim{from{opacity:0}}
@media(prefers-reduced-motion:no-preference){@media(max-width:56rem){.d.open .side{animation:in .22s cubic-bezier(.2,.8,.2,1)}.d.open::before{animation:dim .2s}}a,button{transition:background-color .12s,opacity .15s}.links,.marks{transition:opacity .1s}.fold .ic,summary .ic,.folds h2 .ic{transition:transform .15s}}
@media print{.toc-top,.skip,.d.open::before{display:none!important}:root{overflow:visible!important}pre{white-space:pre-wrap!important;overflow:visible!important}:root{@LIGHT@}[style*="--h:"]{--h:var(--j)!important;--c:oklch(var(--w) var(--h))!important;--x:oklch(var(--v) var(--h))!important}.side,.top,.way,.copy,.term button,.info,#tip,.ride,.every{display:none!important}.d{display:block}.sheet{display:block}.block,.rules section,.tiles li,.fig,.wide-table{border:1px solid var(--l);break-inside:avoid}body{font-size:11pt}}
""".replace("@LIGHT@", LIGHT)

FIRST_SCRIPT = r"""
(function (root) {
  root.className = 'js';
  try { if (localStorage.getItem('kb-shade') === 'light') root.classList.add('light'); } catch (problem) { /* no storage here */ }
  // when the script below cannot run, everything is shown as plain text
  addEventListener('error', function () { var app = document.getElementById('app'); if (app && !app.firstChild) root.classList.remove('js'); });
})(document.documentElement);
"""

SCRIPT = r"""
(function () {
  'use strict';
  var D = JSON.parse(document.getElementById('data').textContent), app = document.getElementById('app'), root = document.documentElement;
  var all = function (what, from) { return [].slice.call((from || document).querySelectorAll(what)); };
  var one = function (what, from) { return (from || document).querySelector(what); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  var MONTHS = 'January February March April May June July August September October November December'.split(' ');
  var day = function (iso) { var p = iso.split('-'); return +p[2] + ' ' + MONTHS[p[1] - 1] + (p[0] === D.made.slice(0, 4) ? '' : ' ' + p[0]); };
  var many = function (n, word) { return n + ' ' + word + (n === 1 ? '' : 's'); };
  var cap = function (s) { return s.charAt(0).toUpperCase() + s.slice(1); };
  var ended = function (s) { return !s || /[.!?…]$/.test(s) ? s : s + '.'; };
  var age = function (iso) { return Math.floor((Date.now() - new Date(iso)) / 864e5); };  // counted from today: a page on a website may be months old
  var I = {};
  Object.keys(D.icons).forEach(function (k) { I[k] = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="' + D.icons[k] + '"/></svg>'; });

  // ------------------------------------------------------------ what there is
  Object.keys(D.pages).forEach(function (k) { var p = D.pages[k]; p.r = p.r || []; });
  var to = function (route) { return ' href="#' + esc(route) + '"'; };
  var subject = function (id) { return D.subjects.find(function (s) { return s.id === id; }); };
  var folderOf = function (p) { return p.s ? subject(p.s).folders.find(function (f) { return f.id === p.d; }) : null; };
  var kin = function (list) { return list.reduce(function (a, k) { return a.concat(k, D.pages[k].n); }, []); };
  var pagesOf = function (s) { return kin(s.folders.reduce(function (a, f) { return a.concat(f.pages); }, s.pages)); };
  var KNOWN = D.subjects.reduce(function (a, s) { return a.concat(pagesOf(s)); }, []);
  var size = function (s) { return many(pagesOf(s).length, 'page') + (s.folders.length ? ', ' + many(s.folders.length, 'folder') : ''); };
  var other = function (id) { return D.ext.find(function (x) { return x.id === id; }); };
  var elsewhere = function (id) { return 'p/' + D.other + (id ? '/' + id : ''); };
  var tint = function (s) { return s ? s.style : ''; };
  var tintOf = function (k) { return tint(subject(D.pages[k].s)); };
  var placeOf = function (k) { var p = D.pages[k]; return p.s ? subject(p.s).t : p.z[0]; };
  var written = function (k) { return document.getElementById('p/' + k); };
  // the text of a page, with its headings one below the title it gets here
  var text = function (html) { return html.replace(/<(\/?)h([4-6])\b/g, function (m, end, n) { return '<' + end + 'h' + (n - 2); }).replace(/(<[a-z][^<>]*?) id="/g, '$1 data-id="'); };
  var inner = function (id) { return text(document.getElementById(id).querySelector('.inside').innerHTML.replace(/<(\/?)h3\b/g, '<$1h2').replace(/<(\/?)h4\b/g, '<$1h5')); };

  // the parts of the project, each with a view of its own
  var SAID = {ask: 'Each waits for one person. Copy a question, add the answer, and give it to your AI helper.', work: 'What has been started and is not finished yet.', later: 'What nobody has started yet.',
    decided: 'What was settled, newest first. Each one opens in full.', changed: 'The pages that changed, newest first.', limits: 'What must never happen here, whoever does the work, and how far AI helpers may go.', mistakes: '', health: ''};
  var PARTS = all('#now .col, #now .past, #now .notes > section').filter(function (e) { return e.id; }).map(function (e) {
    var h = one('h3', e).cloneNode(true), n = one('b', h); if (n) n.remove();
    return {id: e.id, k: e.id.slice(4), t: h.textContent.trim(), n: n ? +n.textContent || 0 : null, el: e};
  });

  // ------------------------------------------------------------ where the reader is
  var at = {v: 'home'}, last = '', who = '', touch = false, scrolls = {}, open = new Set(), mine = new Set();
  if (KNOWN.length <= 24) D.subjects.forEach(function (s) { open.add(s.id); s.folders.forEach(function (f) { open.add(s.id + '/' + f.id); }); });
  function read(route) {
    var bits = route.split('/').filter(Boolean), rest = bits.slice(1).join('/'), n, k;
    if (bits[0] === 'p') for (n = bits.length; n > 1; n--) { k = bits.slice(1, n).join('/'); if (D.pages[k]) return {v: 'p', k: k, part: n < bits.length ? route : ''}; }
    if (bits[0] === 's' && subject(bits[1])) { k = bits.slice(2).join('/'); return {v: 's', s: bits[1], f: subject(bits[1]).folders.some(function (f) { return f.id === k; }) ? k : ''}; }
    if (bits[0] === 'now') { k = PARTS.find(function (g) { return g.id === 'now/' + bits[1]; }); return {v: 'now', g: k ? k.id : '', part: k && bits.length > 2 ? route : ''}; }
    return bits[0] === 'more' && D.more ? {v: 'more'} : {v: 'home', lost: bits[0] === 'p' || bits[0] === 's'};
  }
  var hash = function () { try { return decodeURIComponent(location.hash.slice(1)); } catch (problem) { return location.hash.slice(1); } };

  // ------------------------------------------------------------ the menu
  function nav() {
    var home = at.v === 'home', now = function (yes) { return yes ? ' aria-current="page"' : ''; };
    var leaf = function (k) {
      var p = D.pages[k], below = p.n.length && (at.k === k || p.n.indexOf(at.k) >= 0);
      return '<li><a' + to('p/' + k) + now(at.k === k) + '>' + esc(p.t) + '</a>' + (below ? '<ul class="below">' + p.n.map(leaf).join('') + '</ul>' : '') + '</li>';
    };
    var bar = function (key, name, n, on) {
      return '<div class="bar"><button type="button" class="fold" data-fold="' + esc(key) + '" aria-expanded="' + open.has(key) + '" aria-label="Pages of ' + esc(name) + '">' + I.fold + '</button><a' + to('s/' + key) + now(on) + '>' + esc(name) + '</a><span>' + n + '</span></div>';
    };
    var hide = function (key) { return open.has(key) ? '' : ' hidden'; };
    var blocks = D.subjects.map(function (s) {
      var folders = s.folders.map(function (f) { var key = s.id + '/' + f.id; return '<li class="folder">' + bar(key, f.t, kin(f.pages).length, at.s === s.id && at.f === f.id) + '<ul' + hide(key) + '>' + f.pages.map(leaf).join('') + '</ul></li>'; }).join('');
      return '<section class="block" style="' + tint(s) + '">' + bar(s.id, s.t, pagesOf(s).length, at.s === s.id && !at.f) + '<ul' + hide(s.id) + '>' + s.pages.map(leaf).join('') + folders + '</ul></section>';
    }).join('');
    if (D.more) blocks += '<section class="block extra"><div class="bar"><a' + to('more') + now(at.v === 'more') + '>Records and sources</a><span>' + D.more + '</span></div></section>';
    var week = KNOWN.filter(function (k) { return D.pages[k].c && age(D.pages[k].c) < 7; }).length;
    var acts = [['ask', 'Needs an answer', D.questions], ['work', 'Under way', D.work], ['later', 'Not started', D.later], ['decided', 'Decided', D.decided], ['changed', 'What changed', week ? week + ' this week' : '']].filter(function (a) { return PARTS.some(function (g) { return g.k === a[0]; }); });
    var name = '<a class="brand"' + to('home') + '>' + esc(D.name) + '</a>', light = root.classList.contains('light');
    return '<div class="top">' + name + '<button type="button" class="menu" aria-expanded="false" aria-controls="contents">' + I.menu + 'Menu</button></div>' +
      '<nav class="side" id="contents" aria-label="Contents"><div class="head"><div class="title">' + name + '<button type="button" class="shade" aria-label="' + (light ? 'Dark' : 'Light') + ' colours" title="' + (light ? 'Dark' : 'Light') + ' colours">' + (light ? I.moon : I.sun) + '</button><button type="button" class="shut" aria-label="Close the menu" title="Close the menu">' + I.close + '</button></div>' +
      '<div class="find"><label for="q">Search all pages</label><div>' + I.find + '<input id="q" type="search" autocomplete="off" placeholder="Search all pages"></div><ol class="found" hidden></ol><p class="count" role="status"></p></div>' +
      '<a class="home"' + to('home') + now(home) + '>' + I.home + 'Home</a></div>' +
      '<div class="know"><div class="label"' + (D.subjects.length ? '' : ' hidden') + '><h2>Knowledge</h2>' + (D.subjects.length ? '<button type="button" data-every="' + (open.size ? 'close' : 'open') + '">' + (open.size ? 'Close all' : 'Open all') + '</button>' : '') + '</div>' + blocks + '</div>' +
      '<section class="block project"><div class="bar"><a' + to('now') + now(at.v === 'now' && !at.g) + '>Where things stand</a>' + (home && D.questions ? '<span>' + many(D.questions, 'question') + '</span>' : '') + '</div><ul' + (home ? ' hidden' : '') + '>' +
      acts.map(function (a) { return '<li><a' + to('now/' + a[0]) + now(at.g === 'now/' + a[0]) + '>' + a[1] + '<b>' + a[2] + '</b></a></li>'; }).join('') + '</ul></section></nav>';
  }
  // the menu opens where the reader is, and closes what it had opened itself; what the reader opened stays
  function reveal() {
    var p = D.pages[at.k], s = p ? p.s : at.s, f = p ? p.d : at.f, want = s ? [s].concat(f ? s + '/' + f : []) : [];
    if (KNOWN.length <= 24) return;
    mine.forEach(function (key) { if (want.indexOf(key) < 0) { open.delete(key); mine.delete(key); } });
    want.forEach(function (key) { if (!open.has(key)) { open.add(key); mine.add(key); } });
  }

  // ------------------------------------------------------------ home
  var THEIRS = 'Other knowledge bases', RING = null, told = null, beside = false;
  function hello(short) {
    var intro = one('#home .intro').cloneNode(true), more = [].slice.call(intro.children, 1);
    if (more.length && intro.textContent.length > 420) { var rest = document.createElement('details'); rest.innerHTML = '<summary>' + I.fold + 'More about this</summary>'; more.forEach(function (e) { rest.append(e); }); intro.append(rest); }
    var never = short ? '' : limits();
    return (at.lost ? '<p class="old">' + I.warn + '<span>What this link points to is not here any more. It may have been renamed or merged into another page: the search can help.</span></p>' : '') + '<header class="hello"><h1>' + esc(D.name) + '</h1>' + intro.outerHTML + (short || !D.start.length ? '' : '<h2>New here? Start with these</h2><ol>' + D.start.map(function (k, i) { return '<li><a' + to('p/' + k) + '><i>' + (i + 1) + '</i>' + esc(D.pages[k].t) + I.next + '</a></li>'; }).join('') + '</ol>') + never + '</header>';
  }
  // the few things that must never happen are for everyone who works here, so a newcomer is led to them
  function limits() { return D.never ? '<p class="facts never">' + I.stop + '<span><a' + to('now/limits') + '>' + (D.never > 1 ? D.never + ' things that must never happen here' : 'What must never happen here') + '</a></span></p>' : ''; }
  // where the project stands, under the ring: the first few of each group
  function below() {
    var cols = columns(3);
    return cols ? '<section class="below-ring"><h2><a' + to('now') + '>Where things stand</a></h2>' + cols + '</section>' : '';
  }
  // the first few of each group, side by side; the name of a group opens all of it, and an item opens where it stands
  function columns(most) {
    var cols = PARTS.filter(function (g) { return g.n; }).map(function (g) {
      var items = whole(g.el), head = one('h3', g.el);
      return '<section class="' + g.el.className + '"><h3><a' + to(g.id) + '>' + one('.ic', head).outerHTML + '<span>' + esc(g.t) + '</span><b>' + g.n + '</b></a></h3><ul>' + items.slice(0, most).map(function (li) {
        var name = one('b', li = li.cloneNode(true)), id = li.id; li.removeAttribute('id');
        if (id && name && !one('a', name)) name.innerHTML = '<a' + to(id) + '>' + name.innerHTML + '</a>';
        return li.outerHTML;
      }).join('') + '</ul>' + (g.n > most ? '<p class="rest"><a' + to(g.id) + '>All ' + g.n + '</a></p>' : '') + '</section>';
    });
    return cols.length ? '<div class="kan brief">' + cols.join('') + '</div>' : '';
  }
  // the items of a list, with those that were folded away
  function whole(e) { return all('li', e).filter(function (li) { return !li.parentNode.closest('li'); }); }
  // the seats around the ring: one for each page, or, when those would be too small, one for each folder
  function seats(byFolder, need) {
    var pos = 0, dots = [], arcs = [], wholes = [], gap = byFolder ? 1.1 : 2;
    D.subjects.forEach(function (s) {
      var from = pos, first = dots.length, lines = arcs.length;
      [{id: '', t: '', pages: s.pages}].concat(s.folders).forEach(function (f) {
        if (!f.pages.length) return;
        if (byFolder) { dots.push({k: 'f:' + s.id + '/' + f.id, a: pos++, s: s, n: kin(f.pages).length}); return; }
        if (pos > from) pos += .9;
        var a = pos;
        f.pages.forEach(function (k) { dots.push({k: k, a: pos++, s: s}); D.pages[k].n.forEach(function (d) { dots.push({k: d, a: pos - .3, s: s, small: 1}); pos += .6; }); });
        if (f.t) arcs.push({a: a, b: pos - 1, s: s});
      });
      var spare = Math.max(0, (need[s.id] || 0) - (pos - from));
      dots.slice(first).concat(arcs.slice(lines)).forEach(function (e) { e.a += spare / 2; if ('b' in e) e.b += spare / 2; });
      pos += spare; wholes.push({a: from, b: pos - 1, s: s}); pos += gap;
    });
    if (D.ext.length) {
      var start = pos, room = Math.max(D.ext.length, need[' '] || 0), step = room / D.ext.length;
      D.ext.forEach(function (x, i) { dots.push({k: 'x:' + x.id, a: pos + step * i + (step - 1) / 2, x: x}); });
      pos += room; wholes.push({a: start, b: pos - 1, out: 1}); pos += gap;
    }
    return {dots: dots, arcs: arcs, wholes: wholes, total: pos};
  }
  // a long name stands on two lines, so that one of them does not make the whole ring small
  function broken(name) {
    if (name.length < 15) return [name];
    var words = name.split(' '), best = [name];
    for (var i = 1; i < words.length; i++) { var two = [words.slice(0, i).join(' '), words.slice(i).join(' ')]; if (Math.max(two[0].length, two[1].length) < Math.max.apply(null, best.map(function (l) { return l.length; }))) best = two; }
    return best.map(function (l) { return l.length > 18 ? l.slice(0, 17) + '…' : l; });
  }
  function bundled(pairs, spot, S, draw) {
    var sums = {}, at = {}, near = {};
    S.wholes.forEach(function (w) { at[w.out ? 'x' : 's:' + w.s.id] = w; });
    Object.keys(pairs).forEach(function (id) {
      var two = id.split('|').map(function (k) { return spot[k] && (spot[k].x ? 'x' : 's:' + spot[k].s.id); }); if (!two[0] || !two[1] || two[0] === two[1]) return;
      if (two[0] === 'x' || two[1] !== 'x' && two[0] > two[1]) two.reverse();
      sums[two.join('|')] = (sums[two.join('|')] || 0) + pairs[id]; two.forEach(function (k, i) { (near[k] = near[k] || {})[two[1 - i]] = 1; });
    });
    var mid = function (k) { return (at[k].a + at[k].b) / 2; };
    // where on its arc a line begins: in the order in which the others follow around the ring, so that few of them cross
    var seat = function (k, o) { var list = Object.keys(near[k]).sort(function (p, q) { return (mid(p) - mid(k) + S.total) % S.total - (mid(q) - mid(k) + S.total) % S.total; }); return at[k].b - (list.indexOf(o) + .5) * (at[k].b - at[k].a) / list.length; };
    return Object.keys(sums).map(function (id) { var two = id.split('|'); return draw({id: two[0], a: seat(two[0], two[1]), s: at[two[0]].s}, {id: two[1], a: seat(two[1], two[0])}, sums[id], two[1] === 'x'); }).join('');
  }
  function ring(W, side) {
    var small = W < 560, long = D.subjects.reduce(function (m, s) { return Math.max.apply(null, [m].concat(broken(s.t).map(function (l) { return l.length; }))); }, 6), byFolder = false, need, S;
    // on a small screen many names would need the whole circle: then they stand in a list under it, and the arcs show how much each subject holds
    var listed = small && D.subjects.reduce(function (n, s) { return n + s.t.length * 7.84 + 16; }, 60) > .8 * 2 * Math.PI * (W / 2 - 26);
    var R = Math.max(90, Math.min(W / 2 - (small ? listed ? 9 : 26 : long * 8.7 + 20), small ? 316 : Math.max(230, Math.min(290, innerHeight / 2 - 215))));
    var H = 2 * R + (small ? listed ? 18 : 52 : 76), cx = W / 2, cy = H / 2, r0 = R - (small ? 24 : 31), font = small ? 14 : 18, width = function (t) { return t.length * font * .56 + 16; };
    var settle = function () { need = {}; for (var i = 0; i < 6; i++) { S = seats(byFolder, need); var px = 2 * Math.PI * R / S.total; D.subjects.forEach(function (s) { need[s.id] = (listed ? 16 : small ? width(s.t) : 30) / px; }); need[' '] = (listed ? 8 : 60) / px; } };
    settle();
    var each = 2 * Math.PI * r0 / S.total;  // with only a few folders single pages say more, as long as they can be told apart
    if (each < 4.6 || each < 7.5 && seats(true, {}).dots.length - D.ext.length > 5) { byFolder = true; settle(); }
    var unit = 2 * Math.PI / S.total, turn = -Math.PI / 2, P = function (a, r) { return [cx + Math.cos(turn + a * unit) * r, cy + Math.sin(turn + a * unit) * r]; }, fix = function (p) { return p[0].toFixed(1) + ' ' + p[1].toFixed(1); };
    var arc = function (a, b, r) { return 'M' + fix(P(a, r)) + 'A' + r + ' ' + r + ' 0 ' + ((b - a) * unit > Math.PI ? 1 : 0) + ' 1 ' + fix(P(b, r)); };
    var spot = {}, lines = [], sums = [], arcs = '', dots = '', names = '', tags = [], over = 0, beneath = 0, big = Math.max(2.6, Math.min(8, unit * r0 * .36)), pairs = {};
    S.dots.forEach(function (e) { spot[e.k] = e; });
    var seat = function (k) { var p = D.pages[k]; return byFolder ? 'f:' + p.s + '/' + p.d : k; };
    KNOWN.forEach(function (k) {
      D.pages[k].l.forEach(function (o) { if (k < o && D.pages[o].s) { var a = seat(k), b = seat(o), id = a < b ? a + '|' + b : b + '|' + a; if (a !== b) pairs[id] = (pairs[id] || 0) + 1; } });
      D.pages[k].x.forEach(function (x) { var id = seat(k) + '|x:' + x; pairs[id] = (pairs[id] || 0) + 1; });
    });
    Object.keys(pairs).forEach(function (id) {
      var ab = id.split('|'), a = spot[ab[0]], b = spot[ab[1]], r = r0 - big - 4; if (!a || !b) return;
      var d = a.s === b.s ? .74 : .22;
      lines.push({a: ab[0], b: ab[1], h: '<path class="l' + (b.x ? ' out' : '') + '" style="' + tint(a.s) + ';--n:' + Math.min(4.5, 1.1 + pairs[id] * .5) + '" d="M' + fix(P(a.a, r)) + 'C' + fix(P(a.a, r * d)) + ' ' + fix(P(b.a, r * d)) + ' ' + fix(P(b.a, r)) + '"/>'});
    });
    // so many lines say nothing at rest: then each two subjects get one, thicker for more links, and the lines of a folder show when it is pointed at
    var heavy = byFolder && Object.keys(pairs).length > 90, html = function (l) { return l.h; };
    if (heavy) bundled(pairs, spot, S, function (a, b, n, x) {
      var r = r0 - big - 4; sums.push({a: a.id, b: b.id, h: '<path class="l' + (x ? ' out' : '') + '" style="' + tint(a.s) + ';--n:' + Math.min(9, 1 + Math.sqrt(n) * 1.05).toFixed(1) + '" d="M' + fix(P(a.a, r)) + 'C' + fix(P(a.a, r * .3)) + ' ' + fix(P(b.a, r * .3)) + ' ' + fix(P(b.a, r)) + '"/>'});
    });
    S.arcs.forEach(function (e) { arcs += '<path class="part" style="' + tint(e.s) + '" d="' + arc(e.a - .25, e.b + .25, R - (small ? 11 : 14)) + '"/>'; });
    S.wholes.forEach(function (e, n) {
      var mid = (e.a + e.b) / 2, t = turn + mid * unit, low = Math.sin(t) > .15, name = e.out ? THEIRS : e.s.t;
      if (!e.out) arcs += e.h = '<path class="whole" style="' + tint(e.s) + '" d="' + arc(e.a - .42, e.b + .42, R) + '"/>';
      if (listed || small && e.out) return;
      if (!small) {
        var l = P(mid, R + 17), side = e.out ? Math.cos(t) < 0 ? 'end' : 'start' : Math.cos(t) > .3 ? 'start' : Math.cos(t) < -.3 ? 'end' : 'middle';
        var rows = e.out ? [name] : broken(name), size = e.out ? 15 : 18, high = rows.length * 20, wide = Math.max.apply(null, rows.map(function (r) { return r.length; })) * size * .52 + 8;
        tags.push({e: e, rows: rows, side: side, size: size, high: high, wide: wide, up: Math.sin(t) < 0 ? -1 : 1, level: Math.abs(Math.sin(t)), x: l[0] + (e.out ? side === 'end' ? 14 : -14 : 0), y: l[1] - high / 2 + Math.sin(t) * (high / 2 - 2)});
        return;
      }
      var half = (width(name) / 2 + 30) / R / unit, r = low ? R + 11 + font * .72 : R + 11, a = P(mid - half, r), b = P(mid + half, r);
      names += '<path id="name-' + n + '" d="M' + fix(low ? b : a) + 'A' + r + ' ' + r + ' 0 0 ' + (low ? 0 : 1) + ' ' + fix(low ? a : b) + '"/><a' + to('s/' + e.s.id) + ' data-s="' + esc(e.s.id) + '" style="' + tint(e.s) + '"><text style="font-size:' + font + 'px"><textPath href="#name-' + n + '" startOffset="50%">' + esc(name) + '</textPath></text></a>';
    });
    // names that would touch move away from the ring, those at the sides keep their place
    var set = [];
    tags.sort(function (a, b) { return a.level - b.level; }).forEach(function (g) {
      var left = g.side === 'start' ? g.x : g.side === 'end' ? g.x - g.wide : g.x - g.wide / 2;
      var touches = function () { return set.some(function (o) { return left < o.right && left + g.wide > o.left && g.y < o.bottom && g.y + g.high > o.top; }); };
      for (var i = 0; i < 40 && touches(); i++) g.y += 3 * g.up;
      set.push({left: left, right: left + g.wide, top: g.y, bottom: g.y + g.high}); over = Math.max(over, -g.y); beneath = Math.max(beneath, g.y + g.high - H);
      var lines = g.rows.map(function (r, i) { return '<tspan x="' + g.x.toFixed(0) + '" y="' + (g.y + 16 + 20 * i).toFixed(0) + '">' + esc(r) + '</tspan>'; }).join(''), look = ' style="text-anchor:' + g.side + ';font-size:' + g.size + 'px"';
      names += g.e.out ? '<a data-x' + to(elsewhere()) + '><text class="soft"' + look + '>' + lines + '</text></a>' : '<a' + to('s/' + g.e.s.id) + ' data-s="' + esc(g.e.s.id) + '" style="' + tint(g.e.s) + '"><text' + look + '>' + lines + '</text></a>';
    });
    S.dots.forEach(function (e) {
      var p = P(e.a, e.small ? r0 + 1 : r0), r = e.x ? Math.max(4, Math.min(big, 7)) : e.small ? big * .58 : byFolder ? Math.max(3, Math.min(unit * r0 * .46, 2.4 + Math.sqrt(e.n) * 2.3)) : big;
      dots += e.h = '<circle class="dot' + (e.x ? ' out' : '') + '" data-k="' + esc(e.k) + '" cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="' + r.toFixed(1) + '" style="' + tint(e.s) + '"/>';
    });
    RING = {cx: cx, cy: cy, R: R, r0: r0, unit: unit, dots: S.dots, wholes: S.wholes, total: S.total, folders: byFolder, heavy: heavy, lines: lines, sums: sums};
    return '<figure class="round"><svg class="ring" width="' + W + '" height="' + H + '" style="margin:' + Math.ceil(over) + 'px 0 ' + Math.ceil(beneath) + 'px" role="group" aria-label="All subjects on a ring, with lines between pages that link to each other"><g class="links' + (heavy ? ' sums' : '') + '" style="--o:' + (heavy ? .42 : Math.max(.2, Math.min(.55, 28 / lines.length)).toFixed(2)) + '">' + (heavy ? sums : lines).map(html).join('') + '</g><g class="marks">' + arcs + dots + '</g><g class="on"></g>' + names + '</svg>' + (listed && side ? '<ul class="named">' + D.subjects.map(function (s) { return '<li><a' + to('s/' + s.id) + ' style="' + tint(s) + '"><i></i><span>' + esc(s.t) + '</span></a></li>'; }).join('') + '</ul>' : '') +
      '<figcaption>' + (byFolder ? 'Each dot is a folder, larger when it holds more pages. ' : 'Each dot is a page. ') + (heavy ? 'The lines show which subjects link to each other, thicker for more links.' : 'A line joins two that link to each other.') + (small && D.ext.length ? ' The hollow ones are other knowledge bases.' : '') + ' Point at one, or tap it, to see what it is.</figcaption></figure>';
  }
  // what is under the pointer: the nearest dot by direction, or the subject when it is on the thick line
  function under(event) {
    var svg = event.target.closest && event.target.closest('.ring'), name = svg && event.target.closest('a[data-s],a[data-x]');
    if (!svg || !RING) return null;
    if (name) return name.dataset.s ? 's:' + name.dataset.s : 'x';
    var box = svg.getBoundingClientRect(), x = event.clientX - box.left - RING.cx, y = event.clientY - box.top - RING.cy, r = Math.hypot(x, y);
    var a = (Math.atan2(y, x) + Math.PI / 2 + 2 * Math.PI) % (2 * Math.PI) / RING.unit, far = function (b) { var d = Math.abs(a - b); return Math.min(d, RING.total - d); };
    if (r > RING.R - 8 && r < RING.R + 9) { var on = RING.wholes.find(function (w) { return !w.out && (a >= w.a - .5 && a <= w.b + .5 || a - RING.total >= w.a - .5); }); return on ? 's:' + on.s.id : null; }
    if (r < RING.r0 - 24 || r > RING.R) return null;
    var best = RING.dots.reduce(function (m, e) { return far(e.a) < far(m.a) ? e : m; });
    return far(best.a) < Math.max(.8, 12 / (RING.unit * RING.r0)) ? best.k : null;
  }
  function target(k) { var id = k.slice(2), kind = k.slice(0, 2); return k === 'x' ? elsewhere() : kind === 's:' ? 's/' + id : kind === 'f:' ? 's/' + id.replace(/\/$/, '') : kind === 'x:' ? elsewhere(id) : 'p/' + k; }
  // the dots and lines that belong to what is shown. The ring itself stays as it was drawn and dims as a whole; what is lit is drawn once more on top of it,
  // so that pointing costs the browser a few shapes and not one change for every line and dot
  function lit(k) {
    var svg = one('.ring'); if (!svg || RING.now === k) return;
    RING.now = k;
    var kind = (k || '').slice(0, 2), id = (k || '').slice(2), p = D.pages[k], me = p && RING.folders ? 'f:' + p.s + '/' + p.d : k;
    var base = new Set(!k ? [] : k === 'x' || kind === 's:' ? RING.dots.filter(function (e) { return k === 'x' ? e.x : e.s && e.s.id === id; }).map(function (e) { return e.k; }) : kind === 'g:' ? RING.folders ? ['f:' + id] : RING.dots.filter(function (e) { return e.s && D.pages[e.k].s + '/' + D.pages[e.k].d === id; }).map(function (e) { return e.k; }) : [me]), near = new Set(base), seen = {}, h = '', d = '';
    var sum = RING.heavy && (k === 'x' || kind === 's:');  // of a subject the bundles are shown, of a folder its own lines
    if (k) (sum ? RING.sums : RING.lines).forEach(function (l) {
      if (sum ? l.a !== k && l.b !== k : !base.has(l.a) && !base.has(l.b)) return;
      h += l.h; if (!sum) { near.add(l.a); near.add(l.b); return; }
      RING.dots.forEach(function (e) { if ([l.a, l.b].indexOf(e.x ? 'x' : 's:' + e.s.id) >= 0) near.add(e.k); });
    });
    RING.dots.forEach(function (e) { if (!near.has(e.k)) return; if (e.s) seen[e.s.id] = 1; d += e.k === me ? e.h.replace('"dot', '"dot me') : e.h; });
    RING.wholes.forEach(function (w) { if (!w.out && (seen[w.s.id] || k === 's:' + w.s.id)) h += w.h; });
    var on = one('.on', svg); on.innerHTML = h + d; on.classList.toggle('sum', !!sum); svg.classList.toggle('dim', !!k);
  }
  // the same ring, small and still: where this subject sits and what it reaches
  function mini(s) {
    var S = seats(true, {}), unit = 2 * Math.PI / S.total, P = function (a, r) { return [85 + Math.sin(a * unit) * r, 85 - Math.cos(a * unit) * r].map(function (n) { return n.toFixed(1); }).join(' '); }, arcs = '', links = '', spot = {}, seen = {};
    S.dots.forEach(function (e) { spot[e.k] = e.a; });
    S.wholes.forEach(function (e) { if (!e.out) arcs += '<path style="' + tint(e.s) + '"' + (e.s === s ? ' class="me"' : '') + ' d="M' + P(e.a - .4, 76) + 'A76 76 0 ' + ((e.b - e.a) * unit > Math.PI ? 1 : 0) + ' 1 ' + P(e.b + .4, 76) + '"/>'; });
    pagesOf(s).forEach(function (k) {
      var p = D.pages[k], a = 'f:' + p.s + '/' + p.d;
      p.l.forEach(function (o) { var q = D.pages[o], b = 'f:' + q.s + '/' + q.d; if (q.s && q.s !== s.id && !seen[a + b]) { seen[a + b] = 1; links += '<path style="' + tint(subject(q.s)) + '" d="M' + P(spot[a], 66) + 'C' + P(spot[a], 20) + ' ' + P(spot[b], 20) + ' ' + P(spot[b], 66) + '"/>'; } });
    });
    return '<svg class="mini" viewBox="0 0 170 170" aria-hidden="true"><g class="to">' + links + '</g>' + arcs + '</svg>';
  }

  // ------------------------------------------------------------ the panel beside the ring: one thing at a time, and never longer than the ring
  var button = function (route, label) { return '<p><a class="go"' + to(route) + '>' + label + I.next + '</a></p>'; };
  var back = function (k, label) { return '<button type="button" class="back" data-tell="' + esc(k) + '">' + I.prev + esc(label) + '</button>'; };
  var trimmed = function (kind, items, route) { return items.length ? '<ul class="' + kind + '" data-trim="' + esc(route) + '">' + items.join('') + '</ul>' : ''; };
  var goesWith = function (list, route) { return list.length ? '<h3>Goes with</h3>' + trimmed('dots', list, route) : ''; };
  var row = function (k) { return '<li style="' + tintOf(k) + '"><a data-lit="' + esc(D.pages[k].s ? k : '') + '"' + to('p/' + k) + '>' + esc(D.pages[k].t) + '</a></li>'; };
  var line = function (k, n) { return '<li' + (D.pages[k].up ? ' class="sub"' : '') + '><a data-lit="' + esc(k) + '"' + to('p/' + k) + '>' + (n ? '<i>' + n + '</i>' : '') + '<b>' + esc(D.pages[k].t) + '</b><span>' + esc(D.pages[k].w) + '</span></a></li>'; };
  var away = function (x, full) { return '<li class="away"><a data-tell="x:' + esc(x.id) + '" data-lit="x:' + esc(x.id) + '"' + to(elsewhere(x.id)) + '>' + (full ? '<b>' + esc(x.t) + '</b><span>' + esc(cap(x.a)) + '</span>' : esc(x.t)) + '</a></li>'; };
  function tell(k) {
    var id = (k || '').slice(2), kind = k === 'x' ? 'others' : k ? k.charAt(1) === ':' ? k.charAt(0) : 'p' : '', p, s, f, bits;
    if (!kind && beside) {
      var fresh = KNOWN.filter(function (o) { return D.pages[o].c; }).sort(function (a, b) { return D.pages[a].c < D.pages[b].c ? 1 : D.pages[a].c > D.pages[b].c ? -1 : 0; }).slice(0, 5);
      return '<h2>New here?</h2><p>Start with these.</p><ol class="subs first" data-trim="home">' + D.start.map(function (o, i) { return line(o, i + 1); }).join('') + '</ol>' + limits() + (fresh.length ? '<h3>Changed lately</h3>' + trimmed('dots', fresh.map(row), 'now/changed') : '');
    }
    if (!kind) return '<h2>What is in here</h2><ul class="subs">' + D.subjects.map(function (s) { return '<li style="' + tint(s) + '"><a data-tell="s:' + esc(s.id) + '" data-lit="s:' + esc(s.id) + '"' + to('s/' + s.id) + '><b>' + esc(s.t) + '</b><span>' + esc(s.a) + '</span></a></li>'; }).join('') +
      (D.ext.length ? '<li class="away"><a data-tell="x" data-lit="x"' + to(elsewhere()) + '><b>' + THEIRS + '</b><span>' + D.ext.map(function (x) { return esc(x.t); }).join(', ') + '</span></a></li>' : '') + '</ul>';
    var home = back('', beside ? 'Back' : 'All subjects');
    if (kind === 'others') return home + '<h2>' + THEIRS + '</h2><p>What is answered somewhere else, and where.</p>' + trimmed('subs', D.ext.map(function (x) { return away(x, true); }), elsewhere());
    if (kind === 'x') {
      var x = other(id), from = KNOWN.filter(function (o) { return D.pages[o].x.indexOf(id) >= 0; });
      return back('x', THEIRS) + '<h2>' + esc(x.t) + '</h2><p>' + esc(ended(cap(x.a))) + '</p>' + (x.k ? '<p class="facts">' + I.person + '<span>Kept by ' + esc(x.k) + '</span></p>' : '') + goesWith(from.map(row), elsewhere(id)) + button(elsewhere(id), 'Where to find it');
    }
    if (kind === 's') {
      s = subject(id);
      return home + '<div style="' + tint(s) + '"><h2>' + esc(s.t) + '</h2><p>' + esc(s.a) + '</p>' + trimmed('names', s.pages.map(row), 's/' + id) +
        trimmed('bins', s.folders.map(function (f) { return '<li><a data-tell="f:' + esc(id + '/' + f.id) + '" data-lit="g:' + esc(id + '/' + f.id) + '"' + to('s/' + id + '/' + f.id) + '><b>' + esc(f.t) + '</b><span>' + kin(f.pages).length + '</span>' + I.fold + '</a></li>'; }), 's/' + id) + button('s/' + id, 'Open ' + esc(s.t)) + '</div>';
    }
    if (kind === 'f') {
      bits = id.split('/'); s = subject(bits[0]); f = s.folders.find(function (g) { return g.id === bits.slice(1).join('/'); });
      return back('s:' + s.id, s.t) + '<div style="' + tint(s) + '"><h2>' + esc((f || s).t) + '</h2><p>' + esc((f || s).a) + '</p>' + trimmed('subs bare', kin((f || s).pages).map(function (o) { return line(o); }), target(k)) + button(target(k), 'Open ' + esc((f || s).t)) + '</div>';
    }
    p = D.pages[k]; s = subject(p.s); f = folderOf(p);
    return (f ? back('f:' + s.id + '/' + f.id, s.t + ' / ' + f.t) : back('s:' + s.id, s.t)) + '<div style="' + tint(s) + '"><h2>' + esc(p.t) + '</h2>' + (p.w ? '<p>' + esc(ended(p.w)) + '</p>' : '') + (p.b ? '<p class="facts">' + I.book + '<span>' + esc(p.b) + '</span></p>' : '') +
      goesWith(p.n.concat(p.l).map(row).concat(p.x.map(function (o) { return away(other(o)); })), 'p/' + k) + button('p/' + k, 'Open this page') + '</div>';
  }
  // what does not fit is counted, not hidden behind a scroll bar: the longest list gives way first
  function fit() {
    var box = one('.wide .tell'), lists = box ? all('[data-trim]', box).map(function (l) { return {el: l, items: [].slice.call(l.children), cut: 0}; }) : [];
    for (var i = 0; box && i < 400 && box.scrollHeight > box.clientHeight + 1; i++) {
      var can = lists.filter(function (x) { return x.items.length - x.cut > 1; }), l = (can.filter(function (x) { return x.el.dataset.trim !== 'home'; }).length ? can.filter(function (x) { return x.el.dataset.trim !== 'home'; }) : can).reduce(function (m, x) { return !m || x.items.length - x.cut > m.items.length - m.cut ? x : m; }, null);
      if (!l) break;
      if (!l.rest) { l.rest = document.createElement('li'); l.rest.className = 'rest'; l.el.append(l.rest); }
      l.items[l.items.length - ++l.cut].hidden = true;
      l.rest.innerHTML = '<a' + to(l.el.dataset.trim) + '>and ' + l.cut + ' more</a>';
      if (l.el.dataset.trim === 'home') l.rest.hidden = true;
    }
  }
  function say(k) {
    var box = one('.tell'); if (!box) return;
    if (told !== k) { told = k; box.innerHTML = tell(k); fit(); }
    lit(k);
  }
  function start(W) {
    if (!D.subjects.length) return hello(true) + '<p class="what">No knowledge has been written down yet.</p>' + below();
    var side = W >= 640 ? Math.round(Math.max(262, Math.min(316, W * .3))) : 0, few = D.subjects.length < 2 || KNOWN.length < 5;
    told = null; beside = !!side && !few; RING = null;
    if (few) return hello() + '<div class="pair"><aside class="tell">' + tell(null) + '</aside></div>' + below();
    return hello(side) + '<div class="pair' + (side ? ' wide' : '') + '" style="--side:' + side + 'px">' + ring(Math.max(260, side ? W - side - 26 : W), side) + '<aside class="tell" aria-live="polite">' + tell(null) + '</aside></div>' + below();
  }

  // ------------------------------------------------------------ a subject
  // Its pages in groups. The pages that sit in the subject itself come first, under the subject's own name, and are always open.
  // While all of it fits on a screen everything is open and there is nothing to fold; after that a folder opens when it is chosen, and stays as it was left.
  // Nothing happens by pointing: choosing on the left shows it on the right.
  var ROOM = 24, kept = {};
  function tree(s, only) {
    var groups = (only || !s.pages.length ? [] : [{id: '', t: s.t, pages: s.pages}]).concat(s.folders.filter(function (f) { return !only || f.id === only; }));
    var folds = !only && groups.length > 1 && pagesOf(s).length > ROOM, was = D.pages[last];
    var item = function (k, sub) { return '<li' + (sub ? ' class="sub"' : '') + '><a data-peek="' + esc(k) + '"' + to('p/' + k) + '>' + esc(D.pages[k].t) + '<span>' + esc(D.pages[k].w) + '</span></a></li>' + D.pages[k].n.map(function (d) { return item(d, true); }).join(''); };
    var html = groups.map(function (g) {
      var key = 'g:' + s.id + '/' + g.id, wide = !folds || !g.id || kept[key] || was && was.s === s.id && was.d === g.id, mark = ' data-peek="' + esc(key) + '"';
      var name = folds && g.id ? '<button type="button" data-open aria-expanded="' + !!wide + '"' + mark + '>' + I.fold + '<b>' + esc(g.t) + '</b><i>' + kin(g.pages).length + '</i></button>' : g.id ? '<a' + mark + to('s/' + s.id + '/' + g.id) + '>' + esc(g.t) + '</a>' : '<button type="button"' + mark + '>' + esc(g.t) + '</button>';
      return '<section' + (g.id ? '' : ' class="own"') + '>' + (groups.length < 2 ? '' : '<h2>' + name + '</h2>') + '<ol' + (wide ? '' : ' hidden') + '>' + g.pages.map(function (k) { return item(k); }).join('') + '</ol></section>';
    }).join('');
    return '<div class="rows' + (folds ? ' folds' : '') + '">' + html + (folds ? '<p class="every"><button type="button" data-each>Open all</button></p>' : '') + '</div>';
  }
  function unfold(b, yes) { b.setAttribute('aria-expanded', String(yes)); b.parentNode.nextSibling.hidden = !yes; if (yes) kept[b.dataset.peek] = 1; else delete kept[b.dataset.peek]; each(); }
  function each() { var b = one('[data-each]'); if (b) b.textContent = one('[data-open][aria-expanded=false]') ? 'Open all' : 'Close all'; }
  // what was chosen: a page, or a group with a line about each of its pages
  function peek(k) {
    if (k.slice(0, 2) === 'g:') {
      var bits = k.slice(2).split('/'), s = subject(bits[0]), f = s.folders.find(function (x) { return x.id === bits.slice(1).join('/'); }), g = f || s;
      return '<h2>' + esc(g.t) + '</h2><p class="what">' + esc(g.a) + '</p><ul class="lines">' + g.pages.map(function (o) { return '<li><a' + to('p/' + o) + '>' + esc(D.pages[o].t) + '</a><span>' + esc(D.pages[o].w) + '</span></li>'; }).join('') + '</ul>' + (f ? button('s/' + s.id + '/' + f.id, 'Open ' + esc(f.t)) : '');
    }
    var p = D.pages[k], body = written(k), parts = all('.rules h4, .kept h4', body).map(function (h) { return '<li>' + esc(h.textContent) + '</li>'; });
    return '<h2>' + esc(p.t) + '</h2>' + (p.w ? '<p class="what">' + esc(ended(p.w)) + '</p>' : '') + (p.b ? '<p class="facts">' + I.book + '<span>' + esc(p.b) + '</span></p>' : '') +
      '<div class="cut"><div class="prose">' + text(one('.prose', body).innerHTML) + (parts.length ? '<ul>' + parts.join('') + '</ul>' : '') + '</div></div>' + button('p/' + k, 'Open this page');
  }
  function show(k) {
    var box = one('.peek'); if (!box || box.dataset.k === k) return;
    box.dataset.k = k; box.innerHTML = peek(k);
    all('.rows [data-peek]').forEach(function (a) { var on = a.dataset.peek === k; a.classList.toggle('on', on); if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    var cut = one('.cut', box); if (!cut) return;
    dress(one('.prose', box)); cut.classList.toggle('more', cut.scrollHeight > cut.clientHeight + 4);
  }
  function subjectPage(id, only) {
    var s = subject(id), f = s.folders.find(function (x) { return x.id === only; }), g = f || s;
    return '<header class="band" style="' + tint(s) + '">' + crumbs(f ? [[s.t, 's/' + id], [f.t]] : [[s.t]]) + '<h1>' + esc(g.t) + '</h1><p class="what">' + esc(g.a) + '</p><ul class="facts"><li>' + I.paper + (f ? many(kin(f.pages).length, 'page') : size(s)) + '</li>' + (s.e ? '<li>' + I.person + '<span>Last word: ' + esc(s.e) + '. ' + esc(s.y) + '</span></li>' : '') + '</ul>' +
      (D.subjects.length > 1 ? '<div class="mark">' + mini(s) + '</div>' : '') + '</header><div class="inner"><div class="look" style="' + tint(s) + '">' + tree(s, f && f.id) + '<div class="peek"></div></div></div>';
  }

  // ------------------------------------------------------------ a page
  function crumbs(list) {
    return '<nav class="crumbs" aria-label="Where you are"><ol><li><a' + to('home') + '>' + I.home + 'Home</a></li>' + list.map(function (c) { return '<li>' + (c[1] ? '<a' + to(c[1]) + '>' + esc(c[0]) + '</a>' : '<span aria-current="page">' + esc(c[0]) + '</span>') + '</li>'; }).join('') + '</ol></nav>';
  }
  var listed = function (items, most) { return '<ul>' + items.slice(0, most).join('') + '</ul>' + (items.length > most ? '<details class="rest"><summary>' + I.fold + (items.length - most) + ' more</summary><ul>' + items.slice(most).join('') + '</ul></details>' : ''); };
  var step = function (side, word, route, name) { return '<a class="' + side + '"' + to(route) + '>' + I[side] + '<span>' + word + '</span><b>' + esc(name) + '</b></a>'; };
  // the way on: through the whole subject, folders included, then to the next subject
  function way(k, s, f) {
    if (!s) return '';
    var list = pagesOf(s), here = list.indexOf(k), after = D.subjects[D.subjects.indexOf(s) + 1];
    var turn = function (o, side, word) { var g = folderOf(D.pages[o]); return step(side, word + (g && g !== f ? ', in ' + esc(g.t) : ''), 'p/' + o, D.pages[o].t); };
    return '<nav class="way" aria-label="Previous and next page">' + (here ? turn(list[here - 1], 'prev', 'Previous') : step('prev', 'Back to', 's/' + s.id, s.t)) + (list[here + 1] ? turn(list[here + 1], 'next', 'Next') : after ? step('next', 'Next subject', 's/' + after.id, after.t) : '') + '</nav>';
  }
  function page(k) {
    var p = D.pages[k], s = subject(p.s), f = folderOf(p), beside = p.up ? D.pages[p.up].n : f ? f.pages : s ? s.pages : [], info = '', body = document.createElement('div');
    body.innerHTML = text(one('.body', written(k)).innerHTML);
    var heads = all('.prose > h2, .rules > section, .kept > section', body).map(function (h) { return [h.dataset.id, (one('h2', h) || h).textContent]; }).filter(function (h) { return h[0]; });
    var parts = heads.map(function (h) { return '<li><a class="jump"' + to(h[0]) + '>' + esc(h[1]) + '</a></li>'; });
    if (parts.length > 1) info += '<section class="toc"><h2>On this page</h2>' + listed(parts, 14) + '</section>';
    // a heading leads to itself, so that its address can be copied
    all('.prose > h2, .prose > h3, .rules > section, .kept > section', body).forEach(function (h) { var name = /^H/.test(h.tagName) ? h : one('h2', h); if (h.dataset.id && name && !one('a', name)) name.innerHTML = '<a class="self"' + to(h.dataset.id) + '>' + name.innerHTML + '</a>'; });
    if (p.n.length) info += '<section class="with" style="' + tint(s) + '"><h2>In more detail</h2>' + listed(p.n.map(function (o) { return '<li><a' + to('p/' + o) + '>' + esc(D.pages[o].t) + '</a></li>'; }), 10) + '</section>';
    if (p.l.length || p.x.length) info += '<section class="with"><h2>Goes with</h2>' + listed(p.l.map(function (o) { return '<li style="' + tintOf(o) + '"><a' + to('p/' + o) + '>' + esc(D.pages[o].t) + '</a><span>' + esc(placeOf(o)) + '</span></li>'; }).concat(p.x.map(function (x) { return '<li class="away"><a' + to(elsewhere(x)) + '>' + esc(other(x).t) + '</a><span>Other knowledge base</span></li>'; })), 8) + '</section>';
    if (p.r.length) info += '<section class="must"><h2>Rules that apply</h2>' + listed(p.r.map(function (r) { return '<li' + (r[1] ? ' class="red"' : '') + '>' + (r[1] ? I.stop : I.check) + '<a' + to('p/' + r[2]) + '>' + esc(r[0]) + '</a></li>'; }), 8) + '</section>';
    var file = esc(p.p.split('/').pop());
    if (s && s.e) info += '<section><h2>Who has the last word</h2><p>' + esc(cap(s.e)) + '. ' + esc(s.y) + '</p></section>';
    info += '<section><h2>The file</h2><p>' + (p.f ? '<a href="' + esc(p.f) + '" target="_blank" rel="noopener">' + file + '</a>' : file) + '</p></section><section><h2>Something wrong or missing?</h2><p><button type="button" class="copy" data-copy="' + esc('About the page "' + p.t + '" (' + p.p + '): ') + '">' + I.copy + 'Copy a note for my AI helper</button></p></section>';
    var ride = beside.length > 1 && beside.length < 20 ? '<ol class="ride">' + beside.map(function (o) { return '<li><a' + to('p/' + o) + (o === k ? ' aria-current="page"' : '') + ' data-tip="' + esc(D.pages[o].t) + '" data-more="' + esc(D.pages[o].w) + '" aria-label="' + esc(D.pages[o].t) + '"><i></i></a></li>'; }).join('') + '</ol>' : '';
    var trail = s ? [[s.t, 's/' + s.id]].concat(f ? [[f.t, 's/' + s.id + '/' + f.id]] : [], p.up ? [[D.pages[p.up].t, 'p/' + p.up]] : []) : p.z[1] === 'more' ? [['Records and sources', 'more']] : [['Where things stand', 'now'], [p.z[0], p.z[1]]];
    var facts = (p.b ? '<li>' + I.book + esc(p.b) + '</li>' : '') + (p.c ? '<li>' + I.clock + 'Changed ' + day(p.c) + '</li>' : '') + '';
    return '<header class="band' + (s ? '' : ' plain') + '" style="' + tint(s) + '">' + crumbs(trail.concat([[p.t]])) + ride + '<h1>' + esc(p.t) + '</h1>' + (p.w ? '<p class="what">' + esc(ended(p.w)) + '</p>' : '') + (facts ? '<ul class="facts">' + facts + '</ul>' : '') + '<div class="mark">' + I[s ? s.i : 'paper'] + '</div></header>' +
      '<div class="inner sheet" style="' + tint(s) + '">' + (parts.length > 1 ? '<details class="rest toc-top"><summary>' + I.fold + 'On this page</summary><ul>' + parts.join('') + '</ul></details>' : '') + '<article>' +
      (p.v ? '<p class="old">' + I.warn + '<span>This no longer holds. ' + (p.v[1] ? 'It was replaced by <a' + to('p/' + p.v[1]) + '>' + esc(p.v[0]) + '</a>.' : 'A later choice replaced it.') + '</span></p>' : '') + (p.o ? '<p class="old">' + I.warn + '<span>This page may be out of date. ' + esc(p.o) + '</span></p>' : '') + body.innerHTML + '</article><aside class="info">' + info + '</aside>' + way(k, s, f) + '</div>';
  }
  // what the text is made of decides how it looks: steps, tiles, tables with bars, commands
  function dress(box) {
    [].slice.call(box.children).forEach(function (e) {
      var items = [].slice.call(e.children);
      if (e.tagName === 'OL' && items.length > 1 && !e.start || e.tagName === 'OL' && items.length > 1 && e.start === 1) e.className = 'steps';
      if (e.tagName === 'UL' && items.length > 1 && items.length < 7 && items.every(function (li) { return li.firstChild && li.firstChild.nodeName === 'STRONG' && li.textContent.length < 260; })) {
        e.className = 'tiles';
        items.forEach(function (li) { var name = li.firstChild, next = li.childNodes[1]; name.textContent = name.textContent.replace(/[.:]$/, ''); if (next && next.nodeType === 3) next.textContent = cap(next.textContent.replace(/^[\s:,.]+/, '')); });
      }
      if (e.tagName === 'PRE') {
        var wrap = document.createElement('div'), words = e.textContent, kind = e.dataset.lang || '', shell = /^(|bash|sh|shell|zsh|console|powershell|ps1|cmd|bat)$/.test(kind);
        wrap.className = 'term'; e.replaceWith(wrap);
        wrap.innerHTML = '<div><span>' + (kind === 'mermaid' ? 'Drawing, as text' : kind && !shell ? esc(kind.toUpperCase()) : kind ? 'Commands' : 'Text') + '</span><button type="button" data-copy="' + esc(words) + '" data-short="1">' + I.copy + 'Copy</button></div>'; wrap.append(e);
        if (shell && kind) e.innerHTML = '<code>' + esc(words).replace(/(^|\s)(#[^\n]*)/g, '$1<i>$2</i>') + '</code>';
      }
      var table = e.className === 'wide-table' ? e.querySelector('table') : null;
      if (table) {
        var rows = all('tbody tr', table), heads = all('th', table);
        for (var c = 1; rows.length > 2 && c < heads.length; c++) {
          var v = rows.map(function (r) { return r.cells[c] ? r.cells[c].textContent.trim() : ''; });
          // numbers that count something get a bar; a port, a year or a version is only a name
          if (/\b(port|year|id|no|number|version|code|vlan|date)s?\b/i.test(heads[c].textContent) || !v.every(function (x) { return /^\d+(\.\d+)?$/.test(x); })) continue;
          var top = Math.max.apply(null, v.map(Number));
          rows.forEach(function (r, i) { r.cells[c].innerHTML = '<span class="val"><b>' + v[i] + '</b><i><u style="width:' + (top ? v[i] / top * 100 : 0) + '%"></u></i></span>'; });
        }
      }
    });
  }

  // ------------------------------------------------------------ the project, and what is kept beside the knowledge
  function side(id, title) { return '<header class="band plain">' + crumbs([[title]]) + '<h1>' + title + '</h1><p class="what">' + one('.what', document.getElementById(id)).innerHTML + '</p></header><div class="inner">' + inner(id) + '</div>'; }
  var ends = function (e) { return text(e.outerHTML.replace(/<(\/?)h3\b/g, '<$1h2').replace(/<(\/?)h4\b/g, '<$1h5')); };
  function project(id) {
    var g = PARTS.find(function (o) { return o.id === id; });
    var tabs = '<nav class="tabs" aria-label="Parts of where things stand"><a' + to('now') + (g ? '' : ' aria-current="page"') + '>Overview</a>' + PARTS.map(function (o) { return '<a' + to(o.id) + (o === g ? ' aria-current="page"' : '') + '>' + esc(o.t) + (o.n ? '<b>' + o.n + '</b>' : '') + '</a>'; }).join('') + '</nav>';
    var head = function (trail, title, what) { return '<header class="band plain">' + crumbs(trail) + '<h1>' + esc(title) + '</h1>' + (what ? '<p class="what">' + what + '</p>' : '') + tabs + '</header>'; };
    if (!g) {
      var box = document.createElement('div'), past = one('#now .then'); box.innerHTML = one('#now .notes').outerHTML;
      if (past) { box.prepend(past.cloneNode(true)); past = one('.past', box); whole(past).slice(8).forEach(function (li) { li.remove(); }); all('.rest', past).forEach(function (d) { d.remove(); }); past.insertAdjacentHTML('beforeend', '<p class="rest"><a' + to('now/changed') + '>All that changed</a></p>'); }
      return head([['Where things stand']], 'Where things stand', one('.what', document.getElementById('now')).innerHTML) + '<div class="inner">' + (columns(5) || '<p class="what">Nothing has been written down about the work yet.</p>') + ends(box) + '</div>';
    }
    return head([['Where things stand', 'now'], [g.t]], g.t, esc(SAID[g.k])) + '<div class="inner">' + (g.n === null ? alone(g) : cards(g)) + '</div>';
  }
  // all of one group: questions by who can answer them, decisions by month
  function cards(g) {
    var groups = [], items = whole(g.el);
    if (!items.length) return '<p class="what">' + one('p', g.el).innerHTML + '</p>';
    items.forEach(function (li) { var name = li.dataset.who || li.dataset.on || '', at = groups.find(function (o) { return o.name === name; }); if (!at) groups.push(at = {name: name, items: []}); at.items.push(li); });
    return '<div class="' + g.el.className + ' cards">' + groups.map(function (o) { return (groups.length > 1 || o.name ? '<h2>' + esc(o.name ? cap(o.name) : g.k === 'ask' ? 'Nobody is named' : 'Without a date') + '<b>' + o.items.length + '</b></h2>' : '') + '<ul>' + o.items.map(function (li) { return text(li.outerHTML); }).join('') + '</ul>'; }).join('') + '</div>';
  }
  function alone(g) {
    var box = document.createElement('div'); box.innerHTML = g.k === 'changed' ? g.el.parentNode.outerHTML : '<div class="notes one">' + g.el.outerHTML + '</div>';
    one('h3', box).remove(); all('details.rest', box).forEach(function (d) { d.open = true; if (g.k !== 'health') { one('summary', d).remove(); d.replaceWith.apply(d, [].slice.call(d.childNodes)); } });
    return ends(box);
  }

  // ------------------------------------------------------------ drawing and moving about
  function draw(keep) {
    var list = one('.know'), was = list ? list.scrollTop : 0;
    if (!keep) app.innerHTML = '<button type="button" class="skip" data-skip>Skip the menu</button><div class="d">' + nav() + '<main tabindex="-1"></main></div>';
    var main = one('main', app), W = Math.floor(main.clientWidth - 2 * parseFloat(getComputedStyle(main).getPropertyValue('--px')) * 16);
    main.innerHTML = (at.v === 'p' ? page(at.k) : at.v === 's' ? subjectPage(at.s, at.f) : at.v === 'now' ? project(at.g) : at.v === 'more' ? side('more', 'Records and sources') : '<div class="inner">' + start(W) + '</div>') +
      '<footer>' + text(one('#everything footer').innerHTML) + (D.errors ? '<p><a' + to('now/health') + '>The check found ' + many(D.errors, 'mistake') + ' in these notes</a></p>' : '') + '</footer>';
    if (at.v === 'p') all('.prose', main).slice(0, 1).forEach(dress);
    if (at.v === 's') { var first = one('.rows li [data-peek]'); if (first) show(first.dataset.peek); each(); }
    if (at.v === 'home') fit();
    one('.know').scrollTop = was; if (!keep) toHere();
    document.title = (at.v === 'p' ? D.pages[at.k].t + ' · ' : at.v === 's' ? subject(at.s).t + ' · ' : at.v === 'now' ? (at.g ? PARTS.find(function (g) { return g.id === at.g; }).t : 'Where things stand') + ' · ' : '') + D.name;
  }
  function toHere() {
    var list = one('.know'), here = list.querySelector('[aria-current]'); if (!here) return;
    var a = here.getBoundingClientRect(), b = list.getBoundingClientRect(); if (a.top < b.top || a.bottom > b.bottom) list.scrollTop += a.top - b.top - b.height / 3;
  }
  // on a small screen the menu lies over the page, which waits behind it and keeps its place
  function slide(yes) {
    var d = one('.d'), bar = innerWidth - root.clientWidth; if (!d || d.classList.contains('open') === yes) return;
    d.classList.toggle('open', yes); one('.menu').setAttribute('aria-expanded', String(yes)); all('.skip,.top,main').forEach(function (e) { e.inert = yes; });
    root.style.overflow = yes ? 'hidden' : ''; document.body.style.paddingRight = yes && bar ? bar + 'px' : '';
    if (yes) { toHere(); one('.shut').focus(); } else if (one('.side').contains(document.activeElement) || document.activeElement === document.body) one('.menu').focus();
  }
  matchMedia('(max-width:56rem)').addEventListener('change', function () { slide(false); });
  function menuOnly() { var was = one('.know').scrollTop, box = document.createElement('div'); box.innerHTML = nav(); one('.know').replaceWith(one('.know', box)); one('.know').scrollTop = was; }
  function jump(smooth) {
    var goal = at.part && all('main [data-id]').find(function (e) { return e.dataset.id === at.part; });
    if (!goal) { scrollTo(0, 0); return; }
    var fold = goal.closest('details'); if (fold) fold.open = true;
    if (goal.closest('.cards')) goal.classList.add('here');
    scrollTo({top: goal.getBoundingClientRect().top + scrollY - (innerWidth <= 896 ? 68 : 20), behavior: smooth ? 'smooth' : 'auto'});
  }
  function follow(route) {
    var was = at; at = read(route); slide(false);
    if (was.v === 'p' && at.v === 'p' && was.k === at.k && at.part && one('main')) { jump(true); return; }
    reveal(); draw(); jump(); if (at.v === 'p') last = at.k;
  }
  function go(route) {
    scrolls[location.hash] = scrollY; hint();
    if (hash() !== route) history.pushState(null, '', '#' + route);
    follow(route); if (at.v !== 'home') one('main').focus({preventScroll: true});
  }
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  addEventListener('popstate', function () { follow(hash()); if (scrolls[location.hash]) scrollTo(0, scrolls[location.hash]); });
  ['pointerdown', 'pointermove'].forEach(function (name) { document.addEventListener(name, function (event) { touch = event.pointerType === 'touch'; }, {passive: true}); });

  function copy(b) {
    var d = b.dataset, was = b.innerHTML;
    var done = function () { b.textContent = d.short ? 'Copied' : 'Copied. Paste it to your AI helper and finish the sentence.'; setTimeout(function () { b.innerHTML = was; }, 3000); };
    var old = function () { var t = document.createElement('textarea'); t.value = d.copy; document.body.append(t); t.select(); document.execCommand('copy'); t.remove(); done(); };
    if (navigator.clipboard) navigator.clipboard.writeText(d.copy).then(done, old); else old();
  }
  document.addEventListener('click', function (event) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (event.target.matches('.d.open')) { slide(false); return; }
    var spot = under(event), hit = event.target.closest('a[href^="#"],button'), d, value;
    if (spot) {
      event.preventDefault();
      if (touch && told !== spot) { say(spot); one('.tell').scrollIntoView({block: 'nearest', behavior: 'smooth'}); } else go(target(spot));
      return;
    }
    if (!hit || !app.contains(hit)) return;
    d = hit.dataset; hint();
    if ('tell' in d) { event.preventDefault(); say(d.tell || null); if (!event.detail) { value = one('.tell button, .tell a'); if (value) value.focus(); } return; }
    if ('open' in d) { value = hit.getAttribute('aria-expanded') !== 'true'; unfold(hit, value); if (value) show(d.peek); return; }
    if ('each' in d) { value = !!one('[data-open][aria-expanded=false]'); all('[data-open]').forEach(function (b) { unfold(b, value); }); return; }
    if (d.peek && one('.peek').offsetParent && one('.peek').dataset.k !== d.peek) { event.preventDefault(); show(d.peek); return; }
    if (hit.getAttribute('href')) { event.preventDefault(); value = d.seek; go(hit.getAttribute('href').slice(1)); if (value) { seek = value; reach(); } return; }
    if (d.fold) { mine.delete(d.fold); if (open.has(d.fold)) open.delete(d.fold); else open.add(d.fold); menuOnly(); all('[data-fold]').forEach(function (b) { if (b.dataset.fold === d.fold) b.focus(); }); return; }
    if (d.every) { open.clear(); mine.clear(); if (d.every === 'open') D.subjects.forEach(function (s) { open.add(s.id); s.folders.forEach(function (f) { open.add(s.id + '/' + f.id); }); }); menuOnly(); one('[data-every]').focus(); return; }
    if ('copy' in d) { copy(hit); return; }
    if ('skip' in d) { one('main').focus(); return; }
    if (hit.matches('.menu,.shut')) { slide(hit.matches('.menu')); return; }
    if (hit.classList.contains('shade')) {
      value = root.classList.toggle('light');
      try { localStorage.setItem('kb-shade', value ? 'light' : 'dark'); } catch (problem) { /* it holds until the page is closed */ }
      all('.shade').forEach(function (b) { b.innerHTML = value ? I.moon : I.sun; b.title = (value ? 'Dark' : 'Light') + ' colours'; b.setAttribute('aria-label', b.title); });
    }
  });

  // a small label beside whatever is pointed at
  var bubble = document.createElement('div'); bubble.id = 'tip'; bubble.hidden = true; document.body.append(bubble);
  function hint(e) {
    bubble.hidden = !e; if (!e) return;
    bubble.textContent = ''; var b = document.createElement('b'), m = document.createElement('span'); b.textContent = e.dataset.tip; m.textContent = e.dataset.more || ''; bubble.append(b, m);
    var r = e.getBoundingClientRect(), w = bubble.offsetWidth, h = bubble.offsetHeight;
    bubble.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px'; bubble.style.top = (r.top - h - 8 < 60 ? r.bottom + 8 : r.top - h - 8) + 'px';
  }
  var rest, aim = null;
  document.addEventListener('mouseover', function (event) { if (!touch && event.target.closest) hint(event.target.closest('[data-tip]')); });
  document.addEventListener('focusin', function (event) {
    if (touch) return;
    var name = event.target.closest('.ring a'), row = event.target.closest('[data-lit]'); hint(event.target.closest('[data-tip]'));
    if (name) say(name.dataset.s ? 's:' + name.dataset.s : 'x'); else if (row) lit(row.dataset.lit || told);
  });
  // at most once for each picture the screen shows: the ring answers at once, the panel beside it when the pointer rests, so that it stays on the way there
  var moved = null;
  document.addEventListener('mousemove', function (event) { if (!moved) requestAnimationFrame(follows); moved = event; }, {passive: true});
  function follows() {
    var event = moved, svg = one('.ring'); moved = null; if (touch || !svg || !event.target.closest) return;
    var k = under(event), row = event.target.closest('[data-lit]');
    if (!svg.style.cursor !== !k) svg.style.cursor = k ? 'pointer' : '';
    if (k !== aim) { aim = k; clearTimeout(rest); if (k) rest = setTimeout(function () { say(k); }, 90); }
    lit(k || row && row.dataset.lit || told);
  }
  document.addEventListener('scroll', function () { hint(); }, {passive: true});

  // ------------------------------------------------------------ the search
  var things = null, seek = null, BLOCKS = 'p,li,tr,dd,h4,h5,h6,pre,figcaption';
  var bare = function (s) { return s.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/['\u2019]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim(); };
  // a word without its ending, so that "uploading" finds "upload" and "uploaded"
  var stem = function (w) {
    var s = w.length > 4 && /ies$/.test(w) ? w.slice(0, -3) : w.length > 3 && /[^s]s$/.test(w) ? w.slice(0, -1) : w, t = s.replace(/(ing|ed)$/, '');
    return t === s || t.length < 3 || !/[aeiouy]/.test(t) ? s : t.replace(/([bdgklmnprt])\1$/, '$1');
  };
  // words that say nothing about what is looked for, and words people use for the same thing
  var SMALL = new Set('a an and any are as at be been being by can could did do does for from get got had has have how i if in into is it its me my need of on or our please should so than that the their them then there they this to us was we were what when where which who whom whose why will with would you your'.split(' '));
  var SAME = ['backup,back up,restore,recover,bring back,put back,putting back,copies', 'sign in,log in,login,logon,log on,password,passcode,locked out', 'laptop,computer,pc,notebook,machine', 'phone,mobile,handset,smartphone', 'down,dead,outage,broken,breaks,fails,failed,not working,does not work,stopped working,offline,crash',
    'error,fault,bug,problem,issue,mistake', 'payroll,salary,wage,payslip,paid', 'holiday,vacation,day off,time off,absence,leave', 'buy,purchase,order,procure', 'cost,price,budget,spend,expense,expensive,money,charge,fee', 'supplier,vendor,provider', 'customer,client',
    'employee,staff,colleague,worker', 'new employee,new colleague,starter,joiner,first day,onboarding', 'leaver,leaves,quit,last day,offboarding,left the company', 'deploy,release,publish,go live,rollout,roll out,ship', 'undo,roll back,rollback,revert', 'delete,remove,erase,wipe,get rid of', 'keep,kept,retention,store,how long',
    'breach,leak,hacked,attack,phishing,scam', 'lost,stolen,stole,theft,missing', 'restart,reboot,turn off,switch off,shut down', 'big,large,size,limit,maximum', 'document,file,attachment', 'picture,photo,image', 'approval,approve,sign off,signature', 'answer,reply,respond,response', 'department,team', 'travel,trip,train,flight,hotel,abroad', 'badge,card,pass', 'christmas,december', 'quick,soon,how long,how fast', 'move,switch,transfer', 'share,send,hand over', 'permission,access,rights,allowed,may see', 'meeting,call,conference', 'wifi,wi fi,wireless,network,internet', 'email,e mail,mail,inbox', 'slow,speed,performance,fast,takes long', 'test,check,verify', 'setting,configuration,config,set up,setup,install',
    'owner,responsible,in charge,contact,decides', 'rule,policy,guideline', 'update,upgrade,patch,new version', 'help,support,helpdesk,help desk,service desk,ticket', 'office,site,building,location', 'screen,monitor,display', 'deadline,due', 'urgent,emergency,priority', 'code,source,repository,repo', 'architecture,design,structure,fits together',
    'night,overnight,nightly,after hours', 'refund,money back,reimburse', 'invoice,bill,billing', 'secret,key,token,credential', 'privacy,personal data,gdpr'].map(function (g) { return g.split(','); });
  // everything a reader may look for: pages, folders, single rules, questions, tasks and other knowledge bases
  function gather() {
    var list = [], add = function (route, t, place, w, e, style, less) { list.push({r: route, t: t, p: place, c: style || '', less: less, w: w, e: e, in: [' ' + bare(t), ' ' + bare(place), ' ' + bare(w), ' ' + bare((e || []).map(function (o) { return all(BLOCKS, o).filter(says).map(words).join(' ') || (one(BLOCKS, o) ? '' : o.textContent); }).join(' '))]}); };
    var section = function (e, place, style) { add(e.id, one('h4', e).textContent, place, '', [e], style); };
    D.subjects.forEach(function (s) { add('s/' + s.id, s.t, size(s), s.a, null, tint(s)); s.folders.forEach(function (f) { add('s/' + s.id + '/' + f.id, f.t, s.t + ', ' + many(kin(f.pages).length, 'page'), f.a, null, tint(s)); }); });
    Object.keys(D.pages).forEach(function (k) {
      var p = D.pages[k], f = folderOf(p), e = one('.body', written(k)); add('p/' + k, p.t, placeOf(k) + (f ? ' / ' + f.t : ''), p.w, [one('.prose', e)], tintOf(k), !p.s && p.z[1] === 'more'); list[list.length - 1].in[1] += ' ' + bare(k.split('/').pop()); if (p.a) list[list.length - 1].in[2] += ' ' + bare(p.a);
      all('.rules > section[id]', e).forEach(function (x) { section(x, 'Rule', tintOf(k)); }); all('.kept > section[id]', e).forEach(function (x) { section(x, 'Other knowledge base', tintOf(k)); });
    });
    [['ask', 'Needs an answer'], ['later', 'Not started']].forEach(function (g) { all('#now .' + g[0] + ' li[id]').forEach(function (li) { add(li.id, one('b', li).textContent, g[1], '', all('.all', li).filter(function (o) { return !one('button', o); })); }); });
    all('#now .never li').forEach(function (li) { var said = bare(li.textContent); if (!list.some(function (x) { return x.p === 'Rule' && x.in[3].indexOf(said) >= 0; })) add('now/limits', li.textContent.trim(), 'Must never happen', '', null); });
    return list;
  }
  function leaf(e) { return !one('p,li,tr', e); }
  // a line that only leads elsewhere, such as "See also", says nothing about its own page
  function says(e) { return leaf(e) && (!one('a', e) || words(e).length - all('a', e).reduce(function (n, a) { return n + a.textContent.length; }, 0) > 24); }
  function words(e) { return e.tagName === 'TR' ? [].map.call(e.children, function (c) { return c.textContent.trim(); }).join(', ') : e.textContent.trim().replace(/\s+/g, ' '); }
  // how many letters differ, two that changed places counting once; more than `most` is all the same
  function apart(a, b, most) {
    if (Math.abs(a.length - b.length) > most) return 9;
    var was = [], row = [], next, i, j; for (j = 0; j <= b.length; j++) row[j] = j;
    for (i = 1; i <= a.length; i++) {
      next = [i];
      for (j = 1; j <= b.length; j++) { next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) next[j] = Math.min(next[j], was[j - 2] + 1); }
      was = row; row = next;
    }
    return row[b.length];
  }
  var known = null;
  function meant(w) {  // the word of these pages that a mistyped one is closest to
    if (!known) { known = {}; things.forEach(function (x) { new Set(x.in.join('').split(' ')).forEach(function (o) { if (o.length > 3) known[o] = (known[o] || 0) + 1; }); }); }
    var most = w.length > 7 ? 2 : 1, best = '', least = 9;
    Object.keys(known).forEach(function (o) { var n = apart(w, o, most) + (o[0] === w[0] ? 0 : .5); if (n <= most && (n < least || n === least && known[o] > known[best])) { least = n; best = o; } });
    return best;
  }
  // the words asked for, each with the others that mean the same
  function terms(ask) {
    var rest = ' ' + bare(ask) + ' ', out = [];
    SAME.forEach(function (g) { g.forEach(function (o) { if (o.indexOf(' ') > 0 && rest.indexOf(' ' + o + ' ') >= 0) { rest = rest.replace(' ' + o + ' ', ' '); out.push({w: o, also: g.filter(function (x) { return x !== o; })}); } }); });
    var single = rest.split(' ').filter(Boolean), said = single.filter(function (w) { return !SMALL.has(w); });
    (said.length || out.length ? said : single).forEach(function (w) {
      var s = stem(w), seen = things.some(function (x) { return x.in.some(function (t) { return t.indexOf(' ' + s) >= 0 || s.length > 3 && t.indexOf(s) >= 0; }); }), g = SAME.find(function (o) { return o.some(function (x) { return stem(x) === s; }); }), right = !seen && !g && s.length > 3 ? meant(w) : '';
      if (right) { s = stem(right); g = SAME.find(function (o) { return o.some(function (x) { return stem(x) === s; }); }); }
      out.push({w: s, right: right, also: g ? g.map(stem).filter(function (x) { return x !== s; }) : []});
    });
    return out;
  }
  // a word counts more the rarer it is, and more in a title than in the text; one that is found nowhere does not empty the list
  function hits(ask) {
    things = things || gather();
    var list = terms(ask), whole = bare(ask), worth = [[10, 5], [5, 3], [4, 2], [2, 1]], all_ = 0;
    var point = function (x, w) { return x.in.reduce(function (m, s, i) { var at = s.indexOf(' ' + w), v = 0, n = 0; if (at >= 0) { v = worth[i][0] * (/^s? /.test(s.slice(at + 1 + w.length) + ' ') ? 1.25 : 1); while (i === 3 && n < 4 && (at = s.indexOf(' ' + w, at + 1)) >= 0) { n++; v += .4; } } else if (w.length > 3 && s.indexOf(w) >= 0) v = worth[i][1]; return Math.max(m, v) + (m && v ? .5 : 0); }, 0); };
    var found = things.map(function (x) { return list.map(function (t) { return Math.max(point(x, t.w), t.also.reduce(function (m, w) { return Math.max(m, point(x, w)); }, 0) * .5); }); });
    var rare = list.map(function (t, i) { var n = found.filter(function (f) { return f[i]; }).length, r = n ? Math.log(1 + things.length / n) : 0; all_ += r; return r; });
    var got = things.map(function (x, n) {
      var points = 0, met = 0; found[n].forEach(function (v, i) { points += v * rare[i]; if (v) met += rare[i]; });
      if (!points) return null;
      if (whole.indexOf(' ') > 0) x.in.forEach(function (s, i) { if (s.indexOf(' ' + whole) >= 0) points += worth[i][0] * all_ / 2; });
      if (x.in[0] === ' ' + whole) points *= 1.5;
      return {x: x, n: points * met / all_ * (x.less ? .4 : 1), all: found[n].every(Boolean)};
    }).filter(Boolean).sort(function (a, b) { return b.n - a.n; });
    // among the best, one that says it in a single place comes before one with the words all over
    got.slice(0, 40).forEach(function (g) { g.spot = spot(g.x, list, rare); g.n *= 1 + (g.spot ? g.spot.n / all_ : 0); });
    got.sort(function (a, b) { return b.n - a.n; });
    var whole_ = got.some(function (g) { return g.all; }); got = got.filter(function (g) { return g.n >= got[0].n * (whole_ ? .12 : .05); });
    return {list: got, near: got.length && !got.some(function (g) { return g.all; }), right: list.filter(function (t) { return t.right; }).map(function (t) { return t.right; }), terms: list};
  }
  // the sentence of a page that says most of what was asked
  function spot(x, list, rare) {
    var best = null; (x.e || []).forEach(function (e) { all(BLOCKS, e).filter(says).forEach(function (b) {
      var said = words(b), s = ' ' + bare(said), n = 0; list.forEach(function (t, i) { if (s.indexOf(' ' + t.w) >= 0) n += rare[i]; else if (t.also.some(function (w) { return s.indexOf(' ' + w) >= 0; })) n += rare[i] * .5; });
      if (n && (!best || n > best.n)) best = {n: n, said: said};
    }); });
    return best;
  }
  function shown(said, list) {
    var any = [], html = ''; list.forEach(function (t) { any.push(t.w); any = any.concat(t.also); });
    var re = new RegExp('(^|[^\\p{L}\\p{N}])((?:' + any.map(function (w) { return w.split(' ').join('[^\\p{L}\\p{N}]+'); }).sort(function (a, b) { return b.length - a.length; }).join('|') + ')[\\p{L}\\p{N}]*)', 'giu'), at = said.search(re), from = at > 60 ? said.lastIndexOf(' ', at - 30) + 1 : 0, end = from + 120;
    if (end < said.length) end = said.lastIndexOf(' ', end); else end = said.length;
    html = esc(said.slice(from, end)).replace(re, '$1<mark>$2</mark>');
    return (from ? '\u2026 ' : '') + html + (end < said.length ? ' \u2026' : '');
  }
  document.addEventListener('input', function (event) {
    if (event.target.id !== 'q') return;
    var ask = event.target.value.trim(), list = one('.found'), got; list.hidden = !ask; one('.count').textContent = ''; if (!bare(ask)) { list.hidden = true; return; }
    got = hits(ask); one('.count').textContent = got.near ? 'Nothing has all of these words. ' + Math.min(6, got.list.length) + ' come close.' : got.list.length ? got.list.length + ' found' : 'Nothing found';
    list.innerHTML = (got.right.length ? '<li class="none">Looking for <b>' + got.right.map(esc).join(', ') + '</b></li>' : got.near ? '<li class="none">Not all of these words stand together anywhere. This comes closest:</li>' : '') +
      got.list.slice(0, 6).map(function (g) {
        var x = g.x, said = g.spot && bare(g.spot.said) !== bare(x.t) ? g.spot.said : x.w;
        return '<li style="' + x.c + '"><a' + to(x.r) + (g.spot ? ' data-seek="' + esc(g.spot.said) + '"' : '') + '><b>' + esc(x.t) + '</b><span>' + esc(x.p) + '</span>' + (said ? '<q>' + shown(said, got.terms) + '</q>' : '') + '</a></li>';
      }).join('') + (got.list.length > 6 && !got.near ? '<li class="none">' + (got.list.length - 6) + ' more. Add a word to narrow it down.</li>' : got.list.length ? '' : '<li class="none">Nothing found. Try another word.</li>');
  });
  // from the search straight to the sentence that was found
  function reach() {
    var said = seek, goal; seek = null; if (!said || at.v !== 'p') return;
    goal = all('main article').reduce(function (m, e) { return m || all('p,li,tr,dd,h2,h3,h4,pre,figcaption', e).find(function (b) { return leaf(b) && words(b) === said; }); }, null);
    if (!goal) return;
    for (var fold = goal.closest('details'); fold; fold = fold.parentElement.closest('details')) fold.open = true;
    goal.classList.add('hit');
    var top = goal.getBoundingClientRect().top; if (top > innerHeight * .7 || top < 0) scrollTo(0, top + scrollY - innerHeight * .3);
  }
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') { say(null); hint(); if (event.target.id !== 'q' || !event.target.value) slide(false); }
    if (event.target.id !== 'q') return;
    if (event.key === 'Enter') { var a = one('.found a'); if (a) a.click(); }
    if (event.key === 'Escape') { event.target.value = ''; one('.found').hidden = true; }
  });
  document.addEventListener('focusout', function (event) { var box = one('.find'); if (box && box.contains(event.target) && event.relatedTarget && !box.contains(event.relatedTarget)) one('.found').hidden = true; });

  var days = Math.floor((Date.now() - new Date(one('#everything footer time').getAttribute('datetime'))) / 864e5);
  if (days > 0) document.getElementById('age').textContent = days === 1 ? ', yesterday,' : ', ' + days + ' days ago,';
  var wait, width = innerWidth; addEventListener('resize', function () { clearTimeout(wait); wait = setTimeout(function () { if (at.v === 'home' && innerWidth !== width) draw(true); width = innerWidth; }, 120); });
  follow(hash());
})();
"""


# ---------------------------------------------------------------- writing it

class NotFit(Exception):
    """Something in the files must not be shown to others as it is."""


class NotOurs(Exception):
    """The place for the page holds something this script did not make."""


def check_place(folder: Path) -> None:
    """Refuse a place that holds something this script did not make, or that git would see."""
    target, ignore = folder / "index.html", folder / ".gitignore"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise NotOurs(f"{folder.name} is not a folder of this project")
    if target.is_symlink() or (target.exists() and not (target.is_file() and MARK in target.read_text(encoding="utf-8", errors="replace")[:400])):
        raise NotOurs(f"{folder.name}/index.html was not made by this script; it is left alone")
    if ignore.exists():
        lines = [line.strip() for line in ignore.read_text(encoding="utf-8", errors="replace").splitlines()]
        if "*" not in lines or any(line.startswith("!") for line in lines):
            raise NotOurs(f"{folder.name}/.gitignore does not hide everything (one line with only *), so git would see the page")


def write_whole(target: Path, text: str) -> None:
    """Write beside the target and put it in place, so that nobody ever meets half a file.

    The place is looked at once more each time: someone may have put a file there meanwhile.
    Windows refuses for a moment while another check or a browser has the file open."""
    handle, draft = tempfile.mkstemp(dir=target.parent, suffix=".part")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            out.write(text)
        os.chmod(draft, 0o644)
        put_in_place(draft, target)
    except BaseException:
        Path(draft).unlink(missing_ok=True)
        raise


def put_in_place(draft: str, target: Path) -> None:
    for wait in (0.05, 0.1, 0.2, 0.4, None):
        check_place(target.parent)
        try:
            os.replace(draft, target)
            return
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def page_text(checker: kb.Checker, report: kb.Report, files_at: str | None = "../") -> str:
    return Writer(Reader(checker, report).overview(), checker.cfg, files_at).document()


def make(checker: kb.Checker, report: kb.Report) -> Path:
    """Write the page and give its path. A reader never meets half a page: it is put in place whole."""
    folder = checker.root / FOLDER
    target, ignore = folder / "index.html", folder / ".gitignore"
    check_place(folder)
    text = page_text(checker, report)
    folder.mkdir(exist_ok=True)
    if not ignore.exists():
        write_whole(ignore, "# made by kb_page.py on every machine; never committed\n*\n")
    write_whole(target, text)
    return target


def not_in_git(checker: kb.Checker) -> list[str]:
    """Pages on this machine only: new ones, and ones git is told to ignore. A website shows them all the same."""
    places = [str(place) for place in (checker.cfg.kb, checker.cfg.plans) if place.is_dir()]
    return [name for name in checker.clock._git("-c", "core.quotepath=off", "ls-files", "--others", "--", *places).splitlines() if name.endswith(".md")] if checker.clock.git and places else []


def files_on_the_web(checker: kb.Checker) -> str | None:
    """Where people find the files of this project: what GitHub's own runner says, or the address git pushes to."""
    git = checker.clock._git
    server, name, branch = (os.environ.get(key, "") for key in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_REF_NAME"))
    if not name:
        found = re.match(r"(?:https?://(?:[^@/\s]*@)?|(?:ssh://)?git@)([\w.-]+)(?::\d+)?[:/]([\w./~-]+?)(?:\.git)?/?$", git("remote", "get-url", "origin"))
        if not found or "git" not in found.group(1):
            return None
        server, name, branch = f"https://{found.group(1)}", found.group(2), git("rev-parse", "--abbrev-ref", "HEAD")
    return f"{server}/{name}/blob/{quote(branch or 'HEAD')}/{quote(git('rev-parse', '--show-prefix'))}"


def make_site(checker: kb.Checker, report: kb.Report, folder: Path) -> Path:
    """Write the page into a folder that is put on a website. Links to files lead to the repository."""
    check_place(folder)
    unfit = [f"{checker.r(path)} {problem}" for path in checker.texts() for problem in kb.unfit(kb.read(path))]
    if unfit:
        raise NotFit("it must not be put on a website while " + "\n  and ".join(unfit))
    text = page_text(checker, report, files_on_the_web(checker))
    folder.mkdir(parents=True, exist_ok=True)
    write_whole(folder / "index.html", text)
    return folder / "index.html"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make a web page from which a person can read the knowledge base.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--open", action="store_true", help="open the page in the browser")
    parser.add_argument("--site", metavar="DIR", help="write it into this folder instead, to be put on a website such as GitHub Pages")
    args = parser.parse_args(argv)
    checker = kb.Checker(Path(args.root), ancestors=False)
    if not checker.cfg.entry.is_file() and not checker.cfg.kb.is_dir():
        print("No knowledge base here: neither an entry file nor a knowledge base folder.")
        return 1
    try:
        target = make_site(checker, checker.run(), Path(args.site).resolve()) if args.site else make(checker, checker.run())
    except (NotOurs, NotFit, OSError) as problem:
        print(f"No page made: {problem}")
        return 1
    print(target)
    loose = not_in_git(checker) if args.site else []
    if loose:
        print(f"On it too, though git does not have them: {', '.join(loose[:10])}{f' and {len(loose) - 10} more' if len(loose) > 10 else ''}")
    if args.open and not webbrowser.open(target.as_uri()):
        print("No browser could be started from here; open that file yourself.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
