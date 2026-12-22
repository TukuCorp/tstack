# tstack

This repo mirrors live agent configs (see README). Edit the live file, run `python sync.py`, then commit the result here.

## Merging
- Checks: `python -m unittest discover -s tests`, plus the pytest files next to a changed skill.
- CI (`.github/workflows/tests.yml`) runs the unittest suite on Windows for every push and pull request. Checks that need this machine (OpenCode's model list, the live Hermes hook) skip there, so run the suite locally too.
- Ask me before merging: nothing extra.
