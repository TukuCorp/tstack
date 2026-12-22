"""Hermes pre_tool_call guard (terminal): block long inline interpreter scripts and destructive git.

Port of the Claude Code, agy and Codex guards. Rule: write any script longer than a few lines with write_file
and run the file, because inline heredoc and -c scripts break on quotes (/reflect 2026-12-21).
Hermes contract: JSON on stdin (tool_name, tool_input.command); exit 2 blocks and stderr becomes the reason.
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


def main():
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if data.get("tool_name") != "terminal":
        return 0
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if isinstance(cmd, str) and DESTRUCTIVE.search(COMMIT_MSG.sub("", cmd)):
        sys.stderr.write(DESTRUCTIVE_REASON + "\n")
        return 2
    if not isinstance(cmd, str) or cmd.count("\n") + 1 <= MAX_LINES or not any(p.search(cmd) for p in INLINE):
        return 0
    sys.stderr.write(
        f"Blocked: inline interpreter script over {MAX_LINES} lines. Write it to a scratch file with write_file "
        "and run that file (python -X utf8 C:/.../script.py).\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
