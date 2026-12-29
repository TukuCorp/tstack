"""masterplan is mirrored in all five harnesses with byte-identical bodies, scripts, and template."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = {
    "claude": ROOT / "claude/skills/masterplan",
    "agy": ROOT / "agy/skills/masterplan",
    "codex": ROOT / "codex/skills/masterplan",
    "opencode": ROOT / "opencode/skills/masterplan",
    "hermes": ROOT / "hermes/skills/software-development/masterplan",
}
FILES = (
    "scripts/cli.py",
    "scripts/scan.py",
    "scripts/render.py",
    "assets/template.html",
    "scripts/graph.py",
    "scripts/words.py",
    "references/vision-session.md",
    "references/improvements.md",
    "references/understanding.md",
    "NOTICE.md",
)


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def body(p: Path) -> str:
    return re.sub(r"\A---\n.*?\n---\n", "", read(p), count=1, flags=re.S)


class MasterplanMirrorTests(unittest.TestCase):
    def test_every_harness_has_masterplan(self):
        for name, d in DIRS.items():
            self.assertTrue((d / "SKILL.md").is_file(), f"{name}: masterplan/SKILL.md missing")
            for rel in FILES:
                self.assertTrue((d / rel).is_file(), f"{name}: {rel} missing")

    def test_bodies_and_files_identical(self):
        master = DIRS["claude"]
        for name, d in DIRS.items():
            self.assertEqual(body(d / "SKILL.md"), body(master / "SKILL.md"), f"{name}: SKILL.md body drifted")
            for rel in FILES:
                self.assertEqual(read(d / rel), read(master / rel), f"{name}: {rel} drifted")

    def test_no_license_file_so_sync_keeps_it(self):
        for name, d in DIRS.items():
            self.assertFalse(list(d.rglob("LICENSE*")), f"{name}: LICENSE file would make sync skip masterplan")

    def test_harness_neutral_skill_copy(self):
        text = read(DIRS["claude"] / "SKILL.md")
        for forbidden in (".claude/skills", ".gemini/config", ".codex/skills", ".config/opencode", ".hermes/"):
            self.assertNotIn(forbidden, text, f"SKILL.md must stay harness-neutral: found {forbidden}")

    def test_stands_alone_without_the_skills_it_replaces(self):
        for p in DIRS["claude"].rglob("*.md"):
            self.assertNotRegex(read(p), r"(?<![\w/])/(vision|codebase)\b|`codebase-design`", f"{p.name} still needs another skill")


if __name__ == "__main__":
    unittest.main()
