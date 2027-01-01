"""Tests for kb_page.py. Run: python3 -m unittest test_kb_page -v (from this folder)."""
from __future__ import annotations

import ast
import base64
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import token
import tokenize
import unittest
from pathlib import Path
from unittest import mock

import kb
import kb_page
from test_kb import make_repo, page, write

HERE = Path(__file__).resolve().parent
GIT = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "test@localhost", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "test@localhost", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def git(root: Path, *args: str, day: str = "2026-12-10") -> str:
    env = {**GIT, "GIT_AUTHOR_DATE": f"{day}T10:00:00", "GIT_COMMITTER_DATE": f"{day}T10:00:00"}
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True, env=env).stdout


def commit(root: Path, day: str) -> None:
    git(root, "add", "-A", day=day)
    git(root, "commit", "-qm", "change", day=day)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = make_repo(Path(folder.name).resolve() / "project")

    def text(self, files_at: str | None = "../") -> str:
        checker = kb.Checker(self.root, ancestors=False)
        return kb_page.page_text(checker, checker.run(), files_at)

    def section(self, name: str) -> str:
        """One part of the project, such as `now/ask`."""
        found = re.search(rf'<section[^>]* id="{name}".*?</section>', self.text(), re.S)
        return found.group(0) if found else ""

    def article(self, name: str) -> str:
        """One page as it stands in the file."""
        found = re.search(rf'<article id="p/{re.escape(name)}">.*?</article>', self.text(), re.S)
        return found.group(0) if found else ""

    def rule(self, name: str) -> str:
        found = re.search(rf'<section id="p/product/rules/{name}".*?</section>', self.text(), re.S)
        return found.group(0) if found else ""

    def data(self) -> dict:
        """What the script of the page works with."""
        return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', self.text(), re.S).group(1))

    def add_page(self, name: str, title: str, description: str = "A page.", body: str = "Text.\n", front: str = "") -> Path:
        """A page of an area, listed in its index."""
        path = write(self.root / f"docs/{name}.md", page(description, f"# {title}\n\n{body}", front))
        index = path.parent / "index.md"
        write(index, index.read_text(encoding="utf-8") + f"- [{title}]({path.name}): {description}\n")
        return path

    def add_folder(self, name: str, title: str) -> None:
        write(self.root / f"docs/{name}/index.md", f"# {title}\n\nBelongs here: {title.lower()}.\n\n")

    def add_rule(self, text: str) -> None:
        rules = self.root / "docs/product/rules.md"
        write(rules, rules.read_text(encoding="utf-8") + "\n" + text)

    def own_scripts(self) -> None:
        """The project's own copies, as set-up leaves them."""
        for name in ("kb.py", "kb_page.py"):
            shutil.copy(HERE / name, self.root / "tools" / name)

    def check(self, *args: str, script: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(script or self.root / "tools/kb.py"), "check", "--skip-ancestors", "--root", str(self.root), *args],
                              capture_output=True, text=True, cwd=self.root)


