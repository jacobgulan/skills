"""The writing rules have one editable home: context-discipline/SKILL.md.

knowledge-base-builder carries a copy of them under "What a page says" in
references/layout.md, so that it works when installed alone; neither skill
names the other. This test fails when a line of that copy is not a whole
rule of the home, word for word. Change the home first, then copy the rule.

    python3 -m unittest test_shared_rules
"""
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "skills"
HOME = HERE / "context-discipline" / "SKILL.md"
COPY = HERE / "knowledge-base-builder" / "references" / "layout.md"
HEADING = "### What a page says"


def copied_lines() -> list:
    text = COPY.read_text(encoding="utf-8")
    section = text.split(HEADING, 1)[1]
    section = re.split(r"(?m)^#{1,6} ", section, maxsplit=1)[0]
    return [line[2:].strip() for line in section.splitlines() if line.startswith("- ")]


class SharedRules(unittest.TestCase):
    def test_every_copied_rule_is_a_whole_rule_of_its_home(self):
        home = {" ".join(rule.split()) for rule in re.findall(r"(?m)^\d+\. (.+)$", HOME.read_text(encoding="utf-8"))}
        lines = copied_lines()
        self.assertGreaterEqual(len(lines), 5)
        for line in lines:
            self.assertIn(" ".join(line.split()), home, f"not a whole rule of {HOME.name}, word for word: {line}")

    def test_neither_skill_names_the_other(self):
        for folder, other in (("context-discipline", "knowledge-base-builder"), ("knowledge-base-builder", "context-discipline")):
            for path in sorted((HERE / folder).rglob("*")):
                if path.is_file() and path.suffix in (".md", ".py") and "__pycache__" not in path.parts and not path.name.startswith("test_"):
                    self.assertNotIn(other, path.read_text(encoding="utf-8"), str(path))


if __name__ == "__main__":
    unittest.main()
