"""/afk is mirrored in Claude Code and agy; its repo lists stay in a private local file (2026-12-30)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAUDE, AGY = ROOT / "claude/skills/afk", ROOT / "agy/skills/afk"
FILES = ("SKILL.md", "references/brief.md", "scripts/afk.py", "scripts/afk_report.py", "scripts/code-mode.json", "tests/test_afk.py", "tests/test_comms.py", "tests/test_updates.py",
         "tests/test_fresh.py")


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


class AfkMirrorTests(unittest.TestCase):
    def test_copies_identical(self):
        for rel in FILES:
            self.assertEqual(read(CLAUDE / rel), read(AGY / rel), f"{rel} drifted")

    def test_repo_list_is_not_published(self):
        self.assertEqual([], [str(p) for d in (CLAUDE, AGY) for p in d.rglob("repos.json")])


if __name__ == "__main__":
    unittest.main()
