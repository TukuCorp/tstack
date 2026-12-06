"""Integration tests for worktree_lane.py against real git and a real treehouse pool.

Each test builds a throwaway repo and points TREEHOUSE_ROOT at a temp pool, so the
user's ~/.treehouse is never touched. Skipped when treehouse or git is not installed.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "worktree_lane.py"
HAVE_TOOLS = bool(shutil.which("treehouse") and shutil.which("git"))


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=check)


def lane(cwd, *args):
    return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *args], cwd=cwd,
                          capture_output=True, text=True)


@unittest.skipUnless(HAVE_TOOLS, "needs git and treehouse on PATH")
class WorktreeLaneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wtlane-")
        self.repo = pathlib.Path(self.tmp) / "repo"
        self.repo.mkdir()
        self.old_root = os.environ.get("TREEHOUSE_ROOT")
        os.environ["TREEHOUSE_ROOT"] = str(pathlib.Path(self.tmp) / "pool")
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "core.autocrlf", "false")
        (self.repo / "f.txt").write_text("a\nb\nc\n", encoding="utf-8")
        git(self.repo, "add", "f.txt")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
        git(self.repo, "checkout", "-qb", "work")
        self.acquired = []

    def tearDown(self):
        for path in self.acquired:
            lane(self.repo, "release", path, "--force")
        if self.old_root is None:
            os.environ.pop("TREEHOUSE_ROOT", None)
        else:
            os.environ["TREEHOUSE_ROOT"] = self.old_root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def acquire(self, branch, holder):
        r = lane(self.repo, "acquire", branch, "--holder", holder)
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        self.acquired.append(info["path"])
        return info

    def commit_in(self, path, old, new):
        f = pathlib.Path(path) / "f.txt"
        f.write_text(f.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        git(path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", f"edit {new}")

    def test_two_lanes_get_isolated_branches_cut_from_current_branch(self):
        head = git(self.repo, "rev-parse", "HEAD").stdout.strip()
        a = self.acquire("necro/p-a", "a")
        b = self.acquire("necro/p-b", "b")
        self.assertNotEqual(a["path"], b["path"])
        self.assertEqual(a["base"], "work")
        for info, branch in ((a, "necro/p-a"), (b, "necro/p-b")):
            self.assertEqual(git(info["path"], "branch", "--show-current").stdout.strip(), branch)
            self.assertEqual(git(info["path"], "rev-parse", "HEAD").stdout.strip(), head)
        self.commit_in(a["path"], "b\n", "b-a\n")
        self.commit_in(b["path"], "b\n", "b-b\n")
        # The driver's checkout is untouched until it merges.
        self.assertEqual((self.repo / "f.txt").read_text(encoding="utf-8"), "a\nb\nc\n")
        self.assertEqual(git(self.repo, "merge", "--no-ff", "-q", "-m", "m", "necro/p-a", check=False).returncode, 0)
        clash = git(self.repo, "merge", "--no-ff", "-q", "-m", "m", "necro/p-b", check=False)
        self.assertNotEqual(clash.returncode, 0)
        git(self.repo, "merge", "--abort")

    def test_acquire_refuses_uncommitted_tracked_changes(self):
        (self.repo / "f.txt").write_text("dirty\n", encoding="utf-8")
        r = lane(self.repo, "acquire", "necro/p-x", "--holder", "x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("commit", r.stderr.lower())

    def test_acquire_refuses_detached_head(self):
        git(self.repo, "checkout", "-q", "--detach")
        r = lane(self.repo, "acquire", "necro/p-x", "--holder", "x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("branch", r.stderr.lower())

    def test_release_refuses_uncommitted_work_then_force_returns_slot(self):
        info = self.acquire("necro/p-c", "c")
        (pathlib.Path(info["path"]) / "new.txt").write_text("x", encoding="utf-8")
        r = lane(self.repo, "release", info["path"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("uncommitted", r.stderr.lower())
        r = lane(self.repo, "release", info["path"], "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.acquired.remove(info["path"])
        pool = json.loads(subprocess.run(["treehouse", "status", "--json"], cwd=self.repo,
                                         capture_output=True, text=True, check=True).stdout)
        self.assertEqual({slot["status"] for slot in pool}, {"available"})

    def test_release_keeps_the_lane_branch_and_its_commits(self):
        info = self.acquire("necro/p-d", "d")
        self.commit_in(info["path"], "c\n", "c-d\n")
        sha = git(info["path"], "rev-parse", "HEAD").stdout.strip()
        r = lane(self.repo, "release", info["path"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.acquired.remove(info["path"])
        self.assertIn("necro/p-d", r.stdout)
        self.assertEqual(git(self.repo, "rev-parse", "necro/p-d").stdout.strip(), sha)


if __name__ == "__main__":
    unittest.main()
