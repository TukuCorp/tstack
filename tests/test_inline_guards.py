"""Hermes inline-script guard (ported from the Claude Code, agy and Codex guards).

/reflect 2026-12-21: Hermes had no guard. OpenCode 2.6's plugin API has no pre-tool hook, so it has none either.
These tests run the mirrored copy against real hook payloads.
"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERMES_GUARD = ROOT / "hermes" / "agent-hooks" / "inline-script-guard.py"
LONG = "python -c \"\n" + "\n".join(f"x{i} = {i}" for i in range(10)) + "\nprint(x9)\""
OK = "python -X utf8 C:/tmp/script.py"


def run_hermes(cmd, tool="terminal"):
    payload = {"hook_event_name": "pre_tool_call", "tool_name": tool, "tool_input": {"command": cmd}}
    return subprocess.run([sys.executable, str(HERMES_GUARD)], input=json.dumps(payload),
                          capture_output=True, text=True, timeout=20)


class HermesGuardTests(unittest.TestCase):
    def test_blocks_long_inline_script_with_exit_2(self):
        r = run_hermes(LONG)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("scratch file", r.stderr)

    def test_allows_script_file_and_other_tools(self):
        self.assertEqual(run_hermes(OK).returncode, 0)
        self.assertEqual(run_hermes(LONG, tool="write_file").returncode, 0)

    def test_live_hermes_registers_hook(self):
        hermes = shutil.which("hermes")
        if not hermes:
            self.skipTest("hermes not installed")
        out = subprocess.run([hermes, "hooks", "list"], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("agent-hooks/inline-script-guard.py", out)


DESTRUCTIVE = ["git reset --hard HEAD~1", "git -C C:/x reset --hard", "git clean -fdx", "git stash drop",
               "git stash clear", "git checkout -- .", "git push --force origin main", "git push origin main -f",
               "cd x && git clean -df", "git checkout .", "git checkout -f main", "git restore .", "git switch -f main",
               "git push origin +main", "git push -uf origin main", "git push --mirror", 'git push "--force"',
               'git reset "--hard"', "git --work-tree C:/x reset --hard"]
HARMLESS = ["git reset HEAD a.txt", "git clean -n", "git stash", "git checkout main", "git push origin main",
            "git push --force-with-lease origin topic", 'git commit -m "never git reset --hard here"', "git restore --staged a.txt",
            "git checkout -b fix", "git push -u origin topic", "git switch main", OK]


class DestructiveGitTests(unittest.TestCase):
    """Codex, agy and Hermes run without approvals, so their guards deny git commands that destroy work.

    This catches accidents, not a determined bypass.

    Claude Code does the same with permissions.deny in settings.json.
    """

    def denied(self, harness, cmd):
        if harness == "hermes":
            return run_hermes(cmd).returncode == 2
        payload = ({"tool_name": "Bash", "tool_input": {"command": cmd}} if harness == "codex"
                   else {"toolCall": {"args": {"CommandLine": cmd}}})
        r = subprocess.run([sys.executable, str(ROOT / harness / "hooks/inline-script-guard.py")],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return '"deny"' in r.stdout

    def test_denies_destructive_git(self):
        self.assertEqual([(h, c) for h in ("codex", "agy", "hermes") for c in DESTRUCTIVE if not self.denied(h, c)], [])

    def test_allows_everyday_git(self):
        self.assertEqual([(h, c) for h in ("codex", "agy", "hermes") for c in HARMLESS if self.denied(h, c)], [])


if __name__ == "__main__":
    unittest.main()
