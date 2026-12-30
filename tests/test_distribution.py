"""Offline release checks. Run with python -m unittest tests.test_distribution."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
ROUTER = "frontend-design-orchestrator"
CORE = {ROUTER, "impeccable", "design-review", "ui-ux-scorecard"}
FULL = CORE | {
    "design-brief", "design-flow", "design-tokens", "information-architecture",
    "brief-to-tasks", "designer-frontend-design", "grill-me", "grilling",
    "ui-ux-pro-max",
}
PRACTICE = ["context-discipline", "knowledge-base-builder", "arjancodes-python"]
DELEGATION = ["smart-delegate-dynamic"]
ALL = FULL | set(PRACTICE + DELEGATION)
THIRD_PARTY = FULL - {ROUTER, "ui-ux-scorecard"}

JUNK_DIRS = {"node_modules", "__pycache__", ".venv", "venv", ".frontend-skills-backups"}
BINARY_SUFFIXES = {".exe", ".dll", ".msi", ".so", ".dylib", ".pyc", ".node"}
CREDENTIAL = re.compile(
    r"\.env(\.(local|production|development))?|\.netrc|\.npmrc|\.pypirc"
    r"|\.git-credentials|(\.?credentials|auth)(\.json)?|id_(rsa|dsa|ecdsa|ed25519)"
    r"|.+\.(pem|key|p12|pfx)",
    re.IGNORECASE,
)
PERSONAL_PATH = re.compile(
    r"(?<![\w.])/(?:home|Users)/\w"
    r"|/mnt/[a-z]/Users/\w"
    r"|\b[a-z]:[\\/]+Users[\\/]+\w"
    r"|\\\\wsl(?:\.localhost|\$)",
    re.IGNORECASE,
)


def release_files():
    """List tracked and new files, or every file when there is no checkout."""
    if (ROOT / ".git").exists() and shutil.which("git"):
        def listed(*flags):
            out = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "-z", *flags],
                capture_output=True, check=True,
            ).stdout
            return {name for name in out.decode("utf-8").split("\0") if name}

        tracked = listed("--cached")
        fresh = listed("--others", "--exclude-standard")
    else:
        tracked = set()
        fresh = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()}
    # Local bytecode is noise unless somebody tracked it.
    fresh = {name for name in fresh if "__pycache__" not in PurePosixPath(name).parts}
    return sorted(name for name in tracked | fresh if (ROOT / name).is_file())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return path.read_text(encoding="utf-8")


def mentions(text, name):
    return re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text) is not None


def folders(path):
    return {p.name for p in path.iterdir() if p.is_dir()}


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = release_files()
        cls.manifest = json.loads(read(ROOT / "manifest.json"))

    def test_bundles_are_exact(self):
        for name, expected in (("core", CORE), ("full", FULL), ("practice", PRACTICE), ("delegation", DELEGATION)):
            with self.subTest(bundle=name):
                self.assertCountEqual(self.manifest["bundles"][name], expected)

    def test_manifest_covers_every_skill_file(self):
        actual = {n: digest(ROOT / n) for n in self.files if n.startswith("skills/")}
        self.assertEqual(self.manifest["files"], actual)

    def test_only_expected_folders_ship(self):
        self.assertEqual(folders(SKILLS), ALL)
        junk = [n for n in self.files if JUNK_DIRS & set(PurePosixPath(n).parts)]
        self.assertEqual(junk, [])

    def test_router_names_every_route(self):
        text = read(SKILLS / ROUTER / "SKILL.md")
        # The grilling skill is reached through grill-me, checked below.
        for name in sorted(FULL - {ROUTER, "grilling"}):
            with self.subTest(route=name):
                self.assertTrue(mentions(text, name), f"router omits {name}")

    def test_routes_match_manifest(self):
        data = json.loads(read(ROOT / "docs" / "routes.json"))
        routes = {route["name"]: route for route in data["routes"]}
        self.assertEqual(len(routes), len(data["routes"]), "duplicate route")
        self.assertEqual(data["entrypoint"], ROUTER)
        self.assertEqual(data["defaultBundle"], "full")

        links = [(link["from"], link["to"]) for link in data["transitive"]]
        self.assertEqual(links, [("grill-me", "grilling")])
        self.assertEqual(routes["grill-me"]["requires"], ["grilling"])

        host = routes.pop("MagicPath")
        self.assertEqual((host["bundles"], host["providedBy"]), ([], "host plugin"))
        for bundle in ("core", "full"):
            shipped = self.manifest["bundles"][bundle]
            with self.subTest(bundle=bundle):
                routed = {n for n, route in routes.items() if bundle in route["bundles"]}
                needed = {n for name in routed for n in routes[name]["requires"]}
                self.assertEqual(routed | needed | {ROUTER}, set(shipped))
        self.assertEqual(set(routes) | {ROUTER, "grilling"}, set(self.manifest["bundles"]["full"]))

        excluded = set(data["excluded"])
        self.assertEqual(excluded, {"frontend-design", "jezweb-design-review"})
        self.assertFalse(excluded & (set(routes) | set(self.manifest["bundles"]["full"])))

        explicit = {name for name, route in routes.items() if route["explicitOnly"]}
        self.assertEqual(explicit, {"design-flow"})
        phases = [
            "grill-me", "design-brief", "information-architecture", "design-tokens",
            "brief-to-tasks", "impeccable", "design-review",
        ]
        flow = routes["design-flow"]
        self.assertEqual(flow["sequence"], phases)
        # Planning phases can be skipped, so only build and review are hard dependencies.
        self.assertCountEqual(flow["requires"], ["impeccable", "design-review"])
        self.assertEqual(
            set(flow["missingPhase"]), {"interactive", "autonomousPlanning", "buildOrReview"}
        )

    def test_skill_handoffs(self):
        for source, target in (
            ("grill-me", "grilling"),
            ("design-flow", "impeccable"),
            ("design-flow", "design-review"),
        ):
            with self.subTest(source=source, target=target):
                text = read(SKILLS / source / "SKILL.md")
                self.assertTrue(mentions(text, target), f"{source} omits {target}")

    def test_router_references_exist_and_are_linked(self):
        router = read(SKILLS / ROUTER / "SKILL.md")
        references = [p for p in (SKILLS / ROUTER).rglob("*.md") if p.name != "SKILL.md"]
        for topic in ("magicpath", "diagram"):
            with self.subTest(topic=topic):
                found = [p for p in references if topic in p.name.lower()]
                self.assertTrue(found, f"no {topic} reference file")
                self.assertTrue(any(p.name in router for p in found), f"{topic} not linked")

    def test_original_skills_ship_apache_license(self):
        license_bytes = (ROOT / "LICENSE").read_bytes()
        self.assertEqual(hashlib.sha256(license_bytes).hexdigest(),
                         "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30")
        self.assertEqual(len(ALL - THIRD_PARTY), 6)
        for name in sorted(ALL - THIRD_PARTY):
            with self.subTest(skill=name):
                self.assertEqual((SKILLS / name / "LICENSE").read_bytes(), license_bytes)

    def test_upstream_notices_ship(self):
        for name in sorted(THIRD_PARTY):
            with self.subTest(skill=name):
                licenses = [p for p in (SKILLS / name).glob("LICENSE*") if p.is_file()]
                self.assertTrue(any(read(p).strip() for p in licenses), "license missing")
        self.assertTrue(read(SKILLS / "impeccable" / "NOTICE.md").strip())

    def test_no_binaries_or_credentials(self):
        binaries, credentials = [], []
        for name in self.files:
            path = PurePosixPath(name)
            with (ROOT / name).open("rb") as stream:
                windows_program = stream.read(2) == b"MZ"
            if windows_program or path.suffix.lower() in BINARY_SUFFIXES:
                binaries.append(name)
            if CREDENTIAL.fullmatch(path.name):
                credentials.append(name)
        self.assertEqual(binaries, [])
        self.assertEqual(credentials, [])

    def test_own_files_have_no_personal_paths(self):
        upstream = tuple(f"skills/{name}/" for name in THIRD_PARTY)
        leaks = []
        for name in self.files:
            if name.startswith(upstream):
                continue
            text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), 1):
                if PERSONAL_PATH.search(line):
                    leaks.append(f"{name} line {number}")
        self.assertEqual(leaks, [])


class InstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.dest = self.base / "target" / "skills"

    def run_python(self, script, *args):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                   PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        return subprocess.run(
            [sys.executable, str(script), *args], cwd=self.base, env=env,
            capture_output=True, encoding="utf-8", timeout=120,
        )

    def installer(self, *args):
        return self.run_python(ROOT / "install.py", "--dest", str(self.dest), *args)

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_everything_preserves_triggers_and_limits(self):
        self.assert_ok(self.installer("--bundle", "everything"))
        self.assertEqual(folders(self.dest), ALL)
        self.assertIn("Always use this skill when creating any Python file",
                      read(self.dest / "arjancodes-python/SKILL.md"))
        roles = json.loads(read(self.dest / "smart-delegate-dynamic/roles.json"))
        self.assertEqual(roles["roles"]["write-realism"]["model"], "astra")
        self.assertEqual(roles["limits"]["workers_per_orchestrator"], 6)
        self.assertEqual(roles["limits"]["min_available_memory_mb"], 4096)

    def test_default_install(self):
        self.assert_ok(self.installer())
        self.assertEqual(folders(self.dest), FULL)
        self.assertEqual(list(self.home.iterdir()), [], "install touched the home folder")

        expected = json.loads(read(ROOT / "manifest.json"))["files"]
        installed = {
            f"skills/{p.relative_to(self.dest).as_posix()}": digest(p)
            for name in FULL for p in (self.dest / name).rglob("*") if p.is_file()
        }
        self.assertEqual(installed, {k: v for k, v in expected.items() if k.split("/")[1] in FULL})

        for name in sorted(FULL):
            with self.subTest(skill=name):
                text = read(self.dest / name / "SKILL.md")
                header = re.match(r"---\n(.*?)\n---(?:\n|$)", text, re.DOTALL)
                self.assertIsNotNone(header, "frontmatter missing")
                declared = re.search(r"(?m)^name:[ \t]*(.+?)[ \t]*$", header[1])
                self.assertIsNotNone(declared, "name missing")
                self.assertEqual(declared[1].strip("\"'"), name)
                self.assertRegex(header[1], r"(?m)^description:[ \t]*\S")

        if os.name == "posix":
            command = self.dest / "impeccable" / "scripts" / "impeccable"
            self.assertTrue(os.access(command, os.X_OK), "impeccable is not executable")

    def test_core_install(self):
        self.assert_ok(self.installer("--bundle", "core"))
        self.assertEqual(folders(self.dest), CORE)
        self.assert_ok(self.installer("--bundle", "core", "--check"))

    def test_check_detects_changed_file(self):
        self.assert_ok(self.installer())
        self.assert_ok(self.installer("--check"))
        with (self.dest / ROUTER / "SKILL.md").open("a", encoding="utf-8") as stream:
            stream.write("\nchanged\n")
        self.assertNotEqual(self.installer("--check").returncode, 0)

    def test_installed_search(self):
        self.assert_ok(self.installer())
        script = self.dest / "ui-ux-pro-max" / "scripts" / "search.py"
        result = self.run_python(script, "dashboard", "--domain", "style", "-n", "1")
        self.assert_ok(result)
        hits = re.findall(r"(?m)^#+ Result \d+", result.stdout)
        self.assertEqual(len(hits), 1, result.stdout)


if __name__ == "__main__":
    unittest.main()
