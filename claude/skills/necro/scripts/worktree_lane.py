"""Give a code-writing agent its own git worktree and branch, via treehouse.

  worktree_lane.py acquire <branch> [--holder <label>]   (run in the driver's checkout)
      Leases a pool worktree cut from the driver's current branch, checks out a new
      <branch> in it, and prints JSON {path, branch, base, holder}. Refuses on a detached
      HEAD or uncommitted tracked changes, because the worktree only sees commits.
  worktree_lane.py release <path> [--force]
      Refuses while the worktree has uncommitted or untracked changes (they would be
      lost on reuse) unless --force, then runs `treehouse return`, which also ends any
      process still inside it. The branch and its commits stay in the repo.

The pool lives where treehouse puts it (TREEHOUSE_ROOT, else ~/.treehouse).
"""
import argparse
import json
import shutil
import subprocess
import sys


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def fail(msg):
    print(f"worktree_lane: {msg}", file=sys.stderr)
    return 1


def treehouse():
    exe = shutil.which("treehouse")
    if not exe:
        raise SystemExit(fail("treehouse is not on PATH (install: github.com/kunchenguid/treehouse)"))
    return exe


def acquire(branch, holder):
    top = run(["git", "rev-parse", "--show-toplevel"])
    if top.returncode:
        return fail("not inside a git repository")
    root = top.stdout.strip()
    base = run(["git", "branch", "--show-current"], cwd=root).stdout.strip()
    if not base:
        return fail("detached HEAD: check out the branch the lanes should start from")
    dirty = run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root).stdout.strip()
    if dirty:
        return fail("uncommitted tracked changes; commit them first, lanes see only commits:\n" + dirty)
    cmd = [treehouse(), "get", "--lease", "--json", "--base", base, "-b", branch]
    if holder:
        cmd += ["--lease-holder", holder]
    r = run(cmd, cwd=root)
    if r.returncode:
        return fail(f"treehouse get failed:\n{r.stderr.strip()}")
    lease = next((json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")), None)
    if not lease or "path" not in lease:
        return fail(f"no lease JSON in treehouse output:\n{r.stdout}")
    print(json.dumps({"path": lease["path"], "branch": branch, "base": base,
                      "holder": lease.get("lease_holder") or holder}))
    return 0


def release(path, force):
    status = run(["git", "status", "--porcelain"], cwd=path)
    if status.returncode:
        return fail(f"{path} is not a git worktree")
    if status.stdout.strip() and not force:
        return fail(f"uncommitted changes in {path}; commit them on the lane branch, "
                    f"or pass --force to discard:\n{status.stdout.strip()}")
    branch = run(["git", "branch", "--show-current"], cwd=path).stdout.strip()
    head = run(["git", "rev-parse", "--short", "HEAD"], cwd=path).stdout.strip()
    r = run([treehouse(), "return", path] + (["--force"] if force else []))
    if r.returncode:
        return fail(f"treehouse return failed:\n{r.stderr.strip()}")
    print(json.dumps({"returned": path, "branch": branch, "head": head}))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("acquire")
    a.add_argument("branch")
    a.add_argument("--holder", default="")
    r = sub.add_parser("release")
    r.add_argument("path")
    r.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "acquire":
        return acquire(args.branch, args.holder)
    return release(args.path, args.force)


if __name__ == "__main__":
    sys.exit(main())
