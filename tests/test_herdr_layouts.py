import json
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "herdr" / "app"

# Mods herdr-app ships and rewrites itself (non-layout keys of its installed.json, 2026-11-30),
# so restore.py doesn't need to carry them.
STOCK_MODS = {
    "agents", "changes", "confirm", "files", "help", "machine-add", "menu", "new-menu", "pane",
    "peek", "picker", "prompt", "spaces", "tabs", "terminals-bar", "terminals-pane", "toast",
    "win98", "workspace-chrome", "workspace-status", "worktree",
}


def referenced_mods(node):
    if isinstance(node, dict):
        if isinstance(node.get("mod"), str):
            yield node["mod"]
        for v in node.values():
            yield from referenced_mods(v)
    elif isinstance(node, list):
        for v in node:
            yield from referenced_mods(v)


class HerdrLayoutTests(unittest.TestCase):
    def test_mirrored_layouts_only_use_mirrored_or_stock_mods(self):
        # A layout that names a mod restore.py can't bring back renders empty blocks on a new machine
        # (the tui layout pointed at omarchy-* mods that were never mirrored, then deleted 2026-11-30).
        mirrored = {p.name for p in (APP / "mods").iterdir() if p.is_dir()}
        layouts = sorted((APP / "layouts").glob("*.json"))
        self.assertTrue(layouts, "no mirrored herdr layouts found")
        for layout in layouts:
            mods = set(referenced_mods(json.loads(layout.read_text(encoding="utf-8"))))
            missing = sorted(mods - mirrored - STOCK_MODS)
            self.assertEqual(missing, [], f"{layout.name} uses mods tstack can't restore")


if __name__ == "__main__":
    unittest.main()