class TheProject(Base):
    def test_rule_with_its_date_and_source(self) -> None:
        self.add_rule("## R-late-return Nobody is fined for one day\n\nRule: The first day late costs nothing.\nSource: owner, 2026-11-20\nUntil: spring has shown it works.\n")
        shown = self.rule("R-late-return")
        for part in ("<h4>Nobody is fined for one day</h4>", "<p>The first day late costs nothing.</p>", "Owner, 20 November 2026</summary>", "<span>For now, until spring has shown it works</span>"):
            self.assertIn(part, shown)
        self.assertEqual(self.text().count("Red line: never to be crossed"), 1)  # R-1 only
        decided = self.section("now/decided")
        self.assertIn('<a href="#p/product/rules/R-late-return">Nobody is fined for one day</a>', decided)
        self.assertIn("20 November 2026, for now", decided)

    def test_a_rule_that_is_its_own_title_is_told_once(self) -> None:
        self.add_rule("## R-no-shared No shared accounts\n\nRule: No shared accounts.\nSource: owner, 2026-11-20\n")
        shown = re.search(r'R-no-shared">.*?</li>', self.section("now/decided"), re.S).group(0)
        self.assertEqual(shown.count("No shared accounts"), 1)

    def test_a_decision_that_is_its_own_title_is_told_once_and_stands_under_its_month(self) -> None:
        write(self.root / "docs/decisions/2026-10-01-one-supplier.md", page("One supplier; read before changing it.", "# One supplier\n", "status: accepted\n"))
        shown = re.search(r"<li[^>]*><b><a[^>]*>One supplier</a>.*?</li>", self.section("now/decided"), re.S).group(0)
        self.assertEqual(shown.count("One supplier"), 1)
        self.assertIn('data-on="October 2026"', shown)

    def test_a_task_is_named_by_its_sentence_when_its_file_name_is_only_the_start_of_it(self) -> None:
        write(self.root / "plans/backlog/a-page-that-says-what-is-bro.md", "A page that says what is broken before people ask.\n")
        write(self.root / "plans/backlog/status-page.md", "Say what is broken before people ask.\n")
        shown = self.section("now/later")
        self.assertIn("<b>A page that says what is broken before people ask.</b>", shown)
        self.assertIn("<b>Status page</b>", shown)

    def test_each_part_of_the_project_and_each_item_has_an_address(self) -> None:
        write(self.root / "plans/to-ask/a.md", "Owner: is it blue?\n")
        write(self.root / "plans/to-ask/b.md", "Legal: is it blue?\n")
        write(self.root / "plans/backlog/c.md", "Paint it.\n")
        ids = re.findall(r' id="(now[^"]*)"', self.text())
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({"now", "now/ask", "now/work", "now/later", "now/decided", "now/health", "now/ask/is-it-blue"} <= set(ids))

    def test_a_question_names_who_decides(self) -> None:
        write(self.root / "plans/to-ask/a.md", "Ingrid, through the owner, before reminders are built: who sends them?\n")
        write(self.root / "plans/to-ask/b.md", "Owner, before sign-in is built: whose phone is it?\n")
        shown = self.section("now/ask")
        self.assertEqual(re.findall(r'data-who="(.*?)"', shown), ["the owner", "Ingrid"])
        self.assertIn("<b>Whose phone is it?</b>", shown)
        self.assertIn('Before sign-in is built.<span class="who"> The owner decides.</span>', shown)
        self.assertIn('id="now/ask/whose-phone-is-it"', shown)  # a question has an address of its own
        self.assertIn('data-copy="About the open question &quot;Whose phone is it?&quot;: my answer is "', shown)
        self.assertEqual(self.data()["questions"], 2)

    def test_question_in_the_older_single_list(self) -> None:
        write(self.root / "plans/backlog.md", "# Backlog\n\n- Make the list faster.\n\n## To ask\n\n- Owner: may a guest order?\n")
        self.assertIn("May a guest order?", self.section("now/ask"))
        self.assertIn("Make the list faster.", self.section("now/later"))
        self.assertNotIn("guest", self.section("now/later"))

    def test_nobody_is_invented_from_the_start_of_a_question(self) -> None:
        for text, who, asked in (("One thing: is it blue?", "", "One thing: is it blue?"), ("See https://example.org/a: is it right?", "", "See https://example.org/a: is it right?"),
                                 ("Is it blue?", "", "Is it blue?"), ("Owner: is it blue?", "Owner", "Is it blue?"),
                                 ("Ms. Adeyemi in compliance (the owner asks), before a ticket is deleted: how long?", "Ms. Adeyemi in compliance (the owner asks)", "How long?")):
            with self.subTest(text):
                found = kb_page.known_people([kb_page.split_question(text)])[0]
                self.assertEqual((found.who, found.text), (who, asked))

    def test_a_replaced_decision_is_not_among_the_standing_ones(self) -> None:
        write(self.root / "docs/decisions/2026-10-01-old-way.md", page("The old way.", "# The old way\n", "status: superseded\nsuperseded_by: 2026-11-02-ledger.md\n"))
        self.assertIn("Ledger", self.section("now/decided"))
        self.assertNotIn("The old way", self.section("now/decided"))
        self.assertRegex(self.text(), r"(?s)Earlier choices</h3>.*?The old way</a>")

    def test_what_has_nothing_to_say_says_so_or_is_left_out(self) -> None:
        for name, said in (("ask", "No question is waiting."), ("work", "Nothing is being worked on."), ("later", "Nothing is waiting to be picked up.")):
            self.assertIn(said, self.section(f"now/{name}"))
        self.assertEqual(self.section("now/mistakes"), "")

    def test_what_changed_comes_from_git_and_from_the_dates_of_rules(self) -> None:
        git(self.root, "init", "-q")
        write(self.root / "plans/to-ask/rain.md", "Owner: what if it rains?\n")
        commit(self.root, "2026-12-10")
        (self.root / "plans/to-ask/rain.md").unlink()
        self.add_rule("## R-rain Rain moves Saturday\n\nRule: Move it to Sunday.\nSource: owner, 2026-12-12\n")
        commit(self.root, "2026-12-12")
        write(self.root / "plans/to-ask/snow.md", "Owner: what if it snows?\n")
        rows = [re.sub(r"<[^>]+>", "|", row) for row in re.findall(r"<li.*?</li>", self.section("now/changed"))]
        self.assertEqual([re.sub(r"\|+", "|", row).strip("|") for row in rows[:4]],
                         ["Not saved yet|New question|Snow", "12 December|Decided|Rain moves Saturday", "12 December|Changed|Rules", "12 December|Question settled|Rain"])
        self.assertIn('<a href="#p/product/rules/R-rain">', rows and self.section("now/changed"))

    def test_each_page_says_when_it_last_changed(self) -> None:
        git(self.root, "init", "-q")
        commit(self.root, "2026-12-10")
        self.add_rule("## R-rain Rain moves Saturday\n\nRule: Move it to Sunday.\n")
        commit(self.root, "2026-12-12")
        write(self.root / "docs/technical/new.md", page("New.", "# New\n"))
        pages = self.data()["pages"]
        self.assertEqual([pages[name].get("c") for name in ("product/rules", "technical/architecture", "technical/new")], ["2026-12-12", "2026-12-10", dt.date.today().isoformat()])

    def test_the_weeks_count_the_pages_that_changed(self) -> None:
        git(self.root, "init", "-q")
        commit(self.root, dt.date.today().isoformat())
        bars = re.findall(r'data-tip="(\d+ pages?)"', self.text())
        pages = len([path for path in (self.root / "docs").rglob("*.md") if path.name != "index.md"])
        self.assertEqual((len(bars), bars[-1]), (kb_page.WEEKS_SHOWN, f"{pages} pages"))

    def test_a_project_without_git_or_pages_still_gets_a_page(self) -> None:
        shutil.rmtree(self.root / "docs")
        shutil.rmtree(self.root / "plans")
        write(self.root / "AGENTS.md", "# Recipe box\n\nWhere the family keeps recipes.\n")
        self.assertIn("<h1>Recipe box</h1>", self.text())
        self.assertIn("Nothing has been written down yet.", self.section("now/decided"))
        self.assertEqual(self.data()["subjects"], [])

    def test_a_plan_can_be_read_whole(self) -> None:
        write(self.root / "plans/launch.md", "# Launch\n\nWorking plan, not current behaviour.\n\nWe open in May.\n\n## Before it goes out\n\nThe owner says yes first.\n")
        self.assertIn('<a href="#p/plans/launch">Launch</a>', self.section("now/work"))
        self.assertIn("The owner says yes first.", self.article("plans/launch"))
        self.assertEqual(self.data()["pages"]["plans/launch"]["z"], ["Under way", "now/work"])

    def test_the_choices_under_a_question_are_shown(self) -> None:
        write(self.root / "plans/to-ask/a.md", "# Who\n\nOwner, before sign-in is built: whose phone\nis it?\n\n- The member's\n- The family's\n")
        self.assertIn("<ul><li>The member&#x27;s</li><li>The family&#x27;s</li></ul>", self.section("now/ask"))

    def test_mistakes_are_told_as_they_were_written(self) -> None:
        for name, text in (("2026-12-01-a", "repeat: wrote rent."), ("2026-12-02-b", "`tools/kb.py` was not run."), ("2026-12-03-c", "Repeat orders were dropped.")):
            write(self.root / f"plans/friction/{name}.md", text + "\n")
        write(self.root / "plans/friction.md", "# Friction\n\n- 2026-11-30 repeat: forgot the test.\n")
        checker = kb.Checker(self.root, ancestors=False)
        found = [(item.date, item.text, item.repeated) for item in kb_page.Reader(checker, checker.run()).mistakes()]
        self.assertEqual(found, [("2026-12-03", "Repeat orders were dropped.", False), ("2026-12-02", "`tools/kb.py` was not run.", False),
                                 ("2026-12-01", "Wrote rent.", True), ("2026-11-30", "Forgot the test.", True)])
        self.assertIn("2 of them had been pointed out before.", self.section("now/mistakes"))

    def test_what_helpers_may_do_keeps_every_line(self) -> None:
        entry = self.root / "AGENTS.md"
        write(entry, entry.read_text(encoding="utf-8") + "\n## Yours to do, and the owner's\n\n- **Do freely**: run tests.\n- **Ask first:** spend.\n- Nobody works on Sunday.\n")
        shown = self.section("now/limits")
        for part in ("<h4>AI helpers do on their own</h4><p>Run tests.</p>", "<h4>AI helpers do only after asking</h4><p>Spend.</p>", "<li>Nobody works on Sunday.</li>"):
            self.assertIn(part, shown)

    def test_a_long_list_folds_the_rest_away(self) -> None:
        for number in range(30):
            write(self.root / f"plans/to-ask/q{number:02}.md", f"Owner: is it number {number}?\n")
        first, _, rest = self.section("now/ask").partition("<details")
        self.assertEqual((first.count("<li"), rest.count("<li")), (kb_page.SHOWN, 30 - kb_page.SHOWN))
        self.assertIn("Show 20 more", rest)


