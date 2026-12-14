"""Integration tests for pr.py: real git repos, and a fake gh at the process boundary (shapes copied from gh 2.x output).

Run: python -X utf8 -m pytest <this file>
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PR_PY = Path(__file__).resolve().parents[1] / "scripts" / "pr.py"

FAKE_GH = r'''
import json, os, sys
p = os.environ["FAKE_GH_STATE"]
s = json.load(open(p, encoding="utf-8"))
a = sys.argv[1:]
s["calls"].append(a)
s["tokens"].append(os.environ.get("GH_TOKEN", ""))
def save():
    json.dump(s, open(p, "w", encoding="utf-8"))
def out(x):
    save(); sys.stdout.buffer.write((x if isinstance(x, str) else json.dumps(x)).encode("utf-8")); sys.exit(0)
def die(msg):
    save(); sys.stderr.write(msg); sys.exit(1)
j = " ".join(a)
if a[:2] == ["auth", "token"]: out("tok-" + a[a.index("--user") + 1])
if a[:2] == ["repo", "view"]: out(s["repo"])
if a[:2] == ["pr", "view"]:
    if s.get("mergeable_after"):
        s["mergeable_after"] -= 1
        out({**s["pr"], "mergeable": "UNKNOWN"})
    out(s["pr"])
if a[:2] == ["pr", "list"]: out(s["children"])
if a[:2] == ["pr", "comment"]:
    body = open(a[a.index("--body-file") + 1], encoding="utf-8").read()
    s["pr"]["comments"].append({"body": body, "viewerDidAuthor": True, "createdAt": "2026-12-14T10:00:%02dZ" % len(s["pr"]["comments"])})
    out("https://github.com/o/r/pull/7#issuecomment-1")
if a[:2] == ["pr", "merge"]:
    if a[a.index("--match-head-commit") + 1] != s["pr"]["headRefOid"]: die("head moved")
    if not s.get("queue"):
        s["pr"]["state"] = "MERGED"; s["pr"]["mergeCommit"] = {"oid": "f" * 40}
    out("")
if a[0] == "api":
    if "graphql" in a: out({"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": s["threads"], "pageInfo": {"hasNextPage": s.get("more_threads", False)}}}}}})
    if "DELETE" in a: out("")
    if "/pulls/7/files" in j: out("\n".join(s["files"]))
    if "/contents/.github/workflows/" in j: out(s["workflows"][[x for x in a if "/contents/" in x][0].split("/workflows/")[1].split("?")[0]])
    if "/contents/.github/workflows" in j:
        if not s["workflows"]: die("gh: Not Found (HTTP 404)")
        out([{"name": n} for n in s["workflows"]])
    if "/compare/" in j: out(s["base_files"] if "/compare/mb..." in j else {"behind_by": s["behind"], "merge_base_commit": {"sha": "mb"}})
die("fake gh: unhandled " + j)
'''

class World:
    def __init__(self, tmp):
        self.tmp, self.repo = tmp, tmp / "r"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
        self.head = self.git("rev-parse", "HEAD").strip()
        (tmp / "gh.py").write_text(FAKE_GH, encoding="utf-8")
        self.path = tmp / "state.json"
        self.state = {
            "calls": [], "tokens": [], "threads": [], "children": [], "files": ["app.py"],
            "workflows": {"ci.yml": "on:\n  pull_request:\n"}, "behind": 0, "base_files": "",
            "repo": {"nameWithOwner": "o/r", "defaultBranchRef": {"name": "main"}, "squashMergeAllowed": True,
                     "mergeCommitAllowed": True, "rebaseMergeAllowed": True},
            "pr": {"number": 7, "url": "https://github.com/o/r/pull/7", "state": "OPEN", "isDraft": False,
                   "baseRefName": "main", "headRefName": "fix/x", "headRefOid": self.head, "mergeable": "MERGEABLE",
                   "reviewDecision": "", "isCrossRepository": False, "mergeCommit": None,
                   "comments": [], "statusCheckRollup": [self.check("test", "SUCCESS")]}}

    @staticmethod
    def check(name, conclusion, started="2026-12-14T09:00:00Z", status="COMPLETED"):
        return {"__typename": "CheckRun", "name": name, "workflowName": "CI", "status": status,
                "conclusion": conclusion, "startedAt": started}

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True).stdout

    def pr(self, *args, cwd=None):
        self.path.write_text(json.dumps(self.state), encoding="utf-8")
        env = {**os.environ, "PR_GH": str(self.tmp / "gh.py"), "FAKE_GH_STATE": str(self.path), "PR_RETRY_SECONDS": "0"}
        env.pop("GH_TOKEN", None)
        r = subprocess.run([sys.executable, "-X", "utf8", str(PR_PY), *args], cwd=cwd or self.repo, env=env,
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.state = json.loads(self.path.read_text(encoding="utf-8"))
        return r

    def review(self, by="agy", verdict="approve", door="two-way", head=None):
        body = self.tmp / "review.md"
        body.write_text("No blockers. Ran the tests.", encoding="utf-8")
        return self.pr("review", "7", "--head", head or self.head, "--by", by, "--model", "Gemini 4 Neon (Medium)",
                         "--verdict", verdict, "--door", door, "--body-file", str(body))

    def verified(self, verdict="verified", head=None, patch="null"):
        d = self.repo / "reports"
        d.mkdir(exist_ok=True)
        (d / f"verify-20261214-{len(list(d.iterdir())):04d}.md").write_text(
            f"---\nverdict: {verdict}\nhead_sha: {head or self.head}\npatch_id: {patch}\n---\n", encoding="utf-8")

    def gate(self, *extra):
        return self.pr("gate", "7", "--by", "claude", *extra)

    def merge(self, *extra, head=None):
        return self.pr("merge", "7", "--by", "claude", "--head", head or self.head, *extra)

    def merges(self):
        return [c for c in self.state["calls"] if c[:2] == ["pr", "merge"]]


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


@pytest.fixture
def ready(w):
    assert w.review().returncode == 0
    w.verified()
    return w


def blocked(r, key):
    assert r.returncode == 1, r.stdout + r.stderr
    assert f"- {key}:" in r.stdout, r.stdout


def test_merges_exact_head_confirms_and_deletes_branch(ready):
    r = ready.merge()
    assert r.returncode == 0, r.stdout + r.stderr
    assert ready.merges() == [["pr", "merge", "7", "-R", "o/r", "--squash", "--match-head-commit", ready.head]]
    assert "MERGED" in r.stdout and "f" * 40 in r.stdout
    assert any("DELETE" in c and "repos/o/r/git/refs/heads/fix/x" in c for c in ready.state["calls"])


def test_gate_never_merges(ready):
    assert ready.gate().returncode == 0
    assert ready.merges() == []


def test_unreviewed_and_unverified_reports_both(w):
    r = w.merge()
    blocked(r, "review")
    blocked(r, "verify")
    assert w.merges() == []


def test_own_review_does_not_count(w):
    w.verified()
    w.review(by="claude")
    blocked(w.gate(), "review")


def test_review_comment_from_another_account_does_not_count(ready):
    ready.state["pr"]["comments"][0]["viewerDidAuthor"] = False
    blocked(ready.gate(), "review")


def test_latest_verdict_wins(ready):
    ready.review(verdict="changes")
    blocked(ready.gate(), "review")
    ready.review(verdict="approve")
    assert ready.gate().returncode == 0


def test_any_new_commit_needs_a_new_review(ready):
    # git patch-id ignores whitespace, so "same patch" once let an indentation change keep its approval (PR #2, R1).
    ready.state["pr"]["headRefOid"] = "a" * 40
    ready.verified(head="a" * 40)
    blocked(ready.gate(), "review")


def test_review_refuses_a_head_the_pr_no_longer_has(w):
    assert w.review(head="b" * 40).returncode == 1
    assert w.state["pr"]["comments"] == []


def test_merge_refuses_moved_head(ready):
    blocked(ready.merge(head="b" * 40), "head-moved")
    assert ready.merges() == []


@pytest.mark.parametrize("verdict,patch", [("partial", "null"), ("refuted", "null"), ("verified", "abc123")])
def test_only_a_clean_verified_report_counts(w, verdict, patch):
    w.review()
    w.verified(verdict=verdict, patch=patch)
    blocked(w.gate(), "verify")


def test_text_after_the_report_header_cannot_change_the_verdict(w):
    w.review()
    w.verified(verdict="refuted")
    report = next((w.repo / "reports").iterdir())
    report.write_text(report.read_text(encoding="utf-8") + "\n# Verify\nverdict: verified\n", encoding="utf-8")
    blocked(w.gate(), "verify")


def test_docs_and_tests_only_need_no_verify(w):
    w.review()
    w.state["files"] = ["README.md", "docs/a.html", "tests/test_x.py"]
    assert w.gate().returncode == 0


def test_red_and_pending_checks_block_and_rerun_replaces_old_result(ready):
    ready.state["pr"]["statusCheckRollup"] = [ready.check("test", "FAILURE")]
    blocked(ready.gate(), "check:test")
    ready.state["pr"]["statusCheckRollup"].append(ready.check("test", "SUCCESS", started="2026-12-14T09:30:00Z"))
    assert ready.gate().returncode == 0
    ready.state["pr"]["statusCheckRollup"].append(ready.check("lint", "", status="IN_PROGRESS"))
    blocked(ready.gate(), "check:lint")
    ready.state["pr"]["statusCheckRollup"] = [{"__typename": "StatusContext", "context": "deploy", "state": "ERROR"}]
    blocked(ready.gate(), "check:deploy")


@pytest.mark.parametrize("started", [None, "0001-01-01T00:00:00Z"])
def test_queued_rerun_hides_the_old_green_result(ready, started):
    ready.state["pr"]["statusCheckRollup"].append(ready.check("test", "", started=started, status="QUEUED"))
    blocked(ready.gate(), "check:test")


def test_no_reported_checks_blocks_only_when_ci_runs_on_prs(ready):
    ready.state["pr"]["statusCheckRollup"] = []
    blocked(ready.gate(), "checks-missing")
    ready.state["workflows"] = {"t.yml": "on: pull_request_target\n"}
    blocked(ready.gate(), "checks-missing")
    ready.state["workflows"] = {"cron.yml": "on:\n  schedule:\n"}
    assert ready.gate().returncode == 0
    ready.state["workflows"] = {}
    r = ready.gate()
    assert r.returncode == 0 and "no CI" in r.stdout


def test_base_change_blocks_only_when_files_overlap(ready):
    ready.state["behind"], ready.state["base_files"] = 2, "other.py"
    assert ready.gate().returncode == 0
    ready.state["base_files"] = "other.py\napp.py"
    blocked(ready.gate(), "behind")


@pytest.mark.parametrize("field,value,key", [
    ("state", "CLOSED", "not-open"), ("isDraft", True, "draft"), ("mergeable", "CONFLICTING", "conflict"),
    ("mergeable", "UNKNOWN", "conflict"), ("baseRefName", "fix/parent", "base"),
    ("reviewDecision", "CHANGES_REQUESTED", "changes-requested")])
def test_pr_state_blocks(ready, field, value, key):
    ready.state["pr"][field] = value
    blocked(ready.gate(), key)


def test_waits_for_github_to_compute_mergeability(ready):
    ready.state["mergeable_after"] = 2
    assert ready.gate().returncode == 0


def test_more_threads_than_one_page_blocks(ready):
    ready.state["more_threads"] = True
    blocked(ready.gate(), "threads")


def test_unresolved_thread_and_one_way_door_block(w):
    w.verified()
    w.review(door="one-way")
    w.state["threads"] = [{"isResolved": False}, {"isResolved": True}]
    r = w.gate()
    blocked(r, "one-way")
    blocked(r, "threads")


def test_waiver_is_named_reported_and_never_covers_a_conflict(w):
    w.verified()
    w.review(door="one-way")
    r = w.merge("--waive", "one-way")
    assert r.returncode == 0 and "waived: one-way" in r.stdout
    w.state["pr"].update(state="OPEN", mergeable="CONFLICTING")
    assert w.gate("--waive", "conflict").returncode == 2


def test_queued_merge_is_not_reported_as_merged(ready):
    ready.state["queue"] = True
    r = ready.merge()
    assert r.returncode == 1 and "not merged" in r.stdout


def test_keeps_branch_when_another_pr_builds_on_it(ready):
    ready.state["children"] = [{"number": 8}]
    assert ready.merge().returncode == 0
    assert not any("DELETE" in c for c in ready.state["calls"])


def test_gh_user_token_is_used_for_every_call(ready):
    ready.state["calls"], ready.state["tokens"] = [], []
    assert ready.gate("--gh-user", "alt").returncode == 0
    pairs = list(zip(ready.state["calls"], ready.state["tokens"]))
    assert all(t == "tok-alt" for c, t in pairs if c[:2] != ["auth", "token"])


def test_review_comment_names_the_model_and_hides_the_receipt(w):
    r = w.review()
    body = w.state["pr"]["comments"][0]["body"]
    assert r.returncode == 0 and "Gemini 4 Neon (Medium)" in body and "No blockers" in body
    assert body.startswith("<!-- merge-review ")


def test_help_lists_commands():
    r = subprocess.run([sys.executable, str(PR_PY), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and all(c in r.stdout for c in ("review", "gate", "merge"))
