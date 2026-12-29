"""/research's parallel route (deep research + source lanes) is the same text in all four harnesses."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = {h: ROOT / h / "skills/research" for h in ("claude", "agy", "codex", "opencode")}
SHARED = ("references/gemini-deep-research.md", "references/source-lanes.md",
          "scripts/check_quotes.py", "scripts/tests/test_check_quotes.py")


def text(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def first_route(d):
    m = re.search(r"^## First Route.*?(?=^## )", text(d / "SKILL.md"), re.S | re.M)
    return m.group(0) if m else ""


class ResearchMirrorTests(unittest.TestCase):
    def test_shared_references_match(self):
        for rel in SHARED:
            master = text(DIRS["claude"] / rel)
            for name, d in DIRS.items():
                self.assertEqual(text(d / rel), master, f"{name}/{rel} drifted")

    def test_first_route_matches_and_starts_source_lanes(self):
        master = first_route(DIRS["claude"])
        self.assertIn("references/source-lanes.md", master)
        self.assertIn("--goal", master)
        for name, d in DIRS.items():
            self.assertEqual(first_route(d), master, f"{name}: First Route drifted")

    def test_lanes_cover_three_source_types(self):
        lanes = text(DIRS["claude"] / "references/source-lanes.md")
        for lane in ("rs-ind", "rs-gh", "rs-acad"):
            self.assertIn(lane, lanes)
        self.assertIn("lane_rows.py --print-contract", lanes)
        self.assertIn("wide_pass.py --ledger", lanes)
        self.assertIn("check_quotes.py --ledger", lanes)
        self.assertIn("not its DOI", lanes)

    def test_vocabulary_block_in_every_harness(self):
        all_dirs = {**DIRS, "hermes": ROOT / "hermes/skills/opencode/research"}
        for name, d in all_dirs.items():
            src = text(d / "SKILL.md")
            self.assertIn("## Vocabulary", src, f"{name}: missing ## Vocabulary in Brief Structure")
            self.assertIn("Term | Meaning | Say this | Watch out | Source", src, f"{name}: missing Vocabulary table columns")
            self.assertLess(src.index("## Vocabulary"), src.index("## Sources"), f"{name}: ## Vocabulary must appear before ## Sources")


if __name__ == "__main__":
    unittest.main()
