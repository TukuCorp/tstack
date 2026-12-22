"""Every opencode model the rule files and Codex memory name still exists.

2026-12-22: tinsel-alpha-free (build hand-off) and muse-spark-1.3-contributor (Codex memory) were gone and nothing noticed.
"""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ["claude/CLAUDE.md", "codex/AGENTS.md", "opencode/AGENTS.md", "agy/GEMINI.md", "codex/config.toml",
         *(f"{h}/skills/necro/SKILL.md" for h in ("claude", "codex", "opencode", "agy"))]
SLUG = re.compile(r"(?<![\w./@-])opencode(?:-go)?/[a-z0-9][\w.-]*\d[\w.-]*|(?<=-m )opencode/[\w.-]+")


class ModelTests(unittest.TestCase):
    def test_named_models_exist(self):
        exe = shutil.which("opencode")
        if not exe:
            self.skipTest("opencode not installed")
        out = subprocess.run([exe, "models"], capture_output=True, text=True, encoding="utf-8", timeout=120).stdout
        known = {line.strip() for line in out.splitlines() if line.startswith("opencode")}
        if not known:
            self.skipTest("opencode lists no models (offline or signed out)")
        named = {(rel, m.rstrip(".")) for rel in FILES
                 for m in SLUG.findall((ROOT / rel).read_text(encoding="utf-8"))}
        self.assertTrue(named, "no model slugs found; the pattern or the rule files changed")
        self.assertEqual(sorted(n for n in named if n[1] not in known), [], "replace these retired models")


if __name__ == "__main__":
    unittest.main()