class TheKnowledge(Base):
    def test_everything_a_rule_says_is_shown(self) -> None:
        self.add_rule("## R-late-return Late\n\nRule: These cost nothing:\n- one day\n- a holiday\nSource: owner, 2026-11-20\n\nNot for bicycles.\n\n- Default: 30 days\n- **Why:** people forget\n")
        shown = self.rule("R-late-return").replace("\n", "")
        for part in ("These cost nothing:", "<li>one day</li><li>a holiday</li>", "<p>Not for bicycles.</p>", "<li>Default: 30 days</li>", "<strong>Why:</strong> people forget"):
            self.assertIn(part, shown)

    def test_an_example_in_a_rule_is_kept(self) -> None:
        self.add_rule("## R-exact-settings Settings\n\nRule: Use this exactly.\nExample:\n```\n# R-1 no heading\nStatus: 200\n\nlimit=300\n```\nWhy: it was tested.\n\n```\nlater=1\n```\n")
        shown = self.rule("R-exact-settings")
        self.assertIn("# R-1 no heading\nStatus: 200\n\nlimit=300</code>", shown)
        self.assertIn("later=1</code>", shown)
        self.assertIn("<strong>Why:</strong> it was tested.", shown)

    def test_what_stands_beside_the_rules_is_kept(self) -> None:
        rules = self.root / "docs/product/rules.md"
        write(rules, page("Rules.", "# Rules\n\nAsk before you add one.\n\n## R-1 Money\n\nRule: Never pay.\n\n## Words we use\n\nA loan is a loan.\n"))
        shown = self.article("product/rules")
        for part in ("Ask before you add one.", '<h4 id="p/product/rules/words-we-use">Words we use</h4>', "A loan is a loan.", "<p>Never pay.</p>"):
            self.assertEqual(shown.count(part), 1, part)

    def test_no_page_of_the_knowledge_base_is_forgotten(self) -> None:
        write(self.root / "docs/loose.md", page("Stands alone.", "# Loose page\n"))
        write(self.root / "docs/product/money/index.md", "# Money\n\nAuthority: owner\nBelongs here: money.\n\n- [Rules](rules.md): Rules about money.\n")
        write(self.root / "docs/product/money/rules.md", page("Rules about money.", "## R-pay-back Pay back in a week\n\nRule: Within seven days.\n"))
        write(self.root / "docs/sources/contract.pdf", "x")
        write(self.root / "docs/sources/manifest.json", "{}")
        write(self.root / "docs/legacy/old.md", "# Old page\n")
        shown = self.text()
        for part in ("Loose page", "Pay back in a week", '<a href="../docs/sources/contract.pdf">contract.pdf</a>', "Old page"):
            self.assertIn(part, shown)
        self.assertNotIn(">manifest.json</a>", shown)

    def test_folders_and_their_pages(self) -> None:
        self.add_folder("technical/messages", "Messages")
        self.add_page("technical/messages/late", "Late messages")
        subject = next(one for one in self.data()["subjects"] if one["id"] == "technical")
        self.assertEqual([(folder["id"], folder["t"], folder["a"], folder["pages"]) for folder in subject["folders"]], [("messages", "Messages", "Messages.", ["technical/messages/late"])])
        self.assertIn('<section id="s/technical/messages"', self.text())
        self.assertEqual({key: self.data()["pages"]["technical/messages/late"][key] for key in "sd"}, {"s": "technical", "d": "messages"})

    def test_start_pages_come_first_and_the_rest_by_title(self) -> None:
        for name, title in (("start", "Run it"), ("backups", "Backups"), ("overview", "The whole"), ("apples", "Apples")):
            self.add_page(f"technical/{name}", title)
        pages = next(one for one in self.data()["subjects"] if one["id"] == "technical")["pages"]
        self.assertEqual(pages, ["technical/overview", "technical/start", "technical/apples", "technical/architecture", "technical/backups"])

    def test_the_index_may_say_where_to_start(self) -> None:
        self.add_page("technical/start", "Run it")
        self.assertEqual(self.data()["start"][:2], ["technical/start", "product/acceptance"])  # by its name; then the first page of an area
        index = self.root / "docs/index.md"
        write(index, index.read_text(encoding="utf-8") + "\nStart here: [Run it](technical/start.md), [Rules](product/rules.md), [gone](technical/gone.md)\n")
        self.assertEqual(self.data()["start"], ["technical/start", "product/rules"])

    def test_a_detail_page_stands_under_the_page_that_sends_there(self) -> None:
        page_ = self.add_page("technical/addresses", "Addresses", body="See [every range](references/ranges.md).\n")
        write(page_.parent / "references/ranges.md", page("All of them.", "# Every range\n"))
        data = self.data()
        self.assertEqual(data["pages"]["technical/addresses"]["n"], ["technical/references/ranges"])
        self.assertEqual(data["pages"]["technical/references/ranges"]["up"], "technical/addresses")
        self.assertNotIn("technical/references/ranges", next(one for one in data["subjects"] if one["id"] == "technical")["pages"])

    def test_a_link_counts_from_both_sides_and_a_rule_is_named(self) -> None:
        self.add_page("technical/tills", "Tills", body="Follow R-1. See [the parts](architecture.md#how-money-moves).\n")
        pages = self.data()["pages"]
        self.assertEqual(pages["technical/tills"]["l"], ["product/rules", "technical/architecture"])
        self.assertIn("technical/tills", pages["technical/architecture"]["l"])
        self.assertEqual([(rule[1], rule[2]) for rule in pages["technical/tills"]["r"]], [(1, "product/rules/R-1")])

    def test_when_to_read_a_page_and_what_it_holds(self) -> None:
        for description, holds, when in (("How the parts fit; read before changing a line.", "How the parts fit", "Read before changing a line"),
                                         ("Every range. Use when you add an office.", "Every range", "Use when you add an office"), ("Every range.", "Every range", "")):
            with self.subTest(description):
                self.assertEqual((kb_page.for_people(description).rstrip("."), kb_page.reading_time(description)), (holds, when))

    def test_who_decides(self) -> None:
        index = self.root / "docs/technical/index.md"
        write(index, index.read_text(encoding="utf-8").replace("Belongs here:", "Owner: the platform team\nBelongs here:"))
        write(self.root / "docs/product/index.md", (self.root / "docs/product/index.md").read_text(encoding="utf-8").replace("Belongs here:", "Owner: Ingrid\nBelongs here:"))
        self.assertEqual({one["id"]: one["e"] for one in self.data()["subjects"]},
                         {"product": "Ingrid", "technical": "the code"})
        self.assertIn("Last word: Ingrid. If the work differs from what is written here, the work has to change.", self.text())
        self.assertIn("Last word: the code. If it differs from what is written here, the page has to change.", self.text())

    def test_a_page_that_may_be_out_of_date_says_so(self) -> None:
        self.add_page("technical/prices", "Prices", front="stale_after: 2026-01-01\n")
        self.add_page("technical/fine", "Fine", front="stale_after: 2999-01-01\n")
        pages = self.data()["pages"]
        self.assertEqual((pages["technical/prices"].get("o"), pages["technical/fine"].get("o")), ("It was to be looked at again before now.", None))
        self.assertIn("It was to be looked at again before now.", self.article("technical/prices"))

    def test_another_knowledge_base_and_how_to_reach_it(self) -> None:
        self.add_page("product/other-knowledge-bases", "Other knowledge bases", body=(
            "We copy nothing.\n\n## Engineering wiki\n\nAnswers: how servers are named.\nStart at: https://wiki.example.org/start\nKept by: the platform team.\nTool: `wiki_search`, from the MCP server `engineering-wiki`\n\n"
            "## Door sensors\n\nAnswers: how locks work.\nStart at: `services/doors/docs/index.md`\n"))
        self.add_page("technical/names", "Names", body="The wiki [says how](../product/other-knowledge-bases.md#engineering-wiki).\n")
        shown, data = self.article("product/other-knowledge-bases"), self.data()
        for part in ("We copy nothing.", "ask with the tool <code>wiki_search</code>", "read the same file", "the platform team"):
            self.assertIn(part, shown)
        self.assertEqual([entry["id"] for entry in data["ext"]], ["engineering-wiki", "door-sensors"])
        self.assertEqual((data["pages"]["technical/names"]["x"], data["pages"]["technical/names"]["l"]), (["engineering-wiki"], []))

    def test_headings_are_lifted_once(self) -> None:
        """Lifted twice, the headings inside Limits are as large as Limits itself and lose the space above them."""
        self.assertNotIn(".map(ends)", kb_page.SCRIPT)
        self.assertEqual(2, len(re.findall(r"\bends\(", kb_page.SCRIPT)))  # the overview, and a part on its own

    def test_headings_never_skip_a_level(self) -> None:
        write(self.root / "docs/technical/deep.md", page("Deep.", "# Deep\n\n## One\n\n### Two\n"))
        write(self.root / "plans/launch.md", "# Launch\n\nSoon.\n\n## Then\n")
        for decisions in (True, False):
            with self.subTest(decisions=decisions):
                if not decisions:
                    shutil.rmtree(self.root / "docs/decisions")
                levels = [int(level) for level in re.findall(r"<h([1-6])", self.text().split("<script type=")[0])]
                self.assertEqual([pair for pair in zip(levels, levels[1:]) if pair[1] > pair[0] + 1], [])

    def test_very_long_projects_list_pages_without_their_text(self) -> None:
        with mock.patch.object(kb_page, "TEXT_LIMIT", 10):
            shown = self.text()
        self.assertIn("How the parts fit", shown)
        self.assertNotIn("payload table</a>", shown)
        self.assertIn("The text of this page is not carried along", shown)
        self.assertIn("listed without the text", shown)

    def test_a_page_keeps_its_address(self) -> None:
        """People share links to a page, so its address is its path and nothing else."""
        self.add_page("technical/caf\u00e9-hours", "Caf\u00e9")
        self.assertIn("technical/caf\u00e9-hours", self.data()["pages"])
        self.assertIn('id="p/technical/caf\u00e9-hours"', self.text())


