"""project_skills.py: index of project-level skills, built from disk against real temp git repos."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import project_skills as ps  # noqa: E402

MAX_LINES = 60


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class IndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.public, self.wiki = self.home / "tstack", self.home / "wiki"
        self.public.mkdir()
        (self.wiki / "wiki").mkdir(parents=True)
        self.visibility = {"open": "PUBLIC", "closed": "PRIVATE"}
        self.registry({"Downloads/open": "Films"}, {"Downloads/closed": "Receipts"})

    def registry(self, public, private, ignore=None):
        (self.public / ps.REGISTRY).write_text(json.dumps({"projects": public}), encoding="utf-8")
        (self.wiki / ps.REGISTRY).write_text(json.dumps({"projects": private, "ignore": ignore or {}}), encoding="utf-8")

    def project(self, name, skills, harnesses=(".claude",), owner="TukuCorp", ignored=False):
        repo = self.home / "Downloads" / name
        for h in harnesses:
            for s in skills:
                d = repo / h / "skills" / s
                d.mkdir(parents=True)
                (d / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
        if ignored:
            (repo / ".gitignore").write_text(".claude/\n", encoding="utf-8")
        git(repo, "init", "-q")
        git(repo, "remote", "add", "origin", f"https://github.com/{owner}/{name}.git")
        git(repo, "add", "-A")
        return repo

    def index(self):
        return ps.Index(self.home, self.public, self.wiki, lambda slug: self.visibility.get(slug.split("/")[1]))

    def read(self):
        return ((self.public / ps.PUBLIC_PAGE).read_text(encoding="utf-8"),
                (self.wiki / ps.PRIVATE_PAGE).read_text(encoding="utf-8"))

    def test_mirrored_skills_count_once_and_long_lists_are_cut(self):
        self.project("open", [f"s{i}" for i in range(9)], (".claude", ".opencode"))
        self.project("closed", ["expense"], ignored=True)
        self.assertEqual(self.index().write(), [])
        public, private = self.read()
        self.assertIn("| open | 9: s0, s1, s2, s3, s4, s5 + 3 more | Claude Code, Opencode | Films | yes |", public)
        self.assertIn("| closed | 1: expense | Claude Code | Receipts | **no** |", private)
        self.assertNotIn("closed", public)
        self.assertEqual(self.index().check(), [])

    def test_private_repo_in_public_registry_is_refused(self):
        self.project("open", ["a"])
        self.project("closed", ["b"])
        self.registry({"Downloads/open": "Films", "Downloads/closed": "Receipts"}, {})
        problems = self.index().write()
        self.assertTrue(any("closed" in p and ps.LEAK in p for p in problems), problems)
        self.assertFalse((self.public / ps.PUBLIC_PAGE).exists())

    def test_unknown_visibility_is_refused_too(self):
        self.project("open", ["a"])
        self.visibility = {}
        self.assertTrue(any("can't confirm PUBLIC" in p for p in self.index().write()))
        self.assertFalse((self.public / ps.PUBLIC_PAGE).exists())

    def test_check_finds_unregistered_missing_and_stale(self):
        repo = self.project("open", ["a"])
        self.project("closed", ["b"])
        self.index().write()
        self.project("newone", ["c"])
        self.project("vendored", ["d"], owner="someone-else")
        (repo / ".claude/skills/added").mkdir()
        (repo / ".claude/skills/added/SKILL.md").write_text("x", encoding="utf-8")
        shutil.rmtree(self.home / "Downloads/closed/.claude")
        text = "\n".join(self.index().check())
        self.assertIn("unregistered: Downloads/newone", text)
        self.assertNotIn("vendored", text)
        self.assertIn("no skills found: Downloads/closed", text)
        self.assertIn(f"stale: {ps.PUBLIC_PAGE}", text)

    def test_ignored_projects_are_not_reported(self):
        self.project("open", ["a"])
        self.project("closed", ["b"])
        self.project("copy", ["a"])
        self.registry({"Downloads/open": "Films"}, {"Downloads/closed": "Receipts"}, {"Downloads/copy": "same repo"})
        self.index().write()
        self.assertEqual(self.index().check(), [])


class PublishedIndexTests(unittest.TestCase):
    def test_published_page_stays_small(self):
        lines = (ROOT / ps.PUBLIC_PAGE).read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), MAX_LINES)

    @unittest.skipUnless((Path.home() / "wiki" / ps.REGISTRY).exists(), "private registry not on this machine")
    def test_published_files_name_no_private_project(self):
        private = json.loads((Path.home() / "wiki" / ps.REGISTRY).read_text(encoding="utf-8"))
        text = "".join((ROOT / f).read_text(encoding="utf-8") for f in (ps.PUBLIC_PAGE, ps.REGISTRY))
        named = [p for p in [*private["projects"], *private["ignore"]] if Path(p).name in text]
        self.assertEqual(named, [])


if __name__ == "__main__":
    unittest.main()
