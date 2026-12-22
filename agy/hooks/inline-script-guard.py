"""agy PreToolUse guard (run_command): block long inline interpreter scripts and destructive git.

GEMINI.md "Shell on Windows" says to write any script longer than a few lines with write_file and run the file.
/reflect 2026-11-25 found agy inlining multi-line python -c scripts; Claude Code and Codex have the same guard.
agy contract: JSON on stdin (toolCall.args.CommandLine); stdout {"decision": "deny", "reason": ...} blocks the call.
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
# PowerShell 5.1 mangles quotes in native-exe arguments, so any multi-line or \"-escaped python -c / node -e
# breaks whatever its length (/reflect 2026-12-10: 4 agy sessions), and so does gws --params '{...}' (2 sessions).
GWS_SQ_JSON = re.compile(r"\bgws(?:\.exe|\.cmd)?\b[^\n]*--(?:params|json)\s+'\{")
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


def reason_for(cmd):
    if DESTRUCTIVE.search(COMMIT_MSG.sub("", cmd)):
        return DESTRUCTIVE_REASON
    if INLINE[1].search(cmd) and ("\n" in cmd or '\\"' in cmd):
        return ("Blocked: python -c / node -e with a newline or \\\" breaks in PowerShell 5.1. Per GEMINI.md (Shell on "
                "Windows), write it with write_file and run the file (python -X utf8 C:/.../script.py).")
    if cmd.count("\n") + 1 > MAX_LINES and any(p.search(cmd) for p in INLINE):
        return (f"Blocked: inline interpreter script over {MAX_LINES} lines. Per GEMINI.md (Shell on Windows), write it to a "
                "scratch file with write_file and run that file (python -X utf8 C:/.../script.py).")
    if GWS_SQ_JSON.search(cmd):
        return ("Blocked: PowerShell 5.1 strips the double quotes inside '{...}' passed to gws.exe. Write a Python script "
                "that calls the native gws.exe with an argument list and json.dumps (GEMINI.md, Google Workspace).")
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        data = {}
    call = data.get("toolCall") or {}
    cmd = (call.get("args") or {}).get("CommandLine") or ""
    reason = reason_for(cmd) if isinstance(cmd, str) else None
    if not reason:
        return 0  # no output = no decision; agy reads "{}" as deny
    print(json.dumps({"decision": "deny", "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
