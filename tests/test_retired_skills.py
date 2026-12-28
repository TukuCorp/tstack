"""Retired skills stay retired in all five harnesses: no folder, no reference (2026-12-28).

codebase, codebase-design, domain-modeling and vision moved into the masterplan skill and the global
rule files. grill-with-ui and brainstorm --ui went earlier (2026-12-05).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIRROR_ROOTS = ("claude", "agy", "codex", "opencode", "hermes")
RETIRED = {"codebase", "codebase-design", "domain-modeling", "vision", "grill-with-ui"}
# "codebase" and "vision" are also ordinary words and folder names, so only a slash command, a skill
# path or a skillOverrides entry counts for those two.
REFERENCE = re.compile(
    r"codebase-design|domain-modeling|grill-with-ui"
    r"|(?<![\w/.\-])/(?:codebase|vision)(?![\w/\-])"
    r"|skills[/\\](?:[\w-]+[/\\])?(?:codebase|vision)\b"
    r"|\"(?:codebase|vision)\": \"(?:off|on|name-only|user-invocable-only)\""
)
TEXT = {".md", ".py", ".sh", ".ps1", ".json", ".jsonc", ".toml", ".yaml", ".yml", ".js", ".ts", ".html"}


class RetiredSkillTests(unittest.TestCase):
    def test_no_retired_skill_folder(self):
        hits = [str(p.parent.relative_to(ROOT)) for root in MIRROR_ROOTS
                for p in (ROOT / root).rglob("SKILL.md") if p.parent.name in RETIRED]
        self.assertEqual(hits, [], "use masterplan; delete the live folder and run sync.py")

    def test_nothing_refers_to_a_retired_skill(self):
        hits = []
        for root in MIRROR_ROOTS:
            for p in (ROOT / root).rglob("*"):
                if not p.is_file() or p.suffix not in TEXT or RETIRED & set(p.relative_to(ROOT).parts):
                    continue
                for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if REFERENCE.search(line):
                        hits.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:90]}")
        self.assertEqual(hits, [], "point at masterplan instead:\n" + "\n".join(hits[:40]))

    def test_brainstorm_has_no_ui_flag(self):
        for root in MIRROR_ROOTS:
            for p in (ROOT / root).rglob("brainstorm/SKILL.md"):
                self.assertNotIn("--ui", p.read_text(encoding="utf-8"), f"{p}: still documents --ui")


if __name__ == "__main__":
    unittest.main()
