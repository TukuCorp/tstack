# Security notes

What this repo protects, for the agents that work on it and for anyone reading it.

## What matters

1. **Nothing private gets published.** The repo is public and is rebuilt from live config files that hold API keys, client names, email addresses and private folder paths. This is the main risk.
2. **Nothing unsafe gets restored.** `bootstrap.ps1` and `restore.py` write these files onto a new machine, and the agents then run the skills and hooks with broad permissions. A bad change here becomes code that runs there.

## Rules

- Change what is published only in `sync.py`: its exclude lists, sensitive keys and secret patterns. A new exclusion or pattern needs a case in `tests/test_sync.py`.
- Never edit a mirrored folder by hand or commit past a failed secret scan. Fix the live file or the filter, then sync again.
- Client names, account names and agent memory belong in the private wiki. Real values for placeholders stay in `.private/`, which git ignores.
- Read every script in a third-party skill before adding it. Its text and scripts are untrusted until then.
- The secret scan knows only the token shapes in `SECRET_PATTERNS`. A clean scan doesn't prove that a new kind of file is safe, so read the first sync of any new source.

## Not a risk

- Tool names, model names, prompts, skill text, keybindings and public GitHub links. Publishing these is the point of the repo.
- Placeholders such as `<REDACTED>`, `<EMAIL>` and `<USER>`.
- Local-only servers on `127.0.0.1` named in the skills.

## If something leaks

1. Revoke or change the secret first. Deleting the file is not enough: GitHub can still serve old commits by their ID.
2. Add the pattern or exclusion to `sync.py` with a test.
3. Then remove it from the current files. Rewriting the history needs the owner's approval.

To report a problem, open an issue that names the file and line, without copying the secret.

The full list of what is left out is in the [README](../README.md#what-is-never-published).
