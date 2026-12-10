#!/usr/bin/env python3
"""End-to-end tests for social_collect.py: runs the CLI on real-shaped inputs."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "social_collect.py"

# Shape copied from a real export of the in-page script (x_bookmarks.js).
X_EXPORT = [
    {"url": "https://x.com/alice/status/111", "user": "Alice A @alice · 8h", "time": "2026-12-04T20:47:37.000Z",
     "text": "Ask a second model to review for over-caution.\nWorks well.", "links": ["https://t.co/abc", "https://example.com/post?utm=1"],
     "card": "", "article": ""},
    {"url": "https://x.com/bob/status/222", "user": "Bob @bob · 1d", "time": "2026-12-03T10:00:00.000Z",
     "text": "Pin your package versions.", "links": [], "card": "Supply chain notes", "article": "X-ARTICLE"},
    {"url": "https://x.com/carol/status/333/", "user": "Carol @carol", "time": "2026-12-01T09:00:00.000Z",
     "text": "Old one.", "links": []},
]


def run(*args, check=True):
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")
    if check and p.returncode != 0:
        raise AssertionError(p.stderr)
    return p


class SocialCollectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.x = self.tmp / "x-bookmarks.json"
        self.x.write_text(json.dumps(X_EXPORT), encoding="utf-8")
        self.state = self.tmp / "state" / "seen.json"
        self.out = self.tmp / "out"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def items(self):
        lines = (self.out / "social-new.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def test_x_export_normalized_and_seen_items_skipped(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text(json.dumps({"seen": ["x:333"]}), encoding="utf-8")
        r = run("--x-json", str(self.x), "--state", str(self.state), "--out", str(self.out))
        items = self.items()
        self.assertEqual([i["id"] for i in items], ["x:111", "x:222"])
        first = items[0]
        self.assertEqual(first["source"], "x")
        self.assertEqual(first["author"], "@alice")
        self.assertEqual(first["date"], "2026-12-04")
        self.assertEqual(first["links"], ["https://example.com/post"])  # t.co and query strings dropped
        self.assertIn("new=2", r.stdout)
        digest = (self.out / "social-digest.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(digest), 2)
        self.assertTrue(digest[0].startswith("x:111 @alice 2026-12-04 | Ask a second model"))
        self.assertIn("C: Supply chain notes", digest[1])
        # An X Article shows only its teaser in the bookmark list, so triage must know to open it.
        self.assertIn("X-ARTICLE", digest[1])
        self.assertNotIn("X-ARTICLE", digest[0])
        saved = set(json.loads(self.state.read_text(encoding="utf-8"))["seen"])
        self.assertEqual(saved, {"x:111", "x:222", "x:333"})

    def test_second_run_finds_nothing_new_and_all_flag_ignores_state(self):
        run("--x-json", str(self.x), "--state", str(self.state), "--out", str(self.out))
        r = run("--x-json", str(self.x), "--state", str(self.state), "--out", str(self.out))
        self.assertIn("new=0", r.stdout)
        self.assertEqual(self.items(), [])
        run("--x-json", str(self.x), "--state", str(self.state), "--out", str(self.out), "--all")
        self.assertEqual(len(self.items()), 3)

    def test_no_save_leaves_state_untouched(self):
        run("--x-json", str(self.x), "--state", str(self.state), "--out", str(self.out), "--no-save")
        self.assertFalse(self.state.exists())

    def test_bad_x_file_fails_loudly(self):
        self.x.write_text("{not json", encoding="utf-8")
        r = run("--x-json", str(self.x), "--state", str(self.state), "--out", str(self.out), check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("x-bookmarks.json", r.stderr)

    @unittest.skipUnless(shutil.which("gh"), "gh CLI not installed")
    def test_real_github_star_list(self):
        # Integration: a real public star list through gh GraphQL (needs network and gh auth).
        r = run("--gh-user", "tukumalu", "--gh-list", "skills-plugins", "--state", str(self.state),
                "--out", str(self.out), "--no-save", check=False)
        if r.returncode != 0 and ("auth" in r.stderr.lower() or "network" in r.stderr.lower()):
            self.skipTest(r.stderr.strip()[:200])
        self.assertEqual(r.returncode, 0, r.stderr)
        items = self.items()
        self.assertGreaterEqual(len(items), 30)  # the list held 38 repos on 2026-12-05
        self.assertIn("gh:anthropics/skills", {i["id"] for i in items})
        self.assertTrue(all(i["source"] == "gh-list:skills-plugins" for i in items))
        self.assertTrue(all(i["url"].startswith("https://github.com/") for i in items))


if __name__ == "__main__":
    unittest.main()
