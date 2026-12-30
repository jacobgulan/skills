"""Offline tests that use synthetic skills in temporary folders."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
CORE = ["frontend-design-orchestrator", "impeccable", "design-review", "ui-ux-scorecard"]
FULL = CORE + [
    "design-brief", "design-flow", "design-tokens", "information-architecture", "brief-to-tasks",
    "designer-frontend-design", "grill-me", "grilling", "ui-ux-pro-max",
]
PRACTICE = ["context-discipline", "knowledge-base-builder", "arjancodes-python"]
DELEGATION = ["smart-delegate-dynamic"]
ALL = FULL + PRACTICE + DELEGATION
POSIX = os.name == "posix"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def snapshot(folder):
    """Capture every path with its type, mode, time and content."""
    result = {}
    for path in sorted(folder.rglob("*")):
        info = path.lstat()
        if path.is_symlink():
            content = os.readlink(path)
        else:
            content = path.read_bytes() if path.is_file() else None
        when = None if content is None else info.st_mtime_ns
        result[path.relative_to(folder).as_posix()] = (info.st_mode, when, content)
    return result


def contents(folder):
    return {name: entry[2] for name, entry in snapshot(folder).items() if entry[2] is not None}


class ReleaseCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.release = self.base / "release"
        self.home = self.base / "home"
        self.home.mkdir()
        self.root = self.home / ".claude" / "skills"
        self.backups = self.home / ".claude" / ".frontend-skills-backups"
        for item in ("install.py", "tools/build.py"):
            write(self.release / item, (REPO / item).read_bytes())
        for name in ALL:
            write(self.release / "skills" / name / "SKILL.md", f"# {name}\n".encode())
        scripts = self.release / "skills" / "impeccable" / "scripts"
        write(scripts / "impeccable", b"#!/bin/sh\nexit 99\n")
        write(scripts / "impeccable.cmd", b"@echo off\r\nexit /b 99\r\n")
        (scripts / "impeccable").chmod(0o644)
        self.assertEqual(self.build()[0], 0)

        spec = importlib.util.spec_from_file_location("installer", self.release / "install.py")
        self.installer = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "dont_write_bytecode", True):
            spec.loader.exec_module(self.installer)
        environment = {"HOME": str(self.home), "USERPROFILE": str(self.home)}
        patcher = mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(self, *args):
        done = subprocess.run(
            [sys.executable, str(self.release / "tools" / "build.py"), *args],
            capture_output=True, text=True,
        )
        return done.returncode, done.stdout + done.stderr

    def run_install(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            try:
                code = self.installer.main([str(arg) for arg in args])
            except SystemExit as error:
                code = error.code
        return code, output.getvalue()

    def claude(self, *args):
        return self.run_install("--host", "claude", *args)

    def source(self, names):
        return {
            f"{name}/{path}": data
            for name in names
            for path, data in contents(self.release / "skills" / name).items()
        }

    def link(self, path, target):
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.symlink_to(target, target_is_directory=target.is_dir())
        except OSError as error:
            self.skipTest(f"symlinks are not available, {error}")


class InstallTests(ReleaseCase):
    def test_collections_do_not_pull_in_frontend(self):
        for label, names in (("practice", PRACTICE), ("delegation", DELEGATION), ("everything", ALL)):
            dest = self.base / label / "skills"
            self.assertEqual(self.run_install("--dest", dest, "--bundle", label)[0], 0)
            self.assertEqual(contents(dest), self.source(names))
            self.assertEqual(self.run_install("--dest", dest, "--bundle", label, "--check")[0], 0)
        self.assertEqual(self.claude("--only", "context-discipline", "arjancodes-python")[0], 0)
        self.assertEqual(contents(self.root), self.source(["context-discipline", "arjancodes-python"]))

    def test_choice_preview_cancel_and_confirm(self):
        self.assertEqual(self.run_install("--list")[0], 0)
        with mock.patch("builtins.input", side_effect=["all", "1", "n"]):
            self.assertEqual(self.run_install("--pick")[0], 0)
        self.assertEqual(snapshot(self.home), {})
        with mock.patch("builtins.input", side_effect=["all", "1", "yes"]):
            self.assertEqual(self.run_install("--pick")[0], 0)
        for folder in (".agents", ".claude"):
            self.assertEqual(contents(self.home / folder / "skills"), self.source(CORE))
        self.assertEqual(self.run_install("--host", "all", "--bundle", "core", "--check")[0], 0)

    def test_select_dependencies_and_unknown(self):
        self.assertEqual(self.claude("--only", "unknown")[0], 1)
        self.assertEqual(snapshot(self.home), {})
        self.assertEqual(self.claude("--only", "grill-me", "design-tokens")[0], 0)
        self.assertEqual(contents(self.root), self.source(["grill-me", "grilling", "design-tokens"]))
        self.assertEqual(self.claude("--only", "design-flow")[0], 0)
        self.assertEqual(contents(self.root), self.source([n for n in FULL if n not in
                         ("designer-frontend-design", "ui-ux-pro-max")]))

    def test_all_preflights_both_before_writing(self):
        write(self.root / "design-review/SKILL.md", b"mine")
        before = snapshot(self.home)
        self.assertEqual(self.run_install("--host", "all")[0], 1)
        self.assertEqual(before, snapshot(self.home))

    def test_interview_collision_and_routing(self):
        skills = self.release / "skills"
        write(skills / "grill-me/SKILL.md", b"---\nname: grill-me\n---\nBased on grill-me")
        for name in ("frontend-design-orchestrator", "design-flow"):
            write(skills / name / "SKILL.md", b"Use grill-me/SKILL.md")
        self.assertEqual(self.build()[0], 0)
        shared = self.home / ".agents/skills"
        args = ("--host", "all")
        self.assertEqual(self.run_install(*args)[0], 0)
        self.assertEqual((shared / "design-interview/SKILL.md").read_bytes(),
                         b"---\nname: design-interview\n---\nBased on grill-me")
        self.assertFalse((shared / "grill-me").exists())
        self.assertEqual(contents(self.root), self.source(FULL))
        for name in ("frontend-design-orchestrator", "design-flow"):
            self.assertEqual((shared / name / "SKILL.md").read_bytes(), b"Use design-interview/SKILL.md")
        self.assertEqual(self.run_install(*args, "--check")[0], 0)
        write(shared / "design-interview/SKILL.md", b"mine")
        self.assertEqual(self.run_install(*args, "--check")[0], 1)
        self.assertEqual(self.run_install(*args, "--update")[0], 0)
        self.assertEqual(self.run_install(*args, "--check")[0], 0)
        write(shared / "grill-me/SKILL.md", b"legacy")
        before = snapshot(self.home)
        self.assertEqual(self.run_install(*args, "--update")[0], 1)
        self.assertEqual(snapshot(self.home), before)

    def test_shadow_warning(self):
        write(self.home / ".gemini/config/skills/grilling/SKILL.md", b"custom")
        code, output = self.run_install("--host", "all", "--only", "grilling", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("may affect discovery: grilling", output)

    def test_each_route_writes_only_the_selected_bundle_to_its_root(self):
        project = self.base / "project"
        exact = self.base / "exact"
        routes = [
            (["--host", "codex"], self.home, ".agents/skills"),
            (["--host", "claude"], self.home, ".claude/skills"),
            (["--host", "antigravity"], self.home, ".gemini/config/skills"),
            (["--host", "antigravity-cli"], self.home, ".gemini/antigravity-cli/skills"),
            (["--host", "codex", "--project", project], project, ".agents/skills"),
            (["--host", "claude", "--project", project], project, ".claude/skills"),
            (["--host", "antigravity", "--project", project], project, ".agents/skills"),
            (["--host", "antigravity-cli", "--project", project], project, ".agents/skills"),
            (["--dest", exact], exact, "."),
        ]
        for args, base, root in routes:
            for bundle, names in (([], FULL), (["--bundle", "core"], CORE)):
                with self.subTest(args=args, bundle=bundle):
                    for folder in (self.home, project, exact):
                        shutil.rmtree(folder, ignore_errors=True)
                    self.home.mkdir()
                    project.mkdir()
                    code, output = self.run_install(*args, *bundle)
                    self.assertEqual(code, 0, output)
                    expected = self.source(names)
                    if args[1] in ("antigravity", "antigravity-cli"):
                        expected = {k.replace("grill-me/", "design-interview/"): v for k, v in expected.items()}
                    self.assertEqual(contents(base / root), expected)
                    everything = {**contents(self.home), **contents(project)}
                    if exact.exists():
                        everything.update(contents(exact))
                    self.assertEqual(len(everything), len(self.source(names)))

    def test_repeat_install_changes_nothing_and_core_grows_to_full(self):
        self.assertEqual(self.claude("--bundle", "core")[0], 0)
        self.assertEqual(self.claude()[0], 0)
        self.assertEqual(contents(self.root), self.source(FULL))
        before = snapshot(self.home)
        for extra in ([], ["--update"]):
            code, output = self.claude(*extra)
            self.assertEqual((code, snapshot(self.home)), (0, before), output)

    @unittest.skipUnless(POSIX, "POSIX modes")
    def test_launcher_is_executable_and_check_reports_a_lost_mode(self):
        self.assertEqual(self.claude()[0], 0)
        launcher = self.root / "impeccable" / "scripts" / "impeccable"
        self.assertTrue(launcher.stat().st_mode & stat.S_IXUSR)
        self.assertFalse((self.root / "impeccable" / "SKILL.md").stat().st_mode & 0o111)
        launcher.chmod(0o644)
        code, output = self.claude("--check")
        self.assertEqual(code, 1)
        self.assertIn("not executable scripts/impeccable", output)

    def test_conflict_stops_the_whole_set_and_preserves_every_file(self):
        write(self.root / "design-review" / "SKILL.md", b"mine\n")
        write(self.root / "unrelated" / "SKILL.md", b"other\n")
        before = snapshot(self.home)
        for extra in ([], ["--dry-run"]):
            code, output = self.claude(*extra)
            self.assertEqual((code, snapshot(self.home)), (1, before))
            self.assertRegex(output, r"conflict +design-review\n +modified SKILL.md")
            self.assertIn("--update", output)

    def test_update_backs_up_only_replaced_skills(self):
        self.assertEqual(self.claude()[0], 0)
        write(self.root / "design-review" / "SKILL.md", b"mine\n")
        write(self.root / "design-review" / "notes" / "keep.md", b"notes\n")
        write(self.root / "unrelated" / "SKILL.md", b"other\n")
        old = contents(self.root / "design-review")
        for number in (1, 2):
            code, output = self.claude("--update")
            self.assertEqual(code, 0, output)
            self.assertEqual(
                contents(self.root), {**self.source(FULL), "unrelated/SKILL.md": b"other\n"}
            )
            saved = list(self.backups.iterdir())
            self.assertEqual(len(saved), number)
            for backup in saved:
                self.assertEqual([path.name for path in backup.iterdir()], ["design-review"])
                self.assertEqual(contents(backup / "design-review"), old)
            self.assertIn("To recover a replaced skill", output)
            self.assertEqual({path.name for path in self.root.parent.iterdir()},
                             {"skills", self.backups.name})
            shutil.rmtree(self.root / "design-review")
            for path, data in old.items():
                write(self.root / "design-review" / path, data)

    def test_dry_run_writes_nothing(self):
        code, output = self.claude("--dry-run")
        self.assertEqual((code, snapshot(self.home)), (0, {}))
        self.assertRegex(output, r"install +impeccable")
        write(self.root / "impeccable" / "SKILL.md", b"mine\n")
        before = snapshot(self.home)
        code, output = self.claude("--dry-run", "--update")
        self.assertEqual((code, snapshot(self.home)), (0, before))
        self.assertRegex(output, r"replace +impeccable")

    def test_check_reports_each_kind_of_damage_without_writing(self):
        code, output = self.claude("--check")
        self.assertEqual((code, snapshot(self.home)), (1, {}))
        self.assertRegex(output, r"missing +impeccable")
        self.assertEqual(self.claude()[0], 0)
        write(self.root / "grilling" / "__pycache__" / "x.bin", b"cache")
        self.assertEqual(self.claude("--check")[0], 0)
        (self.root / "impeccable" / "scripts" / "impeccable.cmd").unlink()
        write(self.root / "design-flow" / "SKILL.md", b"tampered\n")
        write(self.root / "grill-me" / "extra.md", b"extra\n")
        before = snapshot(self.home)
        code, output = self.claude("--check")
        self.assertEqual((code, snapshot(self.home)), (1, before))
        for text in ("missing scripts/impeccable.cmd", "modified SKILL.md", "unexpected extra.md"):
            self.assertIn(text, output)
        self.assertEqual(output.count("  different "), 3)

    def test_damaged_release_is_refused_before_writing(self):
        skill = self.release / "skills" / "design-review"
        original = (skill / "SKILL.md").read_bytes()
        for damage, text in ((b"tampered\n", "modified SKILL.md"), (None, "missing SKILL.md")):
            with self.subTest(text=text):
                (skill / "SKILL.md").unlink()
                if damage:
                    write(skill / "SKILL.md", damage)
                code, output = self.claude()
                self.assertEqual((code, snapshot(self.home)), (1, {}))
                self.assertIn(text, output)
                write(skill / "SKILL.md", original)
        write(skill / "extra.md", b"extra\n")
        code, output = self.claude()
        self.assertEqual((code, snapshot(self.home)), (1, {}))
        self.assertIn("unexpected extra.md", output)

    def test_unsafe_manifest_paths_are_refused(self):
        manifest = self.release / "manifest.json"
        clean = json.loads(manifest.read_text())
        digest = hashlib.sha256(b"evil").hexdigest()
        for path in ("skills/impeccable/../../../evil", "/skills/impeccable/x",
                     "skills/impeccable/a\\b", "skills/impeccable/C:x", "skills/impeccable/nul.txt",
                     "skills/unknown/SKILL.md", "skills/impeccable/skill.md"):
            with self.subTest(path=path):
                data = {**clean, "files": {**clean["files"], path: digest}}
                manifest.write_text(json.dumps(data))
                code, output = self.claude()
                self.assertEqual((code, snapshot(self.home)), (1, {}))
                self.assertIn(repr(path), output)

    def test_invalid_argument_combinations_write_nothing(self):
        dest = self.base / "dest"
        for args in ([], ["--host", "claude", "--dest", dest], ["--dest", ""],
                     ["--dest", dest, "--project", self.home],
                     ["--host", "claude", "--project", ""],
                     ["--dest", dest, "--check", "--update"],
                     ["--dest", dest, "--check", "--dry-run"]):
            with self.subTest(args=args):
                before = snapshot(self.base)
                self.assertEqual(self.run_install(*args)[0], 2)
                self.assertEqual(snapshot(self.base), before)


class RollbackTests(ReleaseCase):
    def fail_rename(self, first, last=None, change=None, error=PermissionError):
        """Fail rename calls from first to last, counted from 1, after running change."""
        real, calls = os.rename, []

        def rename(source, target):
            calls.append((source, target))
            if first <= len(calls) <= (last or first):
                if change and len(calls) == first:
                    change()
                raise error("injected failure")
            real(source, target)

        return mock.patch.object(self.installer.os, "rename", rename)

    def test_failure_at_any_swap_restores_the_exact_original_tree(self):
        for existing, swaps in (([], 4), (["impeccable", "design-review"], 6)):
            shutil.rmtree(self.home)
            self.home.mkdir()
            for name in existing:
                write(self.root / name / "SKILL.md", b"mine\n")
                write(self.root / name / "notes.md", b"notes\n")
            before = snapshot(self.home)
            for step in range(1, swaps + 1):
                with self.subTest(existing=existing, step=step), self.fail_rename(step):
                    code, output = self.claude("--bundle", "core", "--update")
                    self.assertEqual((code, snapshot(self.home)), (1, before))
                    self.assertIn("original folders were kept", output)
            with self.fail_rename(swaps + 1):
                self.assertEqual(self.claude("--bundle", "core", "--update")[0], 0)

    def test_failure_while_staging_leaves_no_trace(self):
        real = Path.write_bytes

        def write_bytes(path, data):
            if path.name == "impeccable.cmd":
                raise OSError("disk full")
            return real(path, data)

        with mock.patch.object(Path, "write_bytes", write_bytes):
            code, output = self.claude()
        self.assertEqual((code, snapshot(self.home)), (1, {}))
        self.assertIn("disk full", output)

    def test_failed_rollback_keeps_originals_and_says_where(self):
        write(self.root / "impeccable" / "SKILL.md", b"mine\n")
        # Swap 1 installs the orchestrator and swap 2 moves the original to the backup.
        with self.fail_rename(3, last=99):
            code, output = self.claude("--bundle", "core", "--update")
        self.assertEqual(code, 1)
        backup, = self.backups.iterdir()
        self.assertEqual(contents(backup), {"impeccable/SKILL.md": b"mine\n"})
        self.assertIn(str(backup), output)
        self.assertIn("could not be fully undone", output)

    def recovery(self):
        """Return the only folder that rollback may leave beside the skills root."""
        folder, = self.root.parent.glob(".frontend-skills-stage-*")
        self.assertFalse(self.backups.exists())
        return folder

    def test_changes_made_during_installation_survive_rollback(self):
        outside = self.base / "outside"
        write(outside / "keep.md", b"outside\n")
        moved = self.base / "moved"
        skill = self.root / "impeccable"

        def replace_with_link():
            # Identical content behind the link must not make it look unchanged.
            shutil.copytree(skill, moved, dirs_exist_ok=True)
            shutil.rmtree(skill)
            self.link(skill, moved)

        def replace_with_file():
            shutil.rmtree(skill)
            write(skill, b"edit\n")

        clean = contents(self.release / "skills" / "impeccable")
        without = {name: data for name, data in clean.items() if name != "SKILL.md"}
        changes = {
            "modified": (lambda: write(skill / "SKILL.md", b"edit\n"),
                         {**clean, "SKILL.md": b"edit\n"}),
            "added": (lambda: write(skill / "new.md", b"edit\n"), {**clean, "new.md": b"edit\n"}),
            "removed": (lambda: (skill / "SKILL.md").unlink(), without),
            "inner link": (lambda: self.link(skill / "linked", outside),
                           {**clean, "linked": str(outside)}),
            "link": (replace_with_link, str(moved)),
            "file": (replace_with_file, b"edit\n"),
        }
        # Without an original, swap 3 follows impeccable. With one, swap 4 does.
        for original, step in ((False, 3), (True, 4)):
            for label, (change, expected) in changes.items():
                with self.subTest(original=original, change=label):
                    shutil.rmtree(self.home)
                    self.home.mkdir()
                    write(self.root / "unrelated" / "SKILL.md", b"other\n")
                    if original:
                        write(skill / "SKILL.md", b"mine\n")
                    before = snapshot(self.root)
                    with self.fail_rename(step, change=change):
                        code, output = self.claude("--bundle", "core", "--update")
                    self.assertEqual((code, snapshot(self.root)), (1, before))
                    self.assertEqual(contents(outside), {"keep.md": b"outside\n"})
                    kept = self.recovery() / "impeccable"
                    self.assertEqual(list(kept.parent.iterdir()), [kept])
                    if kept.is_symlink():
                        self.assertEqual(os.readlink(kept), expected)
                    else:
                        actual = contents(kept) if kept.is_dir() else kept.read_bytes()
                        self.assertEqual(actual, expected)
                    self.assertIn(str(kept), output)

    @unittest.skipUnless(POSIX and os.geteuid() != 0, "needs POSIX modes without root")
    def test_unreadable_change_is_kept(self):
        skill = self.root / "impeccable" / "SKILL.md"
        write(skill, b"mine\n")
        before = snapshot(self.root)

        def change():
            write(skill, b"edit\n")
            skill.chmod(0)

        with self.fail_rename(4, change=change):
            code, output = self.claude("--bundle", "core", "--update")
        self.assertEqual((code, snapshot(self.root)), (1, before))
        kept = self.recovery() / "impeccable"
        (kept / "SKILL.md").chmod(0o600)
        self.assertEqual((kept / "SKILL.md").read_bytes(), b"edit\n")
        self.assertIn(str(kept), output)

    def test_original_returns_when_the_new_folder_was_deleted(self):
        write(self.root / "impeccable" / "SKILL.md", b"mine\n")
        before = snapshot(self.home)
        with self.fail_rename(4, change=lambda: shutil.rmtree(self.root / "impeccable")):
            code, _ = self.claude("--bundle", "core", "--update")
        self.assertEqual((code, snapshot(self.home)), (1, before))

    def test_folder_that_appears_mid_swap_is_set_aside_for_the_original(self):
        skill = self.root / "impeccable"
        write(skill / "SKILL.md", b"mine\n")
        before = snapshot(self.root)
        with self.fail_rename(3, change=lambda: write(skill / "SKILL.md", b"foreign\n")):
            code, output = self.claude("--bundle", "core", "--update")
        self.assertEqual((code, snapshot(self.root)), (1, before))
        kept = self.recovery() / "impeccable.unexpected"
        self.assertEqual(contents(kept.parent), {"impeccable.unexpected/SKILL.md": b"foreign\n"})
        self.assertIn(str(kept), output)

    def test_interrupt_still_discloses_kept_changes(self):
        skill = self.root / "impeccable" / "SKILL.md"
        with self.fail_rename(3, change=lambda: write(skill, b"edit\n"), error=KeyboardInterrupt):
            code, output = self.claude("--bundle", "core")
        self.assertEqual((code, self.root.exists()), (1, False))
        kept = self.recovery() / "impeccable"
        self.assertEqual((kept / "SKILL.md").read_bytes(), b"edit\n")
        self.assertIn(str(kept), output)


class DestinationSafetyTests(ReleaseCase):
    def test_links_in_the_destination_are_refused(self):
        outside = self.base / "outside"
        write(outside / "SKILL.md", b"outside\n")
        for path in (self.home / ".claude", self.root, self.root / "impeccable", self.backups):
            with self.subTest(path=path):
                shutil.rmtree(self.home)
                self.link(path, outside)
                before = snapshot(self.base)
                code, output = self.claude("--update")
                self.assertEqual((code, snapshot(self.base)), (1, before))
                self.assertIn(str(path), output)

    def test_dest_that_is_a_link_is_refused(self):
        outside = self.base / "outside"
        outside.mkdir()
        self.link(self.base / "dest", outside)
        code, output = self.run_install("--dest", self.base / "dest")
        self.assertEqual((code, snapshot(outside)), (1, {}))
        self.assertIn("symlink or junction", output)

    def test_update_moves_an_inner_link_without_touching_its_target(self):
        outside = self.base / "outside"
        write(outside / "keep.md", b"outside\n")
        write(self.root / "impeccable" / "SKILL.md", b"mine\n")
        self.link(self.root / "impeccable" / "linked", outside)
        before = snapshot(outside)
        code, output = self.claude("--update")
        self.assertEqual((code, snapshot(outside)), (0, before), output)
        self.assertEqual(contents(self.root), self.source(FULL))
        backup, = self.backups.iterdir()
        self.assertEqual(os.readlink(backup / "impeccable" / "linked"), str(outside))

    def test_link_in_the_release_is_refused(self):
        secret = self.base / "secret"
        skill = self.release / "skills" / "impeccable" / "SKILL.md"
        shutil.copyfile(skill, secret)
        skill.unlink()
        self.link(skill, secret)
        code, output = self.claude()
        self.assertEqual((code, snapshot(self.home)), (1, {}))
        self.assertIn("not a regular file SKILL.md", output)

    def test_junction_is_treated_as_a_link(self):
        for tag, expected in ((0xA0000003, True), (0, False)):
            info = types.SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=tag)
            with mock.patch.object(self.installer.os, "lstat", return_value=info):
                self.assertIs(self.installer.is_link("folder"), expected)

    def test_overlap_with_the_release_is_refused(self):
        before = snapshot(self.release)
        for dest in (self.release / "skills", self.release / "skills" / "impeccable" / "new"):
            with self.subTest(dest=dest):
                code, output = self.run_install("--dest", dest, "--update")
                self.assertEqual((code, snapshot(self.release)), (1, before))
                self.assertIn("inside this release folder", output)
        nested = self.root / "impeccable" / "release"
        shutil.copytree(self.release, nested)
        before = snapshot(self.home)
        with mock.patch.object(self.installer, "ROOT", nested):
            code, output = self.claude("--update")
        self.assertEqual((code, snapshot(self.home)), (1, before))
        self.assertIn("contains this release folder", output)

    def mounted_root(self):
        """Report the skills root as a separate filesystem."""
        real = os.stat

        def fake(path, *args, **kwargs):
            info = real(path, *args, **kwargs)
            if isinstance(path, (str, Path)) and Path(path) == self.root:
                return os.stat_result([*info[:2], info.st_dev + 1, *info[3:10]])
            return info

        return mock.patch.object(self.installer.os, "stat", fake)

    def test_mounted_root_is_refused_before_writing(self):
        write(self.root / "impeccable" / "SKILL.md", b"mine\n")
        before = snapshot(self.home)
        for extra in (["--update"], ["--update", "--dry-run"]):
            with self.subTest(extra=extra), self.mounted_root():
                code, output = self.claude(*extra)
            self.assertEqual((code, snapshot(self.home)), (1, before))
            self.assertIn("different filesystem", output)

    def test_mounted_root_can_be_checked_and_be_up_to_date(self):
        self.assertEqual(self.claude()[0], 0)
        before = snapshot(self.home)
        for extra, text in ((["--check"], "All selected skills match"), ([], "Already up to date")):
            with self.subTest(extra=extra), self.mounted_root():
                code, output = self.claude(*extra)
            self.assertEqual((code, snapshot(self.home)), (0, before), output)
            self.assertIn(text, output)
        write(self.root / "impeccable" / "SKILL.md", b"mine\n")
        with self.mounted_root():
            code, output = self.claude("--check")
        self.assertEqual(code, 1)
        self.assertIn("modified SKILL.md", output)

    def test_file_in_the_way_is_refused_even_with_update(self):
        for path in (self.home / ".claude", self.root / "impeccable"):
            with self.subTest(path=path):
                shutil.rmtree(self.home)
                write(path, b"file\n")
                before = snapshot(self.home)
                code, output = self.claude("--update")
                self.assertEqual((code, snapshot(self.home)), (1, before))
                self.assertIn("not a folder", output)


class BuildTests(ReleaseCase):
    def test_manifest_is_complete_and_deterministic(self):
        manifest = self.release / "manifest.json"
        first = manifest.read_bytes()
        expected = {
            f"skills/{path}": hashlib.sha256(data).hexdigest()
            for path, data in self.source(ALL).items()
        }
        self.assertEqual(
            json.loads(first), {"bundles": {"core": CORE, "full": FULL, "practice": PRACTICE, "delegation": DELEGATION}, "files": expected}
        )
        write(self.release / "skills" / "grilling" / "__pycache__" / "x.bin", b"cache")
        manifest.unlink()
        self.assertEqual(self.build()[0], 0)
        self.assertEqual(manifest.read_bytes(), first)
        self.assertEqual(self.build("--check")[0], 0)

    def test_check_detects_a_stale_manifest_without_writing(self):
        write(self.release / "skills" / "grilling" / "SKILL.md", b"new\n")
        before = snapshot(self.release)
        code, output = self.build("--check")
        self.assertEqual((code, snapshot(self.release)), (1, before))
        self.assertIn("out of date", output)

    def test_unready_sources_do_not_replace_the_manifest(self):
        skills = self.release / "skills"
        write(skills / "grilling" / "SKILL.md", b"text\r\n")
        write(skills / "impeccable" / "scripts" / "impeccable.cmd", b"@echo off\n")
        write(skills / "stray" / "SKILL.md", b"stray\n")
        shutil.rmtree(skills / "grill-me")
        before = snapshot(self.release)
        code, output = self.build()
        self.assertEqual((code, snapshot(self.release)), (1, before))
        for text in ("grilling/SKILL.md must use LF", "impeccable.cmd must use CRLF",
                     "skills/stray is not in a bundle", "skills/grill-me is missing"):
            self.assertIn(text, output)

    @unittest.skipUnless(shutil.which("git"), "git is not available")
    def test_checkout_matches_the_manifest_for_any_autocrlf_setting(self):
        for item in (".gitattributes", ".gitignore"):
            write(self.release / item, (REPO / item).read_bytes())
        skill = self.release / "skills" / "grilling"
        write(skill / "image.png", b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
        write(skill / "__pycache__" / "x.bin", b"cache")
        self.assertEqual(self.build()[0], 0)
        environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

        def git(*args):
            subprocess.run(["git", *args], cwd=self.release, env=environment,
                           check=True, capture_output=True)

        git("init")
        git("add", "--all")
        for setting in ("true", "false", "input"):
            with self.subTest(autocrlf=setting):
                checkout = self.base / f"checkout-{setting}"
                git("-c", f"core.autocrlf={setting}", "checkout-index", "--all",
                    f"--prefix={checkout.as_posix()}/")
                listed = json.loads((checkout / "manifest.json").read_text())["files"]
                actual = {
                    f"skills/{path}": hashlib.sha256(data).hexdigest()
                    for path, data in contents(checkout / "skills").items()
                }
                self.assertEqual(actual, listed)


if __name__ == "__main__":
    unittest.main()
