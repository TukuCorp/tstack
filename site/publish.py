"""Build and test the site, then publish dist/ to the GitHub Pages clone.

    python -X utf8 site/publish.py            # build and run every test only
    python -X utf8 site/publish.py --push     # also replace the clean clone's contents, commit and push
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
CLONE = Path.home() / "Downloads" / "tukucorp.github.io"
SOURCE_URL = "https://github.com/TukuCorp/tstack/tree/main/site"


def run(cmd, cwd=ROOT, check=True, capture=False):
    print("+", " ".join(str(x) for x in cmd), flush=True)
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=capture, text=True, encoding="utf-8")


def build_and_test():
    run([sys.executable, "-X", "utf8", str(ROOT / "build.py")])
    tests = sorted((ROOT / "tests").glob("check_*.py"))
    if not tests:
        raise SystemExit("no tests found in site/tests")
    for test in tests:
        env = os.environ.copy()
        env.pop("SITE_DIR", None)  # each test defaults to site/dist, the freshly built folder
        print(f"+ {test.name}", flush=True)
        r = subprocess.run([sys.executable, "-X", "utf8", str(test)], cwd=ROOT, env=env)
        if r.returncode:
            raise SystemExit(f"test failed: {test.name}")


def clean_clone():
    if not (CLONE / ".git").exists():
        raise SystemExit(f"not a git clone: {CLONE}")
    if run(["git", "-C", str(CLONE), "status", "--porcelain"], check=False, capture=True).stdout.strip():
        raise SystemExit(f"clone has uncommitted files, nothing deleted: {CLONE}")
    return CLONE


def publish():
    clone = clean_clone()
    for entry in clone.iterdir():
        if entry.name == ".git":
            continue
        if entry.is_dir():
            shutil.rmtree(entry)
        else:
            entry.unlink()
    for entry in DIST.iterdir():
        target = clone / entry.name
        if entry.is_dir():
            shutil.copytree(entry, target)
        else:
            shutil.copy2(entry, target)
    (clone / "README.md").write_text(
        f"# tukucorp.github.io\n\nPublished from {SOURCE_URL}\n", encoding="utf-8", newline="\n")
    run(["git", "-C", str(clone), "add", "-A"])
    if not run(["git", "-C", str(clone), "diff", "--cached", "--quiet"], check=False, capture=True).returncode:
        print("nothing changed in the clone")
        return
    subject = f"Publish site {date.today().isoformat()}"
    run(["git", "-C", str(clone), "commit", "-m", subject])
    run(["git", "-C", str(clone), "push"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--push", action="store_true", help="replace the clean clone contents, commit and push")
    args = ap.parse_args()
    build_and_test()
    if not args.push:
        print("tests passed; stopping without touching the clone (pass --push to publish)")
        return
    publish()


if __name__ == "__main__":
    main()
