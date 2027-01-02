"""/necro with a research topic starts one OpenCode lane that runs OpenCode's own research skill (2027-01-02)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NECRO = ("claude/skills", "agy/skills", "codex/skills", "opencode/skills", "hermes/skills/software-development")


class NecroResearchRouteTests(unittest.TestCase):
    def test_every_necro_sends_research_topics_to_one_opencode_lane(self):
        for folder in NECRO:
            text = (ROOT / folder / "necro/SKILL.md").read_text(encoding="utf-8")
            at = text.find("## Research topics: one OpenCode lane runs the research skill")
            self.assertTrue(0 < at < text.index("## Modes"), f"{folder}: necro has no research route before its modes")
            self.assertTrue("skill named research (not deep-research)" in text, f"{folder}: the lane prompt must name the skill exactly")

    def test_opencode_research_accepts_it_and_has_the_gemini_route(self):
        folder = ROOT / "opencode/skills/research"
        self.assertTrue("necro lane prompt" in (folder / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((folder / "references/gemini-deep-research.md").exists())


if __name__ == "__main__":
    unittest.main()
