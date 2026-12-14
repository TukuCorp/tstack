#!/usr/bin/env python3
"""pr.py: record a PR review, check the merge gate, and merge exactly the commit that passed it.

  pr.py review PR --head SHA --by claude|agy --model "NAME" --verdict approve|changes
                    --door two-way|one-way --body-file FILE
  pr.py gate   PR --by claude|agy
  pr.py merge  PR --by claude|agy --head SHA

Common options: --repo owner/name, --gh-user LOGIN (run gh as that signed-in account).
gate and merge also take --base BRANCH (default: the repo's default branch) and --waive KEY (repeatable).

review posts the reviewer's text as a PR comment with a machine-readable receipt on its first line.
gate is read-only. merge runs the same gate again, then merges with --match-head-commit, so a push that
lands in between fails the merge. It never uses --admin or --auto, and it reads the PR back before it says merged.

--by names the agent running the command. A review counts only when the other agent wrote it, the comment came
from this gh account, and it covers the current commit or the same patch (a clean rebase keeps the patch).
A verify report counts only when verify_run.py wrote "verified" for the current commit on a clean tree.

Exit codes: 0 pass, reviewed or merged; 1 blocked (one line per reason, "- key: why"); 2 bad arguments or gh failed.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AGENTS = ("claude", "agy")
RECEIPT = re.compile(r"\A<!-- merge-review (\{.*?\}) -->")
# Waivers are the user's call. State, conflict and commit problems have to be fixed instead.
WAIVABLE = re.compile(r"review|verify|one-way|threads|behind|checks-missing|changes-requested|check:.+")
GOOD_CHECK = {"SUCCESS", "NEUTRAL", "SKIPPED"}
DOCS = re.compile(r"(^|/)docs/|\.(md|txt|rst|png|jpe?g|gif|svg|webp|pdf)$", re.I)
TESTS = re.compile(r"(^|/)tests?/|(^|/)test_[^/]*$|_test\.[^/]+$|\.(test|spec)\.[^/]+$|(^|/)conftest\.py$")
PR_FIELDS = ("number,url,state,isDraft,baseRefName,headRefName,headRefOid,mergeable,mergeStateStatus,"
             "reviewDecision,isCrossRepository,mergeCommit,comments,statusCheckRollup")
THREADS = """query($o:String!,$n:String!,$p:Int!){repository(owner:$o,name:$n){pullRequest(number:$p){
reviewThreads(first:100){nodes{isResolved}}}}}"""
RETRIES = 6
RETRY_SECONDS = float(os.environ.get("PR_RETRY_SECONDS", "3"))


class Failure(Exception):
    pass


class GitHub:
    def __init__(self, user=None):
        fake = os.environ.get("PR_GH")  # tests put a fake gh here
        self.cmd = [sys.executable, fake] if fake else ["gh"]
        self.env = dict(os.environ)
        if user:
            self.env["GH_TOKEN"] = self("auth", "token", "--user", user).strip()

    def __call__(self, *args):
        r = subprocess.run([*self.cmd, *args], capture_output=True, text=True, encoding="utf-8", env=self.env)
        if r.returncode:
            raise Failure(f"gh {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[:400]}")
        return r.stdout

    def json(self, *args):
        return json.loads(self(*args))


def patch_id(gh, repo, pr):
    """Fingerprint of the PR's diff. None when there is no readable diff; then only the exact commit matches."""
    try:
        diff = gh("pr", "diff", str(pr), "-R", repo)
    except Failure:
        return None
    r = subprocess.run(["git", "patch-id", "--stable"], input=diff.encode("utf-8"), capture_output=True)
    return r.stdout.decode().split()[0] if r.returncode == 0 and r.stdout.strip() else None


def read_pr(gh, repo, pr):
    """The live PR. GitHub answers UNKNOWN while it recomputes mergeability, so ask again a few times."""
    for attempt in range(RETRIES):
        data = gh.json("pr", "view", str(pr), "-R", repo, "--json", PR_FIELDS)
        if data["mergeable"] != "UNKNOWN" or data["state"] != "OPEN" or attempt == RETRIES - 1:
            return data
        time.sleep(RETRY_SECONDS)


def check_reasons(gh, repo, pr):
    latest = {}
    for c in pr["statusCheckRollup"] or []:
        name = c.get("name") or c.get("context")
        key = (c.get("workflowName"), name)
        if key not in latest or (c.get("startedAt") or "") >= (latest[key].get("startedAt") or ""):
            latest[key] = c
    reasons = []
    for (_, name), c in latest.items():
        result = (c.get("conclusion") or c.get("status") or "PENDING") if "context" not in c else c.get("state")
        if result not in GOOD_CHECK:
            reasons.append((f"check:{name}", f"is {result}"))
    if latest:
        return reasons, f"{len(latest)} checks"
    if pr_workflows(gh, repo, pr["headRefOid"]):
        return [("checks-missing", "CI runs on pull requests here, but nothing has reported on this commit")], "none yet"
    return [], "no CI runs on pull requests here; the verify report is the only test evidence"


