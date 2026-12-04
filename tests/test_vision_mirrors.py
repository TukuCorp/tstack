"""vision (kunchenguid/vision, MIT) is mirrored in all five harnesses; grill-with-ui and brainstorm --ui are gone (2026-12-05)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = {
    "claude": ROOT / "claude/skills/vision",
    "agy": ROOT / "agy/skills/vision",
    "codex": ROOT / "codex/skills/vision",
    "opencode": ROOT / "opencode/skills/vision",
    "hermes": ROOT / "hermes/skills/software-development/vision",
}
ASSETS = ("assets/review-template.html", "assets/review.css", "NOTICE.md")
MIRROR_ROOTS = ("claude", "agy", "codex", "opencode", "hermes")


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def body(p):
    return re.sub(r"\A---\n.*?\n---\n", "", read(p), count=1, flags=re.S)


class VisionMirrorTests(unittest.TestCase):
    def test_every_harness_has_vision(self):
        for name, d in DIRS.items():
            self.assertTrue((d / "SKILL.md").is_file(), f"{name}: vision/SKILL.md missing")

    def test_bodies_and_assets_identical(self):
        master = DIRS["claude"]
        for name, d in DIRS.items():
            self.assertEqual(body(d / "SKILL.md"), body(master / "SKILL.md"), f"{name}: SKILL.md body drifted")
            for a in ASSETS:
                self.assertEqual(read(d / a), read(master / a), f"{name}: {a} drifted")

    def test_no_license_file_so_sync_keeps_it(self):
        # sync.py treats any folder with LICENSE* as vendored and skips it
        for name, d in DIRS.items():
            self.assertFalse(list(d.rglob("LICENSE*")), f"{name}: LICENSE file would make sync skip vision")

    def test_uses_installed_lavish_not_npx(self):
        for name, d in DIRS.items():
            for f in ("SKILL.md", "assets/review-template.html"):
                # the PATH-missing fallback note may mention npx; launch and poll commands must not
                self.assertNotRegex(read(d / f), r"npx -y lavish-axi (<|poll)", f"{name}/{f}: use the global lavish-axi")

    def test_grill_with_ui_and_brainstorm_ui_removed(self):
        for root in MIRROR_ROOTS:
            hits = [p for p in (ROOT / root).rglob("grill-with-ui") if ".trash" not in p.parts]
            self.assertFalse(hits, f"{root}: grill-with-ui still mirrored: {hits}")
            for sk in (ROOT / root).rglob("brainstorm/SKILL.md"):
                text = read(sk)
                self.assertNotIn("grill-with-ui", text, f"{sk}: still references grill-with-ui")
                self.assertNotIn("--ui", text, f"{sk}: still documents --ui")


if __name__ == "__main__":
    unittest.main()