class Pictures(Base):
    PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")

    def test_a_picture_of_the_project_is_carried_along(self) -> None:
        (self.root / "docs/technical/plan.png").write_bytes(self.PNG)
        self.add_page("technical/seen", "Seen", body="![The \"plan\"](plan.png)\n")
        self.assertIn(f'<img src="data:image/png;base64,{base64.b64encode(self.PNG).decode()}" alt="The &quot;plan&quot;">', self.article("technical/seen"))

    def test_every_other_picture_is_only_named(self) -> None:
        (self.root.parent / "private.png").write_bytes(self.PNG)
        (self.root / "docs/technical/large.png").write_bytes(self.PNG)
        for address in ("https://example.org/a.png", "../../../private.png", "missing.png", "architecture.md", "data:image/png;base64,AAAA"):
            with self.subTest(address):
                self.add_page("technical/seen", "Seen", body=f"![The plan]({address})\n")
                self.assertNotIn("<img", self.text())
                self.assertIn("The plan", self.article("technical/seen"))
        with mock.patch.object(kb_page, "PICTURE_LIMIT", 10):
            self.add_page("technical/seen", "Seen", body="![The plan](large.png)\n")
            self.assertNotIn("<img", self.text())

    def test_all_pictures_together_have_a_limit(self) -> None:
        for number in range(3):
            (self.root / f"docs/technical/{number}.png").write_bytes(self.PNG)
        self.add_page("technical/seen", "Seen", body="![a](0.png)\n\n![b](1.png)\n\n![c](2.png)\n")
        with mock.patch.object(kb_page, "PICTURES_LIMIT", 2 * len(self.PNG)):
            self.assertEqual(self.text().count("<img"), 2)


class Drawings(unittest.TestCase):
    def words(self, source: str) -> list[str]:
        return [html.unescape(re.sub(r"<[^>]+>", "", text)) for text in re.findall(r"<text.*?</text>", kb_page.drawing(source), re.S)]

    def test_boxes_arrows_and_what_stands_on_them(self) -> None:
        shown = kb_page.drawing('flowchart LR\n  A[Phone] -->|asks| B(Service)\n  B --> C[("Data")]\n')
        self.assertEqual(shown.count("<rect"), 3)
        for name in ("Phone", "Service", "Data", "asks"):
            self.assertIn(name, " ".join(self.words('flowchart LR\n  A[Phone] -->|asks| B(Service)\n  B --> C[("Data")]\n')))
        self.assertIn("Phone leads to Service (asks)", html.unescape(shown))  # for someone who cannot see it

    def test_a_circle_of_arrows_and_a_long_way_round_can_be_drawn(self) -> None:
        for source, boxes in (("graph TD\nA-->B\nB-->C\nC-->A\n", 3), ("graph LR\nA-->B-->C-->D\nA-->D\n", 4), ("graph LR\nA-->A\nA-->B\n", 2), ("graph LR\nA & B --> C\n", 3)):
            with self.subTest(source):
                self.assertEqual(kb_page.drawing(source).count("<rect"), boxes)

    def test_what_it_cannot_draw_stays_text(self) -> None:
        for source in ("sequenceDiagram\nA->>B: hi\n", "", "flowchart LR\n", "pie\n\"a\": 1\n", "flowchart LR\n" + "".join(f"A{n} --> A{n + 1}\n" for n in range(90))):
            with self.subTest(source[:20]):
                self.assertEqual(kb_page.drawing(source), "")
        shown = kb_page.Markdown(Path("/nowhere"), {}, {}, ["R"]).blocks("```mermaid\nsequenceDiagram\nA->>B: hi\n```\n", Path("/nowhere"))
        self.assertEqual(shown, '<pre tabindex="0" data-lang="mermaid"><code>sequenceDiagram\nA-&gt;&gt;B: hi</code></pre>')

    def test_nothing_in_a_drawing_becomes_markup(self) -> None:
        shown = kb_page.drawing('flowchart LR\n  A["<script>alert(1)</script>"] -->|"<b>x</b>"| B["a & b"]\n')
        self.assertNotIn("<script", shown)
        self.assertNotIn("<b>", shown)
        self.assertNotIn("a & b", shown)

    def test_odd_drawings_end(self) -> None:
        for piece in ("[", "-->", "A-->", "A[", "A[\"", "|", "A-->|", "subgraph x\n", "end\n", "%%", "A-->B;", "&", "A & "):
            for text in ("flowchart LR\n" + piece * 3000, "graph TD\nA" + piece * 50 + "\n"):
                with self.subTest(piece, length=len(text)):
                    start = time.perf_counter()
                    self.assertIsInstance(kb_page.drawing(text), str)
                    self.assertLess(time.perf_counter() - start, 3)


