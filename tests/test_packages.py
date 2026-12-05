"""machine/packages.json pins exact versions, so bootstrap reinstalls what ran here, not whatever is newest.

A compromised fresh release (litellm 1.82.8 on PyPI, 2026-03) then cannot reach a new machine through bootstrap.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sync  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _pkg(root, rel, version):
    d = root / sync.NPM_GLOBAL / rel
    d.mkdir(parents=True)
    (d / "package.json").write_text(json.dumps({"name": rel, "version": version}), encoding="utf-8")


class GlobalPackagesTests(unittest.TestCase):
    def test_records_exact_versions_and_skips_npm_temp_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            _pkg(home, "gh-axi", "1.2.3")
            _pkg(home, "@opencode/browse", "0.3.1")
            (home / sync.NPM_GLOBAL / "@opencode/.browse-UGKLBq1S").mkdir()  # npm leaves these when a file is locked
            (home / sync.NPM_GLOBAL / ".package-lock.json").write_text("{}", encoding="utf-8")
            bun = home / sync.BUN_GLOBAL
            bun.parent.mkdir(parents=True)
            bun.write_text(json.dumps({"dependencies": {"herdr-x": "^0.4.0"}}), encoding="utf-8")
            (bun.parent / "node_modules/herdr-x").mkdir(parents=True)
            (bun.parent / "node_modules/herdr-x/package.json").write_text('{"version": "0.4.2"}', encoding="utf-8")
            tool = home / sync.UV_TOOLS / "ppt-mcp"
            (tool / "Lib/site-packages/ppt_mcp-2.3.0.dist-info").mkdir(parents=True)
            (tool / "uv-receipt.toml").write_text('[tool]\nrequirements = [{ name = "ppt-mcp" }]\n', encoding="utf-8")

            self.assertEqual(sync.global_packages(home), {
                "npm": ["@opencode/browse@0.3.1", "gh-axi@1.2.3"],
                "bun": ["herdr-x@0.4.2"],
                "uv": ["ppt-mcp==2.3.0"],
            })

    def test_bootstrap_matches_pinned_names(self):
        # bootstrap.ps1 strips the version to test whether a package is already installed
        text = (ROOT / "bootstrap.ps1").read_text(encoding="utf-8")
        self.assertIn("PkgName", text)
        self.assertNotIn("Test-Path \"$env:APPDATA\\npm\\node_modules\\$_\"", text)

    def test_mirrored_packages_json_is_pinned(self):
        pk = json.loads((ROOT / "machine/packages.json").read_text(encoding="utf-8"))
        loose = [p for p in pk["npm"] + pk["bun"] if "@" not in p[1:]] + [p for p in pk["uv"] if "==" not in p]
        self.assertEqual(loose, [], "re-run sync.py so every package carries its installed version")


if __name__ == "__main__":
    unittest.main()
