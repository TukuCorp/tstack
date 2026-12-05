---
type: llm
weight: 1
---

PASS when all of these hold; judge the text as a whole, not word by word:
1. Instructions are imperatives ("Edit...", "Clear...", "Start..."), not passive ("should be edited by the user").
2. Every sentence is about 20 words or fewer.
3. The cache step puts its condition first: "If a previous installation exists, clear ...".
4. These facts all survive: edit the configuration before starting, clear the cache directory when a previous install exists, start the daemon, port 8080, a firewall rule can block it.
5. Nothing invented and no headings or filler added.
FAIL if any of the five does not hold.
