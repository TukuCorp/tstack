"""End-to-end tests for /masterplan against a fixture git repository.

Tests run the mirrored copy in claude/skills/masterplan/scripts/cli.py.
Covers:
- Run 1: all 8 sections, inline SVGs, Python+JS import edges, draft vision, zero self-citations
- Run 2: in-place update, new facts, 'Done since last run' visible (not collapsed yet),
  missing path auto-archived, removed lesson archived (nothing lost)
- Run 3: tasks from 'Done since last run' collapse into <details class="obsolete">,
  resurrected path returns to active, approved VISION.md replaces draft
- Safety: HTML escaping, href allowlist (relative + http/https only), corrupt state fails cleanly,
  non-UTF-8 file and commitless repo without activeContext.md/lessons.md do not crash
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "claude" / "skills" / "masterplan" / "scripts" / "cli.py"


def run_git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return res.stdout.strip()


def run_cli(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(CLI), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=check,
    )


def init_fixture_repo(repo: Path) -> None:
    run_git(repo, "init")
    run_git(repo, "config", "user.email", "dev@example.com")
    run_git(repo, "config", "user.name", "Fixture Dev")

    (repo / "README.md").write_text(
        "# Lantern\n\nA small task runner for local build pipelines.\n"
        "Reference: [Python docs](https://docs.python.org/3/).\n",
        encoding="utf-8",
    )
    (repo / "AGENTS.md").write_text(
        "# Lantern\n\nRun `pytest` before committing.\n",
        encoding="utf-8",
    )
    (repo / "src" / "core").mkdir(parents=True)
    (repo / "src" / "core" / "engine.py").write_text(
        "from src.util import helpers\n\ndef run_job(name):\n    return helpers.clean(name)\n",
        encoding="utf-8",
    )
    (repo / "src" / "util").mkdir(parents=True)
    (repo / "src" / "util" / "helpers.py").write_text(
        "def clean(text):\n    return text.strip()\n",
        encoding="utf-8",
    )
    (repo / "web").mkdir(parents=True)
    (repo / "web" / "app.ts").write_text(
        "import { format } from './fmt';\nexport const title = format('lantern');\n",
        encoding="utf-8",
    )
    (repo / "web" / "fmt.ts").write_text(
        "export function format(s: string) { return s.toUpperCase(); }\n",
        encoding="utf-8",
    )
    (repo / "legacy").mkdir(parents=True)
    (repo / "legacy" / "old_runner.py").write_text("def legacy(): pass\n", encoding="utf-8")

    (repo / "skills" / "lint-check").mkdir(parents=True)
    (repo / "skills" / "lint-check" / "SKILL.md").write_text(
        "---\nname: lint-check\ndescription: Check style rules.\n---\n# Lint Check\n",
        encoding="utf-8",
    )
    (repo / "research").mkdir(parents=True)
    (repo / "research" / "2026-10-01_pipelines.md").write_text(
        "# Pipeline Notes\n\nCompare Make and Ninja.\n",
        encoding="utf-8",
    )
    (repo / "reports").mkdir(parents=True)
    (repo / "reports" / "baseline.html").write_text(
        "<!doctype html><title>Baseline</title><p>ok</p>",
        encoding="utf-8",
    )
    (repo / "activeContext.md").write_text(
        "# Active Context\n\n## 2026-10-05 Build Runner\n"
        "- [ ] Add parallel step execution\n"
        "- [ ] Write retry backoff\n",
        encoding="utf-8",
    )
    (repo / "lessons.md").write_text(
        "# Lessons\n\n"
        "- **Stale lock file:** Clear dead PID locks before starting.\n"
        "- **Silent timeout:** Always log child process exit code.\n",
        encoding="utf-8",
    )
    # Non-UTF-8 binary/latin1 file to prove scanner does not crash
    (repo / "src" / "util" / "bad_encoding.txt").write_bytes(b"\xff\xfe\x80invalid\x99")

    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "Initial Lantern fixture")


class MasterplanE2ETests(unittest.TestCase):
    def test_three_runs_lifecycle_obsolescence_and_resurrection(self):
        self.assertTrue(CLI.is_file(), f"missing CLI script: {CLI}")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "lantern"
            repo.mkdir()
            init_fixture_repo(repo)

            out_html = repo / "reports" / "masterplan.html"
            state_path = repo / "reports" / "masterplan.state.json"

            # --- RUN 1 ---
            r1_scan = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r1_scan.returncode, 0, r1_scan.stderr)
            self.assertTrue(state_path.is_file())

            # Inject agent narrative including XSS attempt & javascript: URL to test escaping/allowlist
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["narrative"]["project_summary"] = "Lantern runs local builds <script>alert(1)</script>."
            state["narrative"]["research_notes"] = [
                {
                    "title": "Python Docs",
                    "url": "https://docs.python.org/3/",
                    "takeaway": "Standard library reference.",
                },
                {
                    "title": "Bad Link",
                    "url": "javascript:alert(1)",
                    "takeaway": "Must be stripped.",
                },
            ]
            state["narrative"]["improvements"] = [
                {
                    "id": "imp-1",
                    "title": "Deepen the runner interface",
                    "files": ["src/core/engine.py", "src/util/helpers.py"],
                    "problem": "Shallow wrapper leaks helper details across the seam.",
                    "solution": "Expose one run_job interface with locality inside core.",
                    "strength": "Strong",
                    "enforcement": "test",
                    "enforcement_detail": "Integration test through run_job",
                    "before_ratio": 80,
                    "after_ratio": 25,
                }
            ]
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

            r1_render = run_cli("render", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r1_render.returncode, 0, r1_render.stderr)
            self.assertTrue(out_html.is_file())

            html1 = out_html.read_text(encoding="utf-8")
            # All 8 sections present
            for sec_id in (
                'id="structure"',
                'id="workflow"',
                'id="progress"',
                'id="research"',
                'id="vision"',
                'id="improvements"',
                'id="sources"',
            ):
                self.assertIn(sec_id, html1, f"missing section {sec_id}")
            self.assertIn("<svg", html1)
            # Escaping & URL allowlist
            self.assertNotIn("<script>alert(1)</script>", html1)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html1)
            self.assertNotIn('href="javascript:alert(1)"', html1)
            self.assertIn('href="https://docs.python.org/3/"', html1)
            # Vision is draft with /vision pointer
            self.assertIn("Draft", html1)
            self.assertIn("/vision", html1)
            # Zero self-citations in Sources
            sources_part = html1.split('id="sources"', 1)[1]
            self.assertNotIn("masterplan.state.json", sources_part)
            self.assertNotIn("masterplan.html", sources_part)

            # --- MUTATIONS BEFORE RUN 2 ---
            # 1) Complete one activeContext task, add a new open task
            (repo / "activeContext.md").write_text(
                "# Active Context\n\n## 2026-10-05 Build Runner\n"
                "- [x] Add parallel step execution\n"
                "- [ ] Write retry backoff\n"
                "- [ ] Emit JSON timing log\n",
                encoding="utf-8",
            )
            # 2) Remove one lesson from lessons.md (must be archived, not lost!)
            (repo / "lessons.md").write_text(
                "# Lessons\n\n"
                "- **Silent timeout:** Always log child process exit code.\n",
                encoding="utf-8",
            )
            # 3) Delete legacy module file
            (repo / "legacy" / "old_runner.py").unlink()
            (repo / "legacy").rmdir()
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-m", "Complete parallel step and drop legacy runner")

            # --- RUN 2 ---
            r2_scan = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r2_scan.returncode, 0, r2_scan.stderr)
            r2_render = run_cli("render", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r2_render.returncode, 0, r2_render.stderr)

            html2 = out_html.read_text(encoding="utf-8")
            # New facts visible
            self.assertIn("Emit JSON timing log", html2)
            # Rule 2: completed task shows under "Done since last run", NOT collapsed yet
            self.assertIn("Done since last run", html2)
            self.assertIn("Add parallel step execution", html2)
            # Verify it is NOT inside <details class="obsolete"> yet
            obsolete_blocks_r2 = re.findall(
                r'<details class="obsolete">.*?</details>', html2, flags=re.S
            )
            self.assertFalse(
                any("Add parallel step execution" in b for b in obsolete_blocks_r2),
                "Task completed since last run should not be collapsed yet on Run 2",
            )
            # Rule 3 & 4: deleted module and removed lesson ARE archived in <details class="obsolete">
            self.assertTrue(
                any("legacy" in b for b in obsolete_blocks_r2),
                "Removed module 'legacy' should be collapsed in obsolete drawer",
            )
            self.assertTrue(
                any("Stale lock file" in b for b in obsolete_blocks_r2),
                "Removed lesson 'Stale lock file' must be preserved in obsolete drawer",
            )

            # --- MUTATIONS BEFORE RUN 3 ---
            # 1) Resurrect legacy/old_runner.py
            (repo / "legacy").mkdir()
            (repo / "legacy" / "old_runner.py").write_text("def legacy(): return 1\n", encoding="utf-8")
            # 2) Add author-approved VISION.md
            (repo / "VISION.md").write_text(
                "# Vision\n\n"
                "<!-- vision: author-approved 2026-10-10 -->\n\n"
                "`lantern` exists so that local builds stay fast and predictable.\n\n"
                "## Principles\n\n"
                "Every step runs locally without external daemons.\n\n"
                "## Scope\n\n"
                "It is not a hosted CI service.\n"
                "A change aligns when it speeds up local builds.\n"
                "A change should be resisted when it adds cloud dependencies.\n",
                encoding="utf-8",
            )
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-m", "Approve vision and restore legacy runner")

            # --- RUN 3 ---
            r3_scan = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r3_scan.returncode, 0, r3_scan.stderr)
            r3_render = run_cli("render", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r3_render.returncode, 0, r3_render.stderr)

            html3 = out_html.read_text(encoding="utf-8")
            obsolete_blocks_r3 = re.findall(
                r'<details class="obsolete">.*?</details>', html3, flags=re.S
            )
            # Rule 2: task from Run 2's "Done since last run" now collapses on Run 3
            self.assertTrue(
                any("Add parallel step execution" in b for b in obsolete_blocks_r3),
                "Task completed before previous run must collapse on Run 3",
            )
            # Rule 3: resurrected 'legacy' is active again, not in obsolete
            self.assertFalse(
                any("legacy" in b for b in obsolete_blocks_r3),
                "Resurrected module 'legacy' must become active again",
            )
            # Rule 3 & 8: approved VISION.md replaces draft
            self.assertIn("Approved", html3)
            self.assertIn("local builds stay fast and predictable", html3)
            self.assertTrue(
                any("Draft vision" in b or "draft" in b.lower() for b in obsolete_blocks_r3),
                "Superseded draft vision should collapse into obsolete drawer",
            )

    def test_corrupt_state_fails_without_overwriting(self):
        self.assertTrue(CLI.is_file(), f"missing CLI script: {CLI}")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "broken"
            repo.mkdir()
            (repo / "README.md").write_text("# Broken\n", encoding="utf-8")
            out_html = repo / "reports" / "masterplan.html"
            state_path = repo / "reports" / "masterplan.state.json"
            state_path.parent.mkdir(parents=True)
            corrupt = "{not valid json!!!"
            state_path.write_text(corrupt, encoding="utf-8")

            res = run_cli("scan", "--repo", str(repo), "--out", str(out_html), check=False)
            self.assertNotEqual(res.returncode, 0, "Corrupt state file must fail")
            self.assertIn("corrupt", (res.stderr + res.stdout).lower())
            self.assertEqual(state_path.read_text(encoding="utf-8"), corrupt)

    def test_minimal_commitless_repo_does_not_crash(self):
        self.assertTrue(CLI.is_file(), f"missing CLI script: {CLI}")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "empty_git"
            repo.mkdir()
            run_git(repo, "init")
            (repo / "app.py").write_text("print('hi')\n", encoding="utf-8")
            out_html = repo / "reports" / "masterplan.html"

            r_scan = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r_scan.returncode, 0, r_scan.stderr)
            r_render = run_cli("render", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r_render.returncode, 0, r_render.stderr)

            html = out_html.read_text(encoding="utf-8")
            self.assertIn("activeContext.md", html)
            self.assertIn("lessons.md", html)

    def test_user_answers_persisted_and_marked_confirmed_vs_guess(self):
        self.assertTrue(CLI.is_file(), f"missing CLI script: {CLI}")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "compass"
            repo.mkdir()
            init_fixture_repo(repo)
            out_html = repo / "reports" / "masterplan.html"
            state_path = repo / "reports" / "masterplan.state.json"

            # Run 1 scan initializes user_answers list
            r1 = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r1.returncode, 0, r1.stderr)
            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertIn("user_answers", state)
            self.assertEqual(state["user_answers"], [])

            # Save one confirmed answer and one unattended guess
            state["user_answers"] = [
                {
                    "id": "Q1",
                    "topic": "priorities",
                    "question": "Top priority for next month?",
                    "answer": "Speed up local runner retries.",
                    "status": "confirmed",
                    "date": "2026-12-20",
                },
                {
                    "id": "Q2",
                    "topic": "vision",
                    "question": "Keep single-machine scope?",
                    "answer": "Stay local-only, no cloud daemon.",
                    "status": "guess",
                    "date": "2026-12-20",
                },
            ]
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

            r1_render = run_cli("render", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r1_render.returncode, 0, r1_render.stderr)
            html1 = out_html.read_text(encoding="utf-8")

            # Confirmed and Guess marks both appear, and vision is STILL Draft (not Approved)
            self.assertIn("Speed up local runner retries.", html1)
            self.assertIn("Confirmed", html1)
            self.assertIn("Guess", html1)
            self.assertIn("Draft (unapproved)", html1)
            self.assertNotIn('<span class="chip chip-ok">Approved</span>', html1)

            # Run 2 scan preserves saved user_answers so they are not re-asked
            r2 = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r2.returncode, 0, r2.stderr)
            state2 = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(len(state2.get("user_answers", [])), 2)
            self.assertEqual(state2["user_answers"][0]["answer"], "Speed up local runner retries.")

    def test_review_fixes_r2_through_r12(self):
        self.assertTrue(CLI.is_file(), f"missing CLI script: {CLI}")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "revfix"
            repo.mkdir()
            run_git(repo, "init")
            run_git(repo, "config", "user.email", "dev@example.com")
            run_git(repo, "config", "user.name", "Fixture Dev")

            # R2: git-ignored secret file must stay out, but git-ignored reports/ must stay in
            (repo / ".gitignore").write_text("secret/\nreports/\n", encoding="utf-8")
            (repo / "secret").mkdir()
            (repo / "secret" / "private_notes.py").write_text("SECRET = 1\n", encoding="utf-8")
            (repo / "secret" / "SKILL.md").write_text("---\nname: hush\ndescription: private\n---\n", encoding="utf-8")
            (repo / "reports").mkdir()
            (repo / "reports" / "ignored_report.html").write_text("<p>ok</p>", encoding="utf-8")
            (repo / "research").mkdir()
            (repo / "research" / "old_brief.md").write_text("# Old Brief\n", encoding="utf-8")
            (repo / "core").mkdir()
            (repo / "core" / "app.py").write_text("x = 1\n", encoding="utf-8")

            # R6: CRLF + folded YAML description
            (repo / "skills" / "folded").mkdir(parents=True)
            (repo / "skills" / "folded" / "SKILL.md").write_bytes(
                b"---\r\nname: folded-skill\r\ndescription: >\r\n  First folded line\r\n  second folded line.\r\n---\r\n# Body\r\n"
            )
            # R5: 14 lessons (all must be reachable, none silently dropped)
            (repo / "lessons.md").write_text(
                "\n".join(f"- lesson item {i}" for i in range(1, 15)) + "\n",
                encoding="utf-8",
            )
            # R7: pre-existing done task on Run 1 + duplicate task names in different sections
            (repo / "activeContext.md").write_text(
                "## Alpha\n- [ ] write docs\n- [x] ancient task\n## Beta\n- [ ] write docs\n",
                encoding="utf-8",
            )
            run_git(repo, "add", ".")
            run_git(repo, "commit", "-m", "Init revfix")

            out_html = repo / "reports" / "masterplan.html"
            state_path = repo / "reports" / "masterplan.state.json"

            r1 = run_cli("scan", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r1.returncode, 0, r1.stderr)
            state_text = state_path.read_text(encoding="utf-8")
            # R2: ignored secret excluded, ignored reports/ included
            self.assertNotIn("private_notes", state_text)
            self.assertNotIn("hush", state_text)
            self.assertIn("ignored_report.html", state_text)

            state = json.loads(state_text)
            # R9: literal {{SOURCES}} in narrative must not expand
            state["narrative"]["project_summary"] = "Check literal {{SOURCES}} token."
            # R4 + R8: improvements with named boxes + agent-archived research/lesson/improvement
            state["narrative"]["improvements"] = [
                {
                    "id": "imp-active",
                    "title": "Deepen app",
                    "files": ["core/app.py"],
                    "problem": "Shallow entry.",
                    "solution": "Single module interface.",
                    "strength": "Strong",
                    "enforcement": "test",
                    "before": ["cli caller", "core/app.py"],
                    "after": {"module": "core.app", "internals": ["parser", "runner"]},
                },
                {
                    "id": "imp-done",
                    "title": "Old cleanup",
                    "files": ["core/app.py"],
                    "problem": "Old.",
                    "solution": "Fixed.",
                    "strength": "Strong",
                    "enforcement": "test",
                },
            ]
            state["narrative"]["agent_archived"] = [
                {"kind": "research", "key": "research/old_brief.md", "label": "old brief", "reason": "Superseded", "date": "2026-12-20"},
                {"kind": "lesson", "key": state["scan"]["lessons"]["items"][0]["key"], "label": "lesson item 1", "reason": "Resolved", "date": "2026-12-20"},
                {"kind": "improvement", "key": "imp-done", "label": "Old cleanup", "reason": "Merged in abc123", "date": "2026-12-20"},
            ]
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

            r1_render = run_cli("render", "--repo", str(repo), "--out", str(out_html))
            self.assertEqual(r1_render.returncode, 0, r1_render.stderr)
            html_out = out_html.read_text(encoding="utf-8")
            drawers = "".join(re.findall(r"<details.*?</details>", html_out, flags=re.S))
            visible = re.sub(r"<details.*?</details>", "", html_out, flags=re.S)

            # R6: folded CRLF description parsed cleanly
            self.assertIn("First folded line second folded line.", html_out)
            # R5: all 14 lessons reachable on page
            for i in range(1, 15):
                self.assertIn(f"lesson item {i}", html_out)
            # R7: ancient task is in closed drawer from Run 1
            self.assertIn("ancient task", drawers)
            self.assertNotIn("ancient task", visible)
            # R8: agent-archived research, lesson, improvement removed from active visible area
            self.assertNotIn("old_brief.md", visible)
            self.assertIn("old brief", drawers)
            self.assertNotIn("lesson item 1<", visible)
            self.assertIn("lesson item 1", drawers)
            self.assertNotIn("Old cleanup", visible)
            self.assertIn("Old cleanup", drawers)
            # R9: {{SOURCES}} not expanded inside summary
            self.assertIn("Check literal {{SOURCES}} token.", visible)
            self.assertLessEqual(html_out.count('class="sources"'), 1)
            # R4: named boxes rendered (no invented ratio text)
            self.assertIn("cli caller", visible)
            self.assertIn("core.app", visible)


if __name__ == "__main__":
    unittest.main()
