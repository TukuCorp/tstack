"""/plan writes a lean standalone HTML page directly in all five harnesses (2026-12-06):
no Markdown output mode, no render_plan.py, no duplicate embedded Markdown source.
The HTML template is byte-identical across harnesses and stays compact for token efficiency."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = {  # harness -> (skill dir, template relpath)
    "claude": (ROOT / "claude/skills/plan", "assets/plan-template.html"),
    "codex": (ROOT / "codex/skills/plan", "assets/plan-template.html"),
    "opencode": (ROOT / "opencode/skills/plan", "assets/plan-template.html"),
    "agy": (ROOT / "agy/skills/plan", "assets/plan-template.html"),
    "hermes": (ROOT / "hermes/skills/software-development/plan", "templates/plan-template.html"),
}
REMOVED = (
    "assets/plan-template.md",
    "templates/plan-template.md",
    "assets/plan-page.css",
    "assets/plan-page.js",
    "scripts/render_plan.py",
)


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


class PlanMirrorTests(unittest.TestCase):
    def test_html_template_identical_and_lean(self):
        master_dir, master_tpl = DIRS["claude"]
        master_text = read(master_dir / master_tpl)
        self.assertLess(len(master_text.encode("utf-8")), 8000, "plan-template.html should stay lean (<8 KB)")
        self.assertNotIn('type="text/markdown"', master_text, "no duplicate embedded Markdown source")
        self.assertIn('class="stats"', master_text)
        self.assertIn('details open class="phase"', master_text)
        self.assertIn('class="tasks"', master_text)

        for name, (d, tpl) in DIRS.items():
            self.assertTrue((d / tpl).is_file(), f"{name}: {tpl} missing")
            self.assertEqual(read(d / tpl), master_text, f"{name}: {tpl} drifted")
            for rel in REMOVED:
                self.assertFalse((d / rel).exists(), f"{name}: obsolete {rel} still exists")

    def test_skill_is_html_only_and_concise(self):
        for name, (d, tpl) in DIRS.items():
            text = read(d / "SKILL.md")
            self.assertIn("-plan.html", text, f"{name}: missing -plan.html filename")
            self.assertIn(tpl, text, f"{name}: does not reference its own {tpl}")
            self.assertNotIn("--md", text, f"{name}: still references removed --md flag")
            self.assertNotIn("render_plan.py", text, f"{name}: still references removed render_plan.py")
            self.assertLess(len(text.encode("utf-8")), 6500, f"{name}: SKILL.md should stay concise (<6.5 KB)")


if __name__ == "__main__":
    unittest.main()
