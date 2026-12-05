---
type: llm
weight: 1
---

A good inline explainer for a newcomer:
- Shows a visual, not only prose: a commit diagram (Mermaid or ASCII) of the branch before and after the rebase.
- States the core fact correctly: the feature commits are replayed on top of the latest main as new commits with new hashes; history becomes linear; main itself does not change.
- Names the practical risk: do not rebase commits already pushed and shared, or warns that a force-push is then needed.
- Plain English: short sentences, terms defined at first use, no unexplained jargon.
- Does not build an HTML page or artifact.
Fail if the before/after picture is missing or the explanation says rebase changes main.
