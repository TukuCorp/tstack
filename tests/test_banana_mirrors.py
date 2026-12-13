"""/banana (asset generation through Flow) is the same skill in all five harnesses; only Hermes' frontmatter differs."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = {
    "claude": ROOT / "claude/skills/banana",
    "agy": ROOT / "agy/skills/banana",
    "codex": ROOT / "codex/skills/banana",
    "opencode": ROOT / "opencode/skills/banana",
    "hermes": ROOT / "hermes/skills/software-development/banana",
}


def content(p):
    data = p.read_bytes().replace(b"\r\n", b"\n")
    return re.sub(rb"\A---\n.*?\n---\n", b"", data, count=1, flags=re.S) if p.name == "SKILL.md" else data


def tree(d):
    return {p.relative_to(d).as_posix(): content(p) for p in d.rglob("*") if p.is_file()}


class BananaMirrorTests(unittest.TestCase):
    def test_copies_match(self):
        master = tree(DIRS["claude"])
        self.assertIn("scripts/js/lib.js", master)
        for name, d in DIRS.items():
            copy = tree(d)
            self.assertEqual(sorted(copy), sorted(master), f"{name}: file list drifted")
            self.assertEqual([f for f in master if copy[f] != master[f]], [], f"{name}: content drifted")

    def test_never_approves_for_the_whole_project(self):
        for name, d in DIRS.items():
            for p in (d / "scripts").rglob("*"):
                if p.is_file():
                    self.assertNotRegex(p.read_text(encoding="utf-8"), r'decision="Always', f"{name}/{p.name}")


if __name__ == "__main__":
    unittest.main()