class SafeMarkup(Base):
    BAD = '<script>alert(1)</script><img src=x onerror=alert(1)>'

    def test_nothing_in_the_files_becomes_markup(self) -> None:
        write(self.root / "AGENTS.md", f"# Name {self.BAD}\n\nIntro {self.BAD}\n\n## Red lines\n\n- Never {self.BAD}\n")
        self.add_rule(f"## R-bad Title {self.BAD}\n\nRule: Say {self.BAD}\nSource: {self.BAD}, 2026-11-20\nWhy: {self.BAD}\nUntil: {self.BAD}\n")
        write(self.root / "docs/technical/bad.md", page(f"Shows {self.BAD}.", f"# T {self.BAD}\n\n{self.BAD}\n\n- {self.BAD}\n\n| {self.BAD} | b |\n|---|---|\n| {self.BAD} | `{self.BAD}` |\n\n```\n{self.BAD}\n```\n\n> {self.BAD}\n\n## {self.BAD}\n"))
        write(self.root / "docs/product/other-knowledge-bases.md", page("Others.", f"# Others\n\n## {self.BAD}\n\nAnswers: {self.BAD}\nStart at: {self.BAD}\nTool: `{self.BAD}`\nKept by: {self.BAD}\n"))
        for kind in ("to-ask", "backlog", "friction"):
            write(self.root / f"plans/{kind}/2026-12-01-bad.md", f"Owner, before {self.BAD}: {self.BAD}?\n")
        write(self.root / "plans/job.md", f"# {self.BAD}\n\n{self.BAD}\n")
        shown = self.text()
        self.assertEqual(len(re.findall(r"<script", shown)), 3)  # the page's own two, and its data
        self.assertNotIn("<img", shown)
        self.assertNotIn(" onerror=alert(1)>", shown.split('id="data">')[0])
        self.assertGreater(shown.count("&lt;script&gt;"), 12)
        self.assertNotIn("<", re.search(r'id="data">(.*?)</script>', shown, re.S).group(1))
        self.assertTrue(self.data()["name"].startswith("Name <script>"))  # the script writes it as text

    def test_only_plain_addresses_become_links(self) -> None:
        write(self.root.parent / "outside.md", "Not part of the project.\n")
        write(self.root / "docs/technical/links.md", page("Links.", (
            "[a](javascript:alert(1)) [b](data:text/html,x) [c](<vbscript:x>) [d](https://example.org/?q=\"onmouseover=alert(1)) "
            "[e](../../../outside.md) [f](missing.md) [g](architecture.md) [`h`](architecture.md) <https://example.org/x>\n")))
        self.assertEqual(re.findall(r'href="([^"]*)"', self.article("technical/links")),
                         ["https://example.org/?q=&quot;onmouseover=alert(1)", "#p/technical/architecture", "#p/technical/architecture", "https://example.org/x", "../docs/technical/links.md"])

    def test_every_link_inside_the_page_leads_somewhere_and_no_link_holds_another(self) -> None:
        self.add_rule("## R-two Two\n\nRule: See R-1, [R-1 again](rules.md), `plans/friction.md`, [`plans/`](../../plans/friction.md) and [a page](acceptance.md#not-there).\n")
        self.add_rule("## R-two Defined twice\n\nRule: By mistake.\n")
        self.add_page("technical/twice", "Twice", body="## Same\n\n## Same\n\n[to the second](#same-1) [to none](#nothing) [the folder](../product/)\n")
        shown = self.text()
        ids = [html.unescape(found) for found in re.findall(r' id="([^"]+)"', shown.split("<script type=")[0])]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual({html.unescape(found) for found in re.findall(r'href="#([^"]+)"', shown.split("<script type=")[0])} - set(ids), set())
        self.assertIsNone(re.search(r"<a [^>]*>(?:(?!</a>).)*<a ", shown.split("<script type=")[0], re.S))
        self.assertIn('href="#p/product/acceptance"', self.rule("R-two"))  # the page, when the part is not there

    def test_a_stray_character_in_a_rule_does_not_keep_the_check_waiting(self) -> None:
        self.add_rule("## R-odd-one Odd\x00 name\n\nRule: See R-odd-one, \x000\x00 and `a\x00b`.\n")
        self.assertNotIn("\x00", self.text())

    def test_nothing_from_outside_the_project_is_copied_in(self) -> None:
        private = write(self.root.parent / "private/notes.md", "# Private\n\nNot yours.\n")
        try:
            (self.root / "docs/product/references").symlink_to(private.parent, target_is_directory=True)
            (self.root / "docs/technical/linked.md").symlink_to(private)
            (self.root / "docs/sources").symlink_to(private.parent, target_is_directory=True)
            (private.parent / "plan.png").write_bytes(Pictures.PNG)
            (self.root / "docs/technical/plan.png").symlink_to(private.parent / "plan.png")
        except OSError:
            self.skipTest("this machine does not allow links")
        self.add_page("technical/seen", "Seen", body="![The plan](plan.png)\n")
        shown = self.text()
        self.assertNotIn("Not yours.", shown)
        self.assertNotIn("private/notes.md", shown)
        self.assertNotIn("<img", shown)

    def test_comments_stay_hidden(self) -> None:
        write(self.root / "docs/technical/secret.md", page("Notes.", "Seen.\n\n<!-- not for readers -->\n"))
        write(self.root / "docs/product/other-knowledge-bases.md", page("Others.", "# Others\n\n<!-- not for readers -->\n\n## Wiki\n\nAnswers: all.\n<!-- not for readers -->\n"))
        self.assertNotIn("not for readers", self.text())

    def test_the_page_loads_nothing_and_its_policy_allows_only_its_own_style_and_scripts(self) -> None:
        shown = self.text()
        policy = re.search(r'Content-Security-Policy" content="([^"]+)"', shown).group(1)
        self.assertIn("default-src 'none'", policy)
        for tag, count in (("style", 1), ("script", 2)):
            found = re.findall(rf"<{tag}>(.*?)</{tag}>", shown, re.S)
            self.assertEqual(len(found), count)
            for inner in found:
                self.assertIn("sha256-" + base64.b64encode(hashlib.sha256(inner.encode()).digest()).decode(), policy)
        self.assertEqual(re.findall(r'(?:src|srcset)="|url\(|@import|\bfetch\(|XMLHttpRequest', shown), [])

    def test_the_script_uses_only_icons_that_exist(self) -> None:
        used = set(re.findall(r"\bI\.([a-z]+)", kb_page.SCRIPT)) | set(kb_page.SUBJECT_ICONS)
        self.assertEqual(used - set(kb_page.ICONS), set())


