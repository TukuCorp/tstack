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
        # tstack's hermes/config.yaml mirrors a stale ~/.hermes copy, so check the live registration instead.
        hermes = shutil.which("hermes")
        if not hermes:
            self.skipTest("hermes not installed")
        out = subprocess.run([hermes, "hooks", "list"], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("agent-hooks/inline-script-guard.py", out)


if __name__ == "__main__":
    unittest.main()
