#!/usr/bin/env python3
"""Unit tests for check_catalog.py (Tier 1 structural + Tier 2 routing checks)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import check_catalog  # noqa: E402


def write_skill(root: Path, slug: str, frontmatter: str, body: str, extras: dict[str, str] | None = None) -> Path:
    skill_dir = root / slug
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill_md = skill_dir / "SKILL.md"
    skill_md.write_text(f"---\n{frontmatter.strip()}\n---\n\n{body}\n", encoding="utf-8")
    for rel, content in (extras or {}).items():
        p = skill_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return skill_md


class CheckCatalogTests(unittest.TestCase):
    def test_structural_checks_pass_for_valid_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(
                root,
                "alpha-tool",
                "name: alpha-tool\ndescription: Audit database schemas and migrations when the user asks to inspect tables or indexes.",
                "Read `references/guide.md` and run `scripts/run.py`.",
                {"references/guide.md": "# Guide\n", "scripts/run.py": "print('ok')\n"},
            )
            result = check_catalog.check_skills_dir(root)
            self.assertEqual(result["structural_issues"], [])
            self.assertEqual(result["description_collisions"], [])
            self.assertEqual(result["weak_descriptions"], [])

    def test_detects_name_slug_mismatch_and_broken_reference_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(
                root,
                "my-skill",
                "name: wrong-name\ndescription: Use when the user asks to verify spreadsheets and formulas.",
                "See `references/missing.md` and `scripts/nope.py` and `references/present.md`.",
                {"references/present.md": "ok\n"},
            )
            result = check_catalog.check_skills_dir(root)
            kinds = {issue["kind"] for issue in result["structural_issues"]}
            self.assertIn("name_mismatch", kinds)
            self.assertIn("broken_link", kinds)
            broken = [i["detail"] for i in result["structural_issues"] if i["kind"] == "broken_link"]
            self.assertEqual(sorted(broken), ["references/missing.md", "scripts/nope.py"])

    def test_ignores_template_placeholders_in_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(
                root,
                "templated",
                "name: templated\ndescription: Use when the user asks to run dynamic workflow steps.",
                "Load `references/<step>/process.md` and `scorers/*.md` and `scripts/$NAME.py`.",
            )
            result = check_catalog.check_skills_dir(root)
            self.assertEqual(result["structural_issues"], [])

    def test_detects_description_collision_via_tfidf_cosine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(
                root,
                "review-diff",
                "name: review-diff\ndescription: Review pull request diffs for bugs, edge cases, and code quality before merging.",
                "# Review diff",
            )
            write_skill(
                root,
                "pr-audit",
                "name: pr-audit\ndescription: Audit pull request diffs for bugs, edge cases, and code quality prior to merge.",
                "# PR audit",
            )
            write_skill(
                root,
                "calendar-sync",
                "name: calendar-sync\ndescription: Sync Google Calendar meetings, invites, and reminders from the command line.",
                "# Calendar sync",
            )
            result = check_catalog.check_skills_dir(root, collision_threshold=0.35)
            pairs = [(c["skill_a"], c["skill_b"]) for c in result["description_collisions"]]
            self.assertIn(("pr-audit", "review-diff"), pairs)
            self.assertEqual(len(pairs), 1)
            self.assertGreaterEqual(result["description_collisions"][0]["similarity"], 0.35)

    def test_detects_weak_short_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(
                root,
                "vague",
                "name: vague\ndescription: Helper tool.",
                "# Vague",
            )
            result = check_catalog.check_skills_dir(root)
            self.assertEqual(len(result["weak_descriptions"]), 1)
            self.assertEqual(result["weak_descriptions"][0]["skill"], "vague")

    def test_cli_reads_inventory_json_under_python_isolated_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            s1 = write_skill(
                root,
                "one",
                "name: one\ndescription: Build charts and dashboards from CSV spreadsheets when asked to visualize data.",
                "See `references/missing.md`.",
            )
            inv = root / "inventory.json"
            inv.write_text(json.dumps({"skills": [{"name": "one", "path": str(s1)}]}), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-I", str(SCRIPT_DIR / "check_catalog.py"), "--inventory", str(inv)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["skills_checked"], 1)
            self.assertEqual(len(payload["structural_issues"]), 1)


if __name__ == "__main__":
    unittest.main()
