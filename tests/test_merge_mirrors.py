"""/merge is mirrored in Claude Code and agy, the two harnesses that review each other's PRs (2026-12-14)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAUDE, AGY = ROOT / "claude/skills/merge", ROOT / "agy/skills/merge"
FILES = ("SKILL.md", "references/pr-body.md", "references/reviewer.md", "scripts/pr.py", "tests/test_pr.py")


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


class MergeMirrorTests(unittest.TestCase):
    def test_copies_identical(self):
        for rel in FILES:
            self.assertEqual(read(CLAUDE / rel), read(AGY / rel), f"{rel} drifted")

    def test_both_rule_files_route_merges_to_pr_script(self):
        for rel in ("claude/CLAUDE.md", "agy/GEMINI.md"):
            self.assertIn("only through its `pr.py merge`", read(ROOT / rel), rel)


if __name__ == "__main__":
    unittest.main()