def pr_workflows(gh, repo, sha):
    root = f"repos/{repo}/contents/.github/workflows"
    try:
        names = [f["name"] for f in gh.json("api", f"{root}?ref={sha}")]
    except Failure as e:
        if "404" in str(e):
            return []
        raise
    raw = ("-H", "Accept: application/vnd.github.raw")
    return [n for n in names if n.endswith((".yml", ".yaml"))
            and re.search(r"\bpull_request\b", gh("api", *raw, f"{root}/{n}?ref={sha}"))]


def review_reason(gh, repo, pr, by):
    """(reason or None, summary). The other agent's newest receipt that covers this code decides."""
    patch, found = patch_id(gh, repo, pr["number"]), None
    for c in sorted(pr["comments"], key=lambda c: c.get("createdAt") or ""):
        m = RECEIPT.match(c["body"])
        if not m or not c.get("viewerDidAuthor"):
            continue
        r = json.loads(m.group(1))
        if r.get("by") in AGENTS and r["by"] != by and (r["head"] == pr["headRefOid"] or (patch and r["patch"] == patch)):
            found = r
    if not found:
        return [("review", f"no review of this commit by the other agent ({other(by)})")], "none"
    reasons = []
    if found["verdict"] != "approve":
        reasons.append(("review", f"{found['by']} asked for changes"))
    if found["door"] != "two-way":
        reasons.append(("one-way", "the reviewer says this is hard to undo, so the user decides"))
    return reasons, f"{found['verdict']} by {found['by']} ({found['model']})"


