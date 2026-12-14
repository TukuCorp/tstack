# tstack

This repo mirrors live agent configs (see README). Edit the live file, run `python sync.py`, then commit the result here.

## Merging
- Checks: `python -m unittest discover -s tests`, plus the pytest files next to a changed skill.
- No CI runs on pull requests, so the verify report is the only test evidence.
- Ask me before merging: nothing extra.
