"""/plan writes a visual HTML page by default (2026-12-05) in all five harnesses: renderer, page assets,
template and golden tests are byte-identical; each SKILL.md documents the HTML default and its own render path."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = {  # harness -> (skill dir, template folder, self path in SKILL.md)
    "claude": (ROOT / "claude/skills/plan", "assets", "~/.claude/skills/plan/scripts/render_plan.py"),
    "codex": (ROOT / "codex/skills/plan", "assets", "~/.codex/skills/plan/scripts/render_plan.py"),
    "opencode": (ROOT / "opencode/skills/plan", "assets", "~/.config/opencode/skills/plan/scripts/render_plan.py"),
    "agy": (ROOT / "agy/skills/plan", "assets", "~/.gemini/config/skills/plan/scripts/render_plan.py"),
    "hermes": (ROOT / "hermes/skills/software-development/plan", "templates", "<skill-dir>/scripts/render_plan.py"),
}
SHARED = ("assets/plan-page.css", "assets/plan-page.js", "scripts/render_plan.py",
          "scripts/tests/test_render_plan.py", "scripts/tests/fixtures/sample-plan.md",
          "scripts/tests/fixtures/sample-plan.expected.html")


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


class PlanMirrorTests(unittest.TestCase):
    def test_shared_files_identical(self):
        master = DIRS["claude"][0]
        for name, (d, tdir, _) in DIRS.items():
            for rel in SHARED:
                self.assertTrue((d / rel).is_file(), f"{name}: {rel} missing")
                self.assertEqual(read(d / rel), read(master / rel), f"{name}: {rel} drifted")
            self.assertEqual(read(d / tdir / "plan-template.md"), read(master / "assets/plan-template.md"),
                             f"{name}: plan-template.md drifted")

    def test_skill_documents_html_default_and_own_path(self):
        for name, (d, _, self_path) in DIRS.items():
            text = read(d / "SKILL.md")
            self.assertIn("## HTML Page", text, f"{name}: no HTML Page section")
            self.assertIn("-plan.html", text, f"{name}: filename still .md only")
            self.assertIn("`--md`", text, f"{name}: no --md escape hatch")
            self.assertIn(self_path, text, f"{name}: render command does not use its own path")
            others = [p for n, (_, _, p) in DIRS.items() if n != name and p.startswith("~")]
            for other in others:
                self.assertNotIn(other, text, f"{name}: points at another harness's renderer")

    def test_template_has_diagram_slots(self):
        text = read(DIRS["claude"][0] / "assets/plan-template.md")
        self.assertIn("## System Sketch", text)
        self.assertRegex(text, r"\*\*Diagram\*\*\n<!-- OPTIONAL")
        self.assertTrue(re.search(r"```mermaid", text))


if __name__ == "__main__":
    unittest.main()
