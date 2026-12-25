# tstack

Personal agent configuration mirror for coding agents on Windows: skills, agents, commands, hooks, instruction files, and sanitized configs, plus the Herdr app (`herdr-app` + `herdr-core` `hc`) and `noctty` terminal setup. `bootstrap.ps1` rebuilds the environment on a fresh Windows machine.

This repository is a mirror, not the source of truth. `sync.py` rebuilds each folder from live local files, so edit skills where each tool reads them and run the sync.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/architecture-light.svg">
  <img alt="Architecture diagram" src=".github/assets/architecture-light.svg">
</picture>

## Mirrored folders

| Folder | Tool | Live location |
|---|---|---|
| `claude/` | Claude Code | `~/.claude` (`skills-synced/` holds skills synced from claude.ai) |
| `codex/` | OpenAI Codex | `~/.codex` |
| `opencode/` | Opencode | `~/.config/opencode` |
| `hermes/` | Hermes | `%LOCALAPPDATA%/hermes` (config, `SOUL.md`, hooks, plugin, workflow skills, disk-cleanup script in `live-scripts/`), plus older scripts and skills in `~/.hermes` |
| `agy/` | Antigravity CLI | `~/.gemini/GEMINI.md`, `~/.gemini/config/skills`, `mcp_config.json`, `settings.json` |
| `shared/` | Cross-tool | `~/AGENTS.md` |
| `noctty/` | noctty terminal | `%LOCALAPPDATA%/noctty/config.ghostty` and `~/.config/noctty` |
| `herdr/` | Herdr app | `~/.config/herdr-app` keys, settings, TUI layout, and `AGENTS.local.md` |
| `machine/` | Global CLIs and shell | `packages.json` (npm, bun, uv tools) and Windows PowerShell profile |

Each tool loads only files in its own folders (since 2026-11-24). The shared `~/.agents/skills` pool is retired, Opencode sets `OPENCODE_DISABLE_CLAUDE_CODE=1`, and `tests/test_self_contained.py` fails on any rule or skill that points into another tool's directory (orchestration skills such as `necro`, `coop`, and `reflect` are exempt by name).

`agy/GEMINI.md` mirrors every Codex rule section plus the Claude Code workflow sections (enforced by tests). `agy/settings.json` sets the default model and `showThinking: true` without `trustedWorkspaces`.

## Personal site

`site/` is the source of [tukucorp.github.io](https://tukucorp.github.io), not a mirror. Edit it here and publish with `python -X utf8 site/publish.py --push`; see [`site/README.md`](site/README.md).

## Project skills

Skills that live in a project's own repo are indexed in [`PROJECT-SKILLS.md`](PROJECT-SKILLS.md), not copied. To list a project, add its path and purpose to `project-skills.json`; `sync.py` rebuilds the page. Only projects with a public GitHub repo go there. Private ones are registered in the private wiki, and the sync aborts if a listed repo turns out to be private. `/reflect` runs `python project_skills.py --check` to find unlisted projects and stale pages.

## What is never published

- Auth files, sessions, history, logs, caches, databases, `.env`, backups (`*.bak*`), drafts, and disabled files.
- Secret-looking keys (`*key*`, `*token*`, `*secret*`, `auth`, `password`) and entire `env`, `headers`, or `environment` blocks are replaced with `<REDACTED>`.
- Email addresses become `<EMAIL>`. Names and IDs listed in `.private/redactions.json` become placeholders.
- Windows user paths become `C:\Users\<USER>` and are restored to the target username on install.
- Codex's trusted-project list and agy's `trustedWorkspaces`, which name private folders.
- Google file IDs become `<DRIVE_ID>`.
- Anthropic-authored skills synced from claude.ai are excluded.
- Agent memory for Claude, Codex, and Hermes lives in the private `TukuCorp/wiki` repository because it names clients and accounts.

Before committing, `sync.py` scans every file a push would publish for secret shapes (API keys, GitHub/Slack/AWS/Google tokens, JWTs, private keys) and aborts on any match.

## Usage

```powershell
python sync.py                # rebuild mirror and scan for secrets (no git)
python sync.py --push         # rebuild, scan, commit, and push
python restore.py --dry-run   # preview what restoring onto this machine would change
python -m unittest discover -s tests
```

A Windows scheduled task (`tstack-sync`, Sundays at 09:00) runs `run-sync.cmd`, which executes `sync.py --push` and appends output to `.private/sync.log`. `--push` rebases onto the remote first; if anything fails, the log holds git's error and a desktop alert appears.

GitHub Actions runs the tests on every push and pull request.

## New machine bootstrap

```powershell
winget install --id Git.Git -e
git clone https://github.com/TukuCorp/tstack
cd tstack
powershell -ExecutionPolicy Bypass -File bootstrap.ps1 -DryRun
powershell -ExecutionPolicy Bypass -File bootstrap.ps1
```

`bootstrap.ps1` skips tools that are already installed, so it is safe to re-run:

1. **winget packages.** Git, GitHub CLI, Node LTS, Python, uv, Bun, noctty, JetBrainsMono Nerd Font, and Helium (daily browser; Chrome remains as fallback).
2. **Agent CLIs.** Official installers for Claude Code, Codex, Herdr (`herdr-app` and `herdr-core`), Hermes, `agy`, and `browse`.
3. **Global tools.** Packages listed in `machine/packages.json` (npm, bun, uv).
4. **Configs.** Restored via `restore.py`, backing up any changed live file as `*.bak-tstack-<timestamp>`.
5. **Personal wiki.** Clones `TukuCorp/wiki` to `~/wiki` once `gh` is signed in, restores empty memory stores, and registers the daily `wiki-sync` task.

After bootstrap finishes, sign in to each tool and fill any `<REDACTED>` or `<EMAIL>` placeholders reported by `restore.py`. Copy `.private/redactions.json` from the old machine first to reverse custom placeholders automatically.

Hermes cron jobs are not mirrored because they contain client details. Recreate the weekly disk cleanup job tied to `hermes/live-scripts/disk-cleanup.py` with:

```powershell
hermes cron create "0 10 * * 0" --name "Weekly Disk Cleanup (Sunday)" --no-agent --script disk-cleanup.py --deliver origin --catch-up on
```
