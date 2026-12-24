# tstack

This repo mirrors live agent configs (see README). Edit the live file, run `python sync.py`, then commit the result here.

The repo is public: read `docs/SECURITY.md` before you change what `sync.py` publishes or add a third-party skill.

## Merging
- Checks: `python -m unittest discover -s tests`, plus the pytest files next to a changed skill.
- CI (`.github/workflows/tests.yml`) runs the unittest suite on Windows for every push and pull request. Checks that need this machine (OpenCode's model list, the live Hermes hook) skip there, so run the suite locally too.
- Ask me before merging: nothing extra.