class OnAWebsite(Base):
    def site(self, *args: str, **env: str) -> str:
        """The page as it goes on a website."""
        self.own_scripts()
        clean = {name: value for name, value in GIT.items() if not name.startswith("GITHUB_")}
        done = subprocess.run([sys.executable, str(self.root / "tools/kb_page.py"), "--root", str(self.root), "--site", str(self.root.parent / "site"), *args],
                              capture_output=True, text=True, cwd=self.root, env={**clean, **env})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual([path.name for path in (self.root.parent / "site").iterdir()], ["index.html"])
        return (self.root.parent / "site/index.html").read_text(encoding="utf-8")

    def test_the_page_never_calls_it_a_project(self) -> None:
        """A knowledge base may describe a team, a portfolio or a person."""
        page = self.site(GITHUB_SERVER_URL="https://github.com", GITHUB_REPOSITORY="team/handbook", GITHUB_REF_NAME="main")
        self.assertEqual([], re.findall(r"(?i)\b(?:the|this) project\b[^\n]{0,40}", re.sub(r"(?m)^\s*//.*$|/\*.*?\*/", "", page)))
        self.assertIn("<h2>Where things stand</h2>", page)

    def test_the_menu_of_a_small_screen_lies_over_the_page(self) -> None:
        """The page stays where it is behind the menu, and every way out of the menu lets go of it again."""
        small = re.search(r"@media\(max-width:56rem\)\{(.*?)\n@media", kb_page.STYLE, re.S).group(1)
        self.assertIn("position:fixed;top:0;right:0", small)
        self.assertNotIn(".d.open>main{display:none}", small)
        script = kb_page.SCRIPT
        for way in ("at = read(route); slide(false)", "matches('.d.open')) { slide(false)", "slide(hit.matches('.menu'))", "!event.target.value) slide(false)", "'change', function () { slide(false)"):
            self.assertIn(way, script)

    def address(self, shown: str) -> str:
        return re.search(r'<p class="file">File: (?:<a href="([^"]*)")?', shown).group(1) or ""

    def test_files_are_opened_in_the_repository(self) -> None:
        shown = self.site(GITHUB_SERVER_URL="https://github.example.com", GITHUB_REPOSITORY="team/project", GITHUB_REF_NAME="main")
        self.assertRegex(self.address(shown), r"^https://github\.example\.com/team/project/blob/main/docs/product/\w+\.md$")
        self.assertNotIn('href="../', shown)

    def test_the_address_comes_from_git_without_any_secret_in_it(self) -> None:
        git(self.root, "init", "-q", "-b", "main")
        commit(self.root, "2026-12-10")
        git(self.root, "remote", "add", "origin", "x")
        host = "github.com"
        enterprise = "github.example.com"
        for remote, start in ((f"https://someone:SECRET@{host}/team/project.git", "https://github.com/team/project/blob/main/docs/"), (f"git@{host}:team/project.git", "https://github.com/team/project/blob/main/docs/"),
                              (f"ssh://git@{enterprise}:22/team/project", "https://github.example.com/team/project/blob/main/docs/"), ("/tmp/someone/project.git", ""), ("https://files.example.org/x", "")):
            with self.subTest(remote):
                git(self.root, "remote", "set-url", "origin", remote)
                shown = self.site()
                self.assertTrue(self.address(shown).startswith(start) if start else not self.address(shown), self.address(shown))
                self.assertNotIn("SECRET", shown)
                self.assertNotIn("someone", shown)

    def test_nothing_about_this_machine_goes_along(self) -> None:
        shown = self.site()
        self.assertNotIn(str(self.root), shown)
        self.assertNotIn(self.root.parent.name, shown)

    def test_a_page_someone_else_made_is_left_alone(self) -> None:
        self.own_scripts()
        theirs = write(self.root.parent / "site/index.html", "<h1>Mine</h1>")
        done = subprocess.run([sys.executable, str(self.root / "tools/kb_page.py"), "--root", str(self.root), "--site", str(theirs.parent)], capture_output=True, text=True, cwd=self.root)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("site/index.html was not made by this script", done.stdout + done.stderr)
        self.assertEqual(theirs.read_text(encoding="utf-8"), "<h1>Mine</h1>")

    def refused(self) -> str:
        self.own_scripts()
        out = self.root.parent / "site-refused"
        done = subprocess.run([sys.executable, str(self.root / "tools/kb_page.py"), "--root", str(self.root), "--site", str(out)], capture_output=True, text=True, cwd=self.root)
        self.assertEqual((done.returncode, out.exists()), (1, False), done.stdout + done.stderr)
        return done.stdout

    def test_a_key_in_any_file_keeps_the_page_off_the_website(self) -> None:
        key = "AKIA" + "Q7" * 8
        write(self.root / "docs/legacy/old.md", f"Use {key}.\n")
        said = self.refused()
        self.assertIn("docs/legacy/old.md holds what looks like an AWS access key", said)
        self.assertNotIn(key, said)

    def test_an_unfinished_merge_keeps_it_off_too(self) -> None:
        entry = self.root / "AGENTS.md"
        write(entry, entry.read_text(encoding="utf-8") + "\n<<<<<<< HEAD\nOne.\n=======\nTwo.\n>>>>>>> branch\n")
        self.assertIn("AGENTS.md still holds both versions", self.refused())

    def test_it_says_which_pages_git_does_not_have(self) -> None:
        self.own_scripts()
        git(self.root, "init", "-q", "-b", "main")
        write(self.root / ".gitignore", "docs/technical/mine.md\n")
        commit(self.root, "2026-12-10")
        write(self.root / "docs/technical/mine.md", page("Mine."))
        done = subprocess.run([sys.executable, str(self.root / "tools/kb_page.py"), "--root", str(self.root), "--site", str(self.root.parent / "site-loose")], capture_output=True, text=True, cwd=self.root)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("though git does not have them: docs/technical/mine.md", done.stdout)

    def test_the_way_to_the_repository_stands_on_a_website_only(self) -> None:
        git(self.root, "init", "-q", "-b", "main")
        commit(self.root, "2026-12-10")
        git(self.root, "remote", "add", "origin", "https://github.com/team/project.git")
        self.assertIn('<a href="https://github.com/team/project" rel="noopener">The repository of this knowledge base</a>', self.site())
        self.assertNotIn("The repository of this knowledge base", self.text())

    def test_a_link_out_of_the_project_is_not_followed(self) -> None:
        theirs = write(self.root.parent / "theirs.md", "Working plan, not current behaviour.\n\nTop secret words.\n")
        for name in ("plans/theirs.md", "plans/to-ask/theirs.md", "plans/backlog/theirs.md", "plans/friction/theirs.md", "docs/technical/theirs.md"):
            place = self.root / name
            place.parent.mkdir(parents=True, exist_ok=True)
            try:
                place.symlink_to(theirs)
            except OSError:
                self.skipTest("this machine does not let a test make links")
        self.assertNotIn("Top secret words", self.text())


