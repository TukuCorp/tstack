"""Integration tests for gws-guard.py: feed real hook payloads on stdin, check the decision.

Run: python -X utf8 -m pytest C:/Users/<USER>/.claude/hooks/test_gws_guard.py
"""
import json
import subprocess
import sys
from pathlib import Path

GUARD = Path(__file__).with_name("gws-guard.py")


def run(tool, **tool_input):
    payload = {"tool_name": tool, "tool_input": tool_input}
    r = subprocess.run([sys.executable, "-X", "utf8", str(GUARD)], input=json.dumps(payload),
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else None


def test_asks_before_gws_auth_login():
    assert run("Bash", command="gws auth login --scopes drive") == "ask"
    assert run("PowerShell", command="cd x; gws auth login") == "ask"


def test_allows_other_gws_commands():
    assert run("Bash", command="gws drive files list --params '{\"pageSize\": 1}'") is None
    assert run("Bash", command="gws auth status") is None


def test_denies_script_calling_the_shim():
    assert run("Write", file_path="C:/x/job.py", content='import subprocess\nsubprocess.run(["gws", "drive"])\n') == "deny"
    assert run("Write", file_path="C:/x/job.py", content='GWS = shutil.which("gws")\n') == "deny"
    assert run("Edit", file_path="C:/x/run.ps1", old_string="a", new_string="& gws.cmd drive files list") == "deny"


def test_allows_native_exe_and_non_scripts():
    exe = "C:/Users/<USER>/AppData/Roaming/npm/node_modules/@googleworkspace/cli/bin/gws.exe"
    assert run("Write", file_path="C:/x/job.py", content=f'subprocess.run(["{exe}", "drive"])\n') is None
    assert run("Write", file_path="C:/x/notes.md", content='run ["gws", "drive"] by hand\n') is None


def test_ignores_bad_input():
    r = subprocess.run([sys.executable, str(GUARD)], input="not json", capture_output=True, text=True)
    assert r.returncode == 0 and not r.stdout.strip()
