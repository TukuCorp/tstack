"""PreToolUse guard for the two gws rules in CLAUDE.md (Google Workspace).

- `gws auth login` replaces the whole scope grant, so a narrower login breaks other jobs: ask the user first.
- Scripts must call the native bin/gws.exe; the gws/gws.cmd shim breaks quoted queries and --json: deny.
A JSON permissionDecision on stdout carries the decision and reason; no output lets the call run.
"""
import json
import re
import sys

LOGIN = re.compile(r"(?:^|[\s;&|(])gws(?:\.cmd|\.exe)?\s+auth\s+login\b")
SCRIPT_EXT = (".py", ".ps1", ".psm1", ".js", ".mjs", ".ts", ".sh", ".cmd", ".bat")
SHIM = re.compile(
    r"""which\(\s*['"]gws(?:\.cmd)?['"]"""          # shutil.which("gws")
    r"""|[\[(,]\s*['"]gws(?:\.cmd)?['"]\s*[,\])]"""  # ["gws", ...] argv lists
    r"""|(?:^|[\s&;|])gws\.cmd\b""",                 # & gws.cmd ... in shell scripts
    re.MULTILINE)


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def main():
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    tool, inp = data.get("tool_name"), data.get("tool_input") or {}
    if tool in ("Bash", "PowerShell") and LOGIN.search(inp.get("command") or ""):
        decide("ask", "gws auth login replaces the whole scope grant (CLAUDE.md, Google Workspace). "
                      "Test access with a real API call first; log in only with every scope other jobs need.")
    elif tool in ("Write", "Edit") and (inp.get("file_path") or "").lower().endswith(SCRIPT_EXT):
        text = inp.get("content") or inp.get("new_string") or ""
        if SHIM.search(text):
            decide("deny", "Scripts call the native exe, not the gws/gws.cmd shim (CLAUDE.md, Google Workspace): "
                           "C:/Users/<USER>/AppData/Roaming/npm/node_modules/@googleworkspace/cli/bin/gws.exe "
                           "with an argument list.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