class WhatHappenedToTheRules(Base):
    RULES = "## R-1 Refunds\n\nRule: Never issue a refund in code; open a plan and stop for the owner.\nRed line: yes\nSource: owner, 2026-11-02.\n"
    FREEZE = "\n## R-december-freeze Nothing changes in December\n\nRule: Nothing changes in December.\nSource: owner, 2026-11-03.\n"

    def setUp(self) -> None:
        super().setUp()
        self.rules = self.root / "docs/product/rules.md"
        write(self.rules, page("Rules.", self.RULES + self.FREEZE))
        git(self.root, "init", "-q", "-b", "main")
        commit(self.root, "2026-12-10")

    def changed(self) -> str:
        return html.unescape(re.sub(r"<[^>]+>", " ", self.section("now/changed")))

    def test_a_rule_that_was_taken_out_is_named(self) -> None:
        self.assertNotIn("taken out", self.changed())
        write(self.rules, page("Rules.", self.RULES))
        self.assertRegex(self.changed(), r"Not saved yet\s+Rule taken out\s+Nothing changes in December \(R-december-freeze\)")
        commit(self.root, "2026-12-12")
        self.assertRegex(self.changed(), r"12 December\s+Rule taken out\s+Nothing changes in December \(R-december-freeze\)")

    def test_a_red_line_with_an_exception_added_is_named(self) -> None:
        write(self.rules, page("Rules.", self.RULES.replace("for the owner.\nRed", "for the owner, unless it is urgent.\nRed") + self.FREEZE))
        commit(self.root, "2026-12-12")
        self.assertRegex(self.changed(), r"Red line reworded\s+Refunds")
        self.assertNotIn("Rule reworded", self.changed())

    def test_a_rule_that_only_moved_or_got_an_example_is_not(self) -> None:
        write(self.rules, page("Rules.", self.RULES + "Example: a double charge.\n"))
        write(self.root / "docs/product/rules-december.md", page("Rules for December.", self.FREEZE))
        commit(self.root, "2026-12-12")
        self.assertNotIn("taken out", self.changed())
        self.assertNotIn("reworded", self.changed())

    def test_a_rule_whose_last_day_is_over(self) -> None:
        write(self.rules, page("Rules.", self.RULES + self.FREEZE + "Until: 2026-01-31.\n"))
        shown = self.text()
        self.assertIn("It held until 31 January", shown)
        self.assertNotIn("For now, until", shown)


class ReplacedDecisions(Base):
    def test_it_says_so_wherever_it_stands(self) -> None:
        write(self.root / "docs/decisions/2026-11-02-ledger.md", page("Why the ledger is double-entry.", "# The ledger\n", extra="status: superseded\nsuperseded_by: 2026-12-02-bank.md\n"))
        write(self.root / "docs/decisions/2026-12-02-bank.md", page("Why the bank keeps it.", "# The bank\n", extra="status: accepted\n"))
        self.assertIn("It was replaced by a later one.", self.article("decisions/2026-11-02-ledger"))
        data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', self.text(), re.S).group(1))["pages"]
        self.assertEqual(data["decisions/2026-11-02-ledger"]["v"], ["The bank", "decisions/2026-12-02-bank"])
        self.assertEqual(data["decisions/2026-11-02-ledger"]["z"], ["Earlier choices", "more"])
        self.assertNotIn("v", data["decisions/2026-12-02-bank"])
        self.assertIn("The ledger (replaced since)", self.section("now/changed"))

class WordsToSearchFor(Base):
    def test_words_the_page_does_not_use_go_along_for_the_search_only(self) -> None:
        for also in ("also: refund went wrong, <b>money</b> back", "also:\n  - refund went wrong\n  - <b>money</b> back"):
            with self.subTest(also):
                write(self.root / "docs/technical/pay.md", page("How refunds run.", "# Refunds\n", extra=also + "\n"))
                shown = self.text()
                data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', shown, re.S).group(1))["pages"]
                self.assertEqual(data["technical/pay"]["a"], "refund went wrong, <b>money</b> back")
                self.assertNotIn("a", data["technical/architecture"])
                self.assertNotIn("refund went wrong", self.article("technical/pay"))
                self.assertNotIn("<b>money", shown)



class Markdown(unittest.TestCase):
    def render(self, text: str) -> str:
        root = Path("/nowhere")
        return kb_page.Markdown(root, {}, {}, ["R"]).blocks(text, root).replace("\n", "")

    def test_blocks(self) -> None:
        for text, shown in (
                ("# Title\n\nOne\ntwo.\n", "<p>One two.</p>"),
                ("- a\n  more\n- b\n  - c\n\n  text\n", "<ul><li>a more</li><li>b<ul><li>c</li></ul><p>text</p></li></ul>"),
                ("3. a\n4. b\n", '<ol start="3"><li>a</li><li>b</li></ol>'),
                ("- [x] a\n- [ ] b\n", "<ul><li>Done: a</li><li>Open: b</li></ul>"),
                ("a\n\n- b\n\nc\n", "<p>a</p><ul><li>b</li></ul><p>c</p>"),
                ("## A\n\n#### B\n", "<h4>A</h4><h6>B</h6>"),
                ("**a** *b* `*c*` snake_case_name 2 * 3 * 4\n", "<p><strong>a</strong> <em>b</em> <code>*c*</code> snake_case_name 2 * 3 * 4</p>"),
                ("## C# and F# ##\n", "<h4>C# and F#</h4>"),
                ("```\n# not a heading\n", '<pre tabindex="0"><code># not a heading</code></pre>'),
                ("```sh\nmake run\n```\n", '<pre tabindex="0" data-lang="sh"><code>make run</code></pre>'),
                ("Name: a\nOther: b\n", "<p>Name: a<br>Other: b</p>"),
                ("| a | b \\| c |\n|---|:-:|\n| d | e |\n", '<div class="wide-table" tabindex="0"><table><thead><tr><th scope="col">a</th><th scope="col">b | c</th></tr></thead><tbody><tr><td>d</td><td>e</td></tr></tbody></table></div>'),
        ):
            with self.subTest(text):
                self.assertEqual(self.render(text), shown)

    def test_code_and_pictures_inside_a_link(self) -> None:
        self.assertEqual(self.render("[the `a_b` file](https://example.org/a_(b)) and [![plan](p.png)](https://example.org)\n"),
                         '<p><a href="https://example.org/a_(b)">the <code>a_b</code> file</a> and <a href="https://example.org">plan</a></p>')

    def test_no_text_keeps_the_check_waiting(self) -> None:
        for piece in ("[", "](", "`", "`a ``b ", "**a ", "*a ", "_a", "~~a ", "https://", "<https://", "- ", "> ", "|", "|-", "#", "!["):
            for text in (piece * 40_000, piece * 4_900, f"## a{piece}{' ' * 40_000}b", "\n".join(piece * 60 for _ in range(400))):
                with self.subTest(piece, length=len(text)):
                    start = time.perf_counter()
                    self.render(text)
                    self.assertLess(time.perf_counter() - start, 3)
        self.assertIn("end", self.render("\n".join("  " * depth + "- a" for depth in range(400)) + "\n" + "  " * 400 + "- end\n"))

    def test_odd_text_ends(self) -> None:
        for text in ("", "-", "- \n-\n", "|", "|\n|-|", ">", "> > >", "```", "[", "[]()", "**", "`", "#", "1.", "\x00 0 \x000\x00", "- a\n\n\n\n", "* * *\n- - -", "\t- a\n- b"):
            with self.subTest(text):
                self.assertIsInstance(self.render(text), str)


class OlderPython(unittest.TestCase):
    @unittest.skipUnless(hasattr(tokenize, "FSTRING_START") or hasattr(token, "FSTRING_START"), "only a newer Python can tell")
    def test_no_f_string_needs_python_3_12(self) -> None:
        """Before 3.12 the braces of an f-string may hold no backslash and not the quote around it."""
        for script in ("kb.py", "kb_page.py", "compare.py"):
            quotes: list[str] = []
            for tok in tokenize.generate_tokens(io.StringIO((HERE / script).read_text(encoding="utf-8")).readline):
                if tok.type == token.FSTRING_END:
                    quotes.pop()
                elif quotes and tok.type in (token.STRING, token.FSTRING_START):
                    self.assertNotIn("\\", tok.string, f"{script}:{tok.start[0]}")
                    self.assertNotIn(tok.string.lstrip("rRfFbBuU")[0], [quote for quote in quotes if len(quote) == 1], f"{script}:{tok.start[0]}")
                if tok.type == token.FSTRING_START:
                    quotes.append(tok.string.lstrip("rRfFbB"))
            compile((HERE / script).read_text(encoding="utf-8"), script, "exec", flags=ast.PyCF_ONLY_AST, _feature_version=8)


