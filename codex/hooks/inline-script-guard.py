"""Codex PreToolUse guard (shell): block long inline interpreter scripts and destructive git.

AGENTS.md "Shell on Windows" says to write any script longer than a few lines with apply_patch and run the file.
/reflect 2026-11-25 found 4 Codex sessions losing calls to inline node/python quoting and backticks.
A JSON permissionDecision "deny" on stdout blocks the call and sends the reason to the model.
"""
import json
import re
import sys

MAX_LINES = 8  # "a few lines": short one-off snippets stay allowed
INTERP = r"\b(?:python3?|py|node)(?:\.exe)?\b"
INLINE = [
    re.compile(INTERP + r"[^\n|;&]*<<-?\s*['\"]?\w+"),        # python - <<'EOF'
    re.compile(INTERP + r"[^\n|;&]*\s-[ce]\s"),               # python -c "...", node -e "..."
    re.compile(r"['\"]@\s*\|\s*(?:&\s*)?" + INTERP),           # @' ... '@ | python -
]
# git commands that destroy uncommitted or published work; this harness runs without approvals (2026-12-22).
# Catches accidents, not a determined bypass. Commit messages are dropped first, so they may quote these commands.
COMMIT_MSG = re.compile(r"\s(?:-m|--message)[ =]?(?:\"(?:[^\"\\]|\\.)*\"|'[^']*')")
DESTRUCTIVE = re.compile(
    r"\bgit(?:\.exe)?(?:\s+(?:-[Cc]|--work-tree|--git-dir)\s+(?:\"[^\"]*\"|'[^']*'|\S+)|\s+--?[\w-]+(?:=\S+)?)*\s+"
    r"(?:reset\b[^\n|;&]*\s[\"']?--hard\b|clean\s[^\n|;&]*-\w*f|stash\s+(?:drop|clear)\b"
    r"|checkout\s+(?:--\s|\.(?=\s|$))|(?:checkout|switch)\s[^\n|;&]*(?:-f|--force|--discard-changes)(?=\s|$)"
    r"|restore\s(?![^\n|;&]*--staged)|push\b[^\n|;&]*\s(?:[\"']?(?:--force|--mirror|-\w*f\w*)[\"']?(?=\s|$)|\+\S))")
DESTRUCTIVE_REASON = ("Blocked: this git command discards work that can't be recovered. Ask the user to run it, or use a "
                      "reversible route (git stash, a backup branch, --force-with-lease).")


def command_of(data):
    inp = data.get("tool_input") or {}
    cmd = inp.get("command") if isinstance(inp, dict) else inp
    if isinstance(cmd, list):  # argv form, e.g. ["powershell.exe", "-Command", "..."]
        cmd = " ".join(str(c) for c in cmd)
    return cmd if isinstance(cmd, str) else ""


def deny(reason):
    # Codex 0.167 treats exit 2 as a hook failure and runs the call anyway; only a JSON deny blocks it.
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    return 0


def main():
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    cmd = command_of(data)
    if DESTRUCTIVE.search(COMMIT_MSG.sub("", cmd)):
        return deny(DESTRUCTIVE_REASON)
    if cmd.count("\n") + 1 <= MAX_LINES or not any(p.search(cmd) for p in INLINE):
        return 0
    return deny(
        f"Blocked: inline interpreter script over {MAX_LINES} lines. Per AGENTS.md (Shell on Windows), write it to a "
        "scratch file with apply_patch (*** Add File: <path>, every line prefixed +) and run that file "
        "(python -X utf8 C:/.../script.py).")


if __name__ == "__main__":
    sys.exit(main())
