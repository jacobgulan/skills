"""Tests for compare.py. Run: python3 -m unittest test_compare"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import compare


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class Compare(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.source = self.tmp / "src"
        write(self.source / "alpha" / "SKILL.md", "alpha\n")
        write(self.source / "knowledge-base-builder" / "SKILL.md", "kb\n")
        write(self.source / "knowledge-base-builder" / "scripts" / "kb.py", '__version__ = "1.3.0"\n')
        self.tool = self.tmp / "tool" / "skills"
        shutil.copytree(self.source, self.tool)
        self.project = self.tmp / "project"
        shutil.copy(self.source / "knowledge-base-builder" / "scripts" / "kb.py", write(self.project / "tools" / "kb.py", ""))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_it(self, *argv: str) -> tuple[int, str]:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = compare.main(["--source", str(self.source), *argv])
        return code, out.getvalue()

    def test_matching_copies_pass(self):
        write(self.tool / "alpha" / "__pycache__" / "x.pyc", "junk")
        (self.tool / "alpha" / "SKILL.md").write_bytes(b"alpha\r\n")  # line endings only
        code, out = self.run_it("--copies", str(self.tool), "--projects", str(self.project))
        self.assertEqual(code, 0, out)
        self.assertIn("Every copy matches", out)
        self.assertIn("same (1.3.0)", out)

    def test_changed_missing_and_extra_files_are_named(self):
        write(self.tool / "alpha" / "SKILL.md", "alpha, edited\n")
        write(self.tool / "alpha" / "extra.md", "x\n")
        shutil.rmtree(self.tool / "knowledge-base-builder")
        code, out = self.run_it("--copies", str(self.tool))
        self.assertEqual(code, 1)
        self.assertIn("alpha: DIFFERS", out)
        self.assertIn("changed: SKILL.md", out)
        self.assertIn("only in the copy: extra.md", out)
        self.assertIn("knowledge-base-builder: MISSING", out)

    def test_project_script_reports_its_version(self):
        write(self.project / "tools" / "kb.py", '__version__ = "1.1.0"\n')
        code, out = self.run_it("--projects", str(self.project))
        self.assertEqual(code, 1)
        self.assertIn("version 1.1.0; the source is 1.3.0", out)
        write(self.project / "tools" / "kb.py", '__version__ = "1.3.0"\n# local edit\n')
        self.assertIn("but edited", self.run_it("--projects", str(self.project))[1])

    def test_a_projects_page_script_is_compared_when_it_has_one(self):
        master = self.source / "knowledge-base-builder" / "scripts" / "kb_page.py"
        self.assertNotIn("kb_page.py", self.run_it("--projects", str(self.project))[1])  # a source from before the page
        write(master, '__version__ = "1.1.0"\n')
        code, out = self.run_it("--projects", str(self.project))
        self.assertEqual(code, 0)
        self.assertIn("kb_page.py: not there", out)
        copy = write(self.project / "tools" / "kb_page.py", '__version__ = "1.0.0"\n')
        code, out = self.run_it("--projects", str(self.project))
        self.assertEqual(code, 1)
        self.assertIn("kb_page.py: DIFFERS (version 1.0.0; the source is 1.1.0)", out)
        write(copy, '__version__ = "1.1.0"\n')
        code, out = self.run_it("--projects", str(self.project))
        self.assertEqual((code, "kb_page.py" in out), (0, False))

    def test_folders_can_be_listed_in_a_file_and_nothing_is_written(self):
        write(self.source / "copies.json", json.dumps({"copies": [str(self.tool)], "projects": [str(self.project)]}))
        shutil.copy(self.source / "copies.json", self.tool / "copies.json")
        before = sorted(p.as_posix() for p in self.tmp.rglob("*"))
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(before, sorted(p.as_posix() for p in self.tmp.rglob("*")))

    def test_nothing_to_compare_is_an_error(self):
        self.assertEqual(self.run_it()[0], 2)

    def test_a_source_that_holds_no_skill_is_an_error_not_a_match(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = compare.main(["--source", str(self.source / "alpha"), "--copies", str(self.tool)])
        self.assertEqual(code, 2)
        self.assertNotIn("Every copy matches", out.getvalue())

    def test_a_malformed_list_file_is_refused(self):
        for bad in ('{"copies": null}', '{"copies": "~/x"}', '[]', '{"copies": [1]}', 'not json'):
            with self.subTest(bad=bad):
                write(self.source / "copies.json", bad)
                code, out = self.run_it()
                self.assertEqual(code, 2)
                self.assertIn("must be", out)
        self.assertEqual(self.run_it("--copies", str(self.tool))[0], 0)  # the command line does not need the file

    def test_a_link_is_not_a_copy(self):
        shutil.rmtree(self.tool / "alpha")
        (self.tool / "alpha").symlink_to(self.source / "alpha")
        code, out = self.run_it("--copies", str(self.tool))
        self.assertEqual(code, 1)
        self.assertIn("alpha: A LINK", out)

    def test_an_unreadable_file_is_reported_not_fatal(self):
        locked = self.tool / "alpha" / "SKILL.md"
        locked.chmod(0)
        try:
            if os.access(locked, os.R_OK):
                self.skipTest("running as a user that can read anything")
            code, out = self.run_it("--copies", str(self.tool))
            self.assertEqual(code, 1)
            self.assertIn("could not be read: SKILL.md", out)
        finally:
            locked.chmod(0o644)

    def test_each_project_shows_what_the_check_says(self):
        fake = '__version__ = "1.3.0"\nprint("WARNINGS")\nprint("  docs/log: the last recorded acceptance run was 2020-01-01")\nprint()\nprint("2 error(s), 1 warning(s). kb.py 1.3.0")\n'
        write(self.source / "knowledge-base-builder" / "scripts" / "kb.py", fake)
        write(self.project / "tools" / "kb.py", fake)
        code, out = self.run_it("--projects", str(self.project))
        self.assertEqual(code, 0, out)  # the check's findings are for reading; only copies decide the status
        self.assertIn("check, by the source's script: 2 error(s), 1 warning(s)", out)
        self.assertIn("the last recorded acceptance run was 2020-01-01", out)

    def test_a_linked_file_or_script_is_not_a_copy(self):
        (self.tool / "alpha" / "SKILL.md").unlink()
        (self.tool / "alpha" / "SKILL.md").symlink_to(self.source / "alpha" / "SKILL.md")
        (self.project / "tools" / "kb.py").unlink()
        (self.project / "tools" / "kb.py").symlink_to(self.source / "knowledge-base-builder" / "scripts" / "kb.py")
        code, out = self.run_it("--copies", str(self.tool), "--projects", str(self.project))
        self.assertEqual(code, 1)
        self.assertIn("a link, not a copy: SKILL.md", out)
        self.assertIn("tools/kb.py is A LINK", out)


if __name__ == "__main__":
    unittest.main()