def verify_reason(head, files):
    if files and all(DOCS.search(f) or TESTS.search(f) for f in files):
        return [], "not needed (docs and tests only)"
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8")
    root = Path(r.stdout.strip()) if r.returncode == 0 else Path.cwd()
    reports = sorted((root / "reports").glob("verify-*.md"), key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    for p in reports:
        front = dict(re.findall(r"(?m)^(verdict|head_sha|patch_id): *(\S+)", p.read_text(encoding="utf-8")[:1500]))
        if front.get("head_sha") != head or front.get("patch_id") != "null":
            continue
        ok = front.get("verdict") == "verified"
        return ([] if ok else [("verify", f"reports/{p.name} says {front.get('verdict')}")]), f"reports/{p.name}"
    return [("verify", f"no verify report for {head[:9]} on a clean tree in {root.name}/reports")], "none"


def behind_reason(gh, repo, base, head, files):
    d = gh.json("api", f"repos/{repo}/compare/{base}...{head}")
    if not d["behind_by"]:
        return [], "up to date"
    newer = gh("api", f"repos/{repo}/compare/{d['merge_base_commit']['sha']}...{base}", "--jq", ".files[].filename")
    overlap = sorted(set(newer.split("\n")) & set(files))
    if overlap:
        return [("behind", f"{base} has newer commits to {', '.join(overlap[:5])}; rebase first")], "overlaps"
    return [], f"{d['behind_by']} commits behind, no shared files"


def gate(gh, repo_info, a, head=None):
    """Every blocking reason, read live now, plus the facts behind a pass."""
    repo = repo_info["nameWithOwner"]
    pr = read_pr(gh, repo, a.pr)
    sha, base = pr["headRefOid"], a.base or repo_info["defaultBranchRef"]["name"]
    if pr["state"] != "OPEN":
        return pr, [("not-open", f"the PR is {pr['state']}")], []
    reasons = []
    if head and head != sha:
        reasons.append(("head-moved", f"you asked to merge {head[:9]}, the PR is now at {sha[:9]}"))
    if pr["isDraft"]:
        reasons.append(("draft", "mark it ready first"))
    if pr["baseRefName"] != base:
        reasons.append(("base", f"it merges into {pr['baseRefName']}, not {base}"))
    if pr["mergeable"] != "MERGEABLE":
        reasons.append(("conflict", f"GitHub says mergeable={pr['mergeable']}"))
    if pr["reviewDecision"] == "CHANGES_REQUESTED":
        reasons.append(("changes-requested", "a person asked for changes"))
    owner, name = repo.split("/")
    threads = gh.json("api", "graphql", "-f", f"query={THREADS}", "-f", f"o={owner}", "-f", f"n={name}",
                      "-F", f"p={a.pr}")["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"]
    unresolved = sum(not t["isResolved"] for t in threads)
    if unresolved:
        reasons.append(("threads", f"{unresolved} unresolved review threads"))
    files = [f for f in gh("api", "--paginate", f"repos/{repo}/pulls/{a.pr}/files", "--jq", ".[].filename").split("\n") if f]
    facts = [f"commit {sha}"]
    for label, (found, fact) in (
            ("checks", check_reasons(gh, repo, pr)), ("review", review_reason(gh, repo, pr, a.by)),
            ("verify", verify_reason(sha, files)), ("base", behind_reason(gh, repo, pr["baseRefName"], sha, files))):
        reasons += found
        facts.append(f"{label}: {fact}")
    return pr, reasons, facts


def report(pr, reasons, facts, waive):
    open_, waived = [r for r in reasons if r[0] not in waive], [r for r in reasons if r[0] in waive]
    print(f"GATE: {'blocked' if open_ else 'pass'} {pr['url']}")
    for key, why in open_:
        print(f"- {key}: {why}")
    for key, why in waived:
        print(f"waived: {key} ({why})")
    for f in facts:
        print(f"  {f}")
    return not open_


def other(by):
    return AGENTS[1 - AGENTS.index(by)]


def cmd_gate(gh, info, a):
    return 0 if report(*gate(gh, info, a), a.waive) else 1


def cmd_merge(gh, info, a):
    repo = info["nameWithOwner"]
    pr, reasons, facts = gate(gh, info, a, head=a.head)
    if not report(pr, reasons, facts, a.waive):
        return 1
    method = next((flag for flag, ok in (("--squash", info["squashMergeAllowed"]), ("--merge", info["mergeCommitAllowed"]),
                                         ("--rebase", info["rebaseMergeAllowed"])) if ok))
    gh("pr", "merge", str(a.pr), "-R", repo, method, "--match-head-commit", a.head)
    for _ in range(RETRIES):
        pr = gh.json("pr", "view", str(a.pr), "-R", repo, "--json", PR_FIELDS)
        if pr["state"] == "MERGED":
            break
        time.sleep(RETRY_SECONDS)
    else:
        print(f"not merged: gh accepted the request but the PR is still {pr['state']} (merge queue?). Check {pr['url']}")
        return 1
    print(f"MERGED {pr['url']} as {(pr['mergeCommit'] or {}).get('oid')}")
    print(delete_branch(gh, repo, pr))
    return 0


def delete_branch(gh, repo, pr):
    branch = pr["headRefName"]
    if pr["isCrossRepository"]:
        return f"branch {branch}: kept, it lives in a fork"
    # Deleting a branch through the API closes any PR based on it.
    if gh.json("pr", "list", "-R", repo, "--base", branch, "--state", "open", "--json", "number"):
        return f"branch {branch}: kept, another open PR is based on it"
    try:
        gh("api", "-X", "DELETE", f"repos/{repo}/git/refs/heads/{branch}")
    except Failure as e:
        return f"branch {branch}: not deleted ({e})"
    return f"branch {branch}: deleted on GitHub"


def cmd_review(gh, info, a):
    repo = info["nameWithOwner"]
    pr = read_pr(gh, repo, a.pr)
    if pr["headRefOid"] != a.head:
        print(f"- head-moved: you reviewed {a.head[:9]}, the PR is now at {pr['headRefOid'][:9]}; review the new commit")
        return 1
    receipt = json.dumps({"head": a.head, "patch": patch_id(gh, repo, a.pr), "verdict": a.verdict, "door": a.door,
                          "by": a.by, "model": a.model.replace("--", "-").replace(">", "")})
    text = Path(a.body_file).read_text(encoding="utf-8-sig").strip()
    body = (f"<!-- merge-review {receipt} -->\n> [!NOTE]\n> 🤖 **Review by {a.model}**, an AI agent, of commit "
            f"{a.head[:9]}. Verdict: **{a.verdict}**. Undo: **{a.door}**.\n\n{text}\n")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "body.md"
        path.write_text(body, encoding="utf-8", newline="\n")
        print("REVIEWED", gh("pr", "comment", str(a.pr), "-R", repo, "--body-file", str(path)).strip())
    return 0


def waiver(key):
    if not WAIVABLE.fullmatch(key):
        raise argparse.ArgumentTypeError(f"{key} cannot be waived; fix it")
    return key


def full_sha(text):
    if not re.fullmatch(r"[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError("give the full 40-character commit")
    return text


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, run in (("review", cmd_review), ("gate", cmd_gate), ("merge", cmd_merge)):
        p = sub.add_parser(name)
        p.set_defaults(run=run)
        p.add_argument("pr", type=int)
        p.add_argument("--by", choices=AGENTS, required=True)
        p.add_argument("--repo")
        p.add_argument("--gh-user")
        if name != "gate":
            p.add_argument("--head", type=full_sha, required=True)
        if name == "review":
            p.add_argument("--model", required=True)
            p.add_argument("--verdict", choices=("approve", "changes"), required=True)
            p.add_argument("--door", choices=("two-way", "one-way"), required=True)
            p.add_argument("--body-file", required=True)
        else:
            p.add_argument("--base")
            p.add_argument("--waive", type=waiver, action="append", default=[])
    a = ap.parse_args()
    try:
        gh = GitHub(a.gh_user)
        info = gh.json("repo", "view", *([a.repo] if a.repo else []), "--json",
                       "nameWithOwner,defaultBranchRef,squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed")
        return a.run(gh, info, a)
    except (Failure, OSError) as e:
        print(f"pr: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
