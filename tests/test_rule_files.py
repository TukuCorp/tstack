"""Global agent rule files stay short and calm: current models over-apply shouted or old-model rules."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULE_FILES = ["claude/CLAUDE.md", "opencode/AGENTS.md", "codex/AGENTS.md", "agy/GEMINI.md"]
MAX_LINES = 100
# Shouting markers and habits written for older models (see the 2026-11-12 activeContext section).
SHOUTING = re.compile(r"\b(IMPORTANT|MUST|NEVER|ALWAYS|CRITICAL|EXTREMELY)\b")
OLD_MODEL_HABITS = re.compile(r"no laziness|don't be lazy|think harder|ultrathink", re.IGNORECASE)


class RuleFileTests(unittest.TestCase):
    def test_rule_files_within_line_budget(self):
        for rel in RULE_FILES:
            count = len((ROOT / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(count, MAX_LINES, f"{rel}: {count} lines; move detail into skills")

    def test_rule_files_have_no_shouting_or_old_model_habits(self):
        hits = []
        for rel in RULE_FILES:
            for n, line in enumerate((ROOT / rel).read_text(encoding="utf-8").splitlines(), 1):
                if SHOUTING.search(line) or OLD_MODEL_HABITS.search(line):
                    hits.append(f"{rel}:{n}: {line.strip()[:80]}")
        self.assertEqual(hits, [], "state rules plainly; enforce must-nevers with hooks instead")

    def test_rule_files_size_work_in_agent_units(self):
        missing = [rel for rel in RULE_FILES if "## Estimates" not in (ROOT / rel).read_text(encoding="utf-8")]
        self.assertEqual(missing, [], "each rule file needs the agent-unit Estimates section")

    def test_google_edits_keep_my_name(self):
        # Google labels Drive-connector edits "Agent for ..."; gws edits show only the user (tested 2026-12-23).
        sections = {}
        for rel in RULE_FILES:
            text = (ROOT / rel).read_text(encoding="utf-8")
            sections[rel] = re.search(r"^## Google Workspace\n.*?(?=^## |\Z)", text, re.M | re.S).group().strip()
        self.assertIn("`gws` also keeps my name on the work", sections[RULE_FILES[0]])
        self.assertEqual(len(set(sections.values())), 1, "Google Workspace section differs between rule files")

    def test_module_design_rules_match(self):
        # Moved here from the retired codebase-design and domain-modeling skills (2026-12-28).
        for name in ("Module design", "Enforce design rules", "Domain terms"):
            found = {rel: re.findall(rf"^- \*\*{name}:\*\* .+$", (ROOT / rel).read_text(encoding="utf-8"), re.M)
                     for rel in RULE_FILES}
            self.assertEqual({rel: len(v) for rel, v in found.items()}, dict.fromkeys(RULE_FILES, 1), name)
            self.assertEqual(len({v[0] for v in found.values()}), 1, f"{name} differs between rule files")

    def test_agy_rules_contain_codex(self):
        # agy (~/.gemini/GEMINI.md) carries every Codex rule verbatim, in any section, plus the
        # Claude Code workflow sections and its own rules; a Codex rule edit must be copied into agy too.
        agy = (ROOT / "agy/GEMINI.md").read_text(encoding="utf-8").splitlines()
        # Self-paths and file-writing tools differ by design: each harness names its own.
        codex = (ROOT / "codex/AGENTS.md").read_text(encoding="utf-8").replace(
            "/.codex/skills/", "/.gemini/config/skills/").replace(
            "`apply_patch` (`*** Add File: <path>`, every content line prefixed `+`)", "`write_file`")
        missing = [line for line in codex.splitlines() if line.strip() and line not in agy]
        self.assertEqual(missing, [], "agy/GEMINI.md lost or changed these Codex rules")
        for heading in ("## Initialization", "## Debugging Rules", "## Task Management", "## Subagents"):
            self.assertIn(heading, agy)


if __name__ == "__main__":
    unittest.main()