class Writing(Base):
    def test_the_check_makes_the_page_and_git_does_not_see_it(self) -> None:
        self.own_scripts()
        git(self.root, "init", "-q")
        commit(self.root, "2026-12-10")
        done = self.check()
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("Page for people: kb-overview/index.html", done.stdout)
        self.assertIn("<h1>Project</h1>", (self.root / "kb-overview/index.html").read_text(encoding="utf-8"))
        self.assertEqual(git(self.root, "status", "--porcelain"), "")
        self.assertFalse((self.root / "tools/__pycache__").exists())
        self.assertEqual(sorted(path.name for path in (self.root / "kb-overview").iterdir()), [".gitignore", "index.html"])

    def test_the_page_follows_the_files(self) -> None:
        self.own_scripts()
        self.check()
        write(self.root / "plans/to-ask/new.md", "Owner: is it blue?\n")
        self.check("--hook")
        self.assertIn("Is it blue?", (self.root / "kb-overview/index.html").read_text(encoding="utf-8"))

    def test_the_hook_says_nothing_about_it(self) -> None:
        self.own_scripts()
        self.assertNotIn("Page for people", self.check("--hook").stdout)
        self.assertTrue((self.root / "kb-overview/index.html").is_file())

    def test_no_page_without_the_script_and_none_from_the_skills_own_copy(self) -> None:
        self.check(script=HERE / "kb.py")
        self.assertFalse((self.root / "kb-overview").exists())
        shutil.copy(HERE / "kb.py", self.root / "tools/kb.py")
        self.assertNotIn("Page for people", self.check().stdout)
        self.assertFalse((self.root / "kb-overview").exists())

    def test_what_someone_else_put_there_is_left_alone(self) -> None:
        self.own_scripts()
        theirs = write(self.root / "kb-overview/index.html", "<h1>Mine</h1>")
        done = self.check()
        self.assertEqual((done.returncode, theirs.read_text(encoding="utf-8")), (0, "<h1>Mine</h1>"))
        self.assertIn("was not made by this script", done.stdout)
        self.assertEqual([path.name for path in theirs.parent.iterdir()], ["index.html"])

    def test_a_file_that_appears_while_the_page_is_made_is_left_alone(self) -> None:
        theirs = self.root / "kb-overview/index.html"
        checker = kb.Checker(self.root, ancestors=False)
        report = checker.run()
        with mock.patch.object(kb_page, "page_text", side_effect=lambda *_: write(theirs, "<h1>Mine</h1>") and "ours"):
            with self.assertRaises(kb_page.NotOurs):
                kb_page.make(checker, report)
        self.assertEqual(theirs.read_text(encoding="utf-8"), "<h1>Mine</h1>")
        self.assertEqual([path.name for path in theirs.parent.iterdir()], ["index.html"])

    def test_no_page_where_git_would_see_it(self) -> None:
        self.own_scripts()
        for lines in ("", "# *\n", "*\n!index.html\n"):
            with self.subTest(lines):
                write(self.root / "kb-overview/.gitignore", lines)
                self.assertIn("git would see the page", self.check().stdout)
                self.assertFalse((self.root / "kb-overview/index.html").exists())

    def test_what_the_page_meets_does_not_count_in_the_check(self) -> None:
        checker = kb.Checker(self.root, ancestors=False)
        report = checker.run()
        before = list(report.warnings)
        script = write(self.root / "tools/kb_page.py", "")
        with mock.patch.object(kb_page, "make", side_effect=lambda checker, _: checker.rep.warn("a folder", "could not be read") or script), \
                mock.patch.object(kb, "__file__", str(self.root / "tools/kb.py")):
            self.assertIn("Page for people", kb.make_page(checker, report))
        self.assertEqual(report.warnings, before)

    def test_a_link_that_leads_nowhere_is_left_alone(self) -> None:
        self.own_scripts()
        (self.root / "kb-overview").mkdir()
        try:
            (self.root / "kb-overview/index.html").symlink_to("nowhere.html")
        except OSError:
            self.skipTest("this machine does not allow links")
        self.assertIn("left alone", self.check().stdout)
        self.assertTrue((self.root / "kb-overview/index.html").is_symlink())

    def test_the_check_may_have_another_name(self) -> None:
        shutil.copy(HERE / "kb.py", self.root / "tools/notes_check.py")
        shutil.copy(HERE / "kb_page.py", self.root / "tools/kb_page.py")
        write(self.root / "tools/kb.py", "raise SystemExit('another program')\n")
        done = self.check(script=self.root / "tools/notes_check.py")
        self.assertIn("Page for people: kb-overview/index.html", done.stdout)

    def test_a_terminal_that_knows_few_letters(self) -> None:
        moved = self.root.rename(self.root.parent / "caf\u00e9")
        self.root = moved
        self.own_scripts()
        (self.root / "kb-overview/index.html").mkdir(parents=True)
        with mock.patch.dict(os.environ, {"PYTHONIOENCODING": "ascii"}):
            done = self.check()
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_a_moment_in_which_the_page_is_held_open_is_waited_out(self) -> None:
        with mock.patch.object(kb_page.os, "replace", side_effect=[PermissionError, PermissionError, None]) as replace:
            kb_page.put_in_place("draft", Path("page"))
        self.assertEqual(replace.call_count, 3)

    def test_a_link_to_another_place_is_not_followed(self) -> None:
        self.own_scripts()
        other = self.root.parent / "other"
        other.mkdir()
        try:
            (self.root / "kb-overview").symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("this machine does not allow links")
        self.check()
        self.assertEqual(list(other.iterdir()), [])

    def test_a_fault_in_the_page_never_touches_the_check(self) -> None:
        self.own_scripts()
        write(self.root / "tools/kb_page.py", "raise RuntimeError('broken')\n")
        done = self.check()
        self.assertEqual(done.returncode, 0)
        self.assertIn("0 error(s)", done.stdout)
        self.assertIn("could not be made (RuntimeError: broken)", done.stdout)
        self.assertEqual(self.check("--hook").returncode, 0)

    def test_errors_in_the_notes_are_told_on_the_page_and_still_fail_the_check(self) -> None:
        self.own_scripts()
        write(self.root / "docs/technical/lost.md", page("Not listed anywhere."))
        done = self.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("The check found 1 mistake in how these notes are kept.", (self.root / "kb-overview/index.html").read_text(encoding="utf-8"))

    def test_a_retired_project_gets_no_page(self) -> None:
        self.own_scripts()
        write(self.root / "AGENTS.md", "# Retired\n\nReplaced by another project on 2026-12-01.\n")
        self.assertIn("error(s)", self.check().stdout)
        self.assertFalse((self.root / "kb-overview").exists())


if __name__ == "__main__":
    unittest.main()
