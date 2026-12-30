"""Tests for scripts/afk.py: the watcher's decisions, and repo picking against real temporary git repos."""
import json
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import afk  # noqa: E402

T0 = 1_800_000_000
MIN, HOUR = 60, 3600


def cfg(**kw):
    c = {"level": 40, "start_at": T0 + 10 * MIN, "week_resets": T0 + 90 * HOUR, "repos": ["a", "b", "c"]}
    c.update(kw)
    return c


def q(five=80, used=20):
    return {"five_left": five, "week_used": used}


def running(*repos, started=T0, c=None):
    """State of a started run in which the given repos have live lanes."""
    st = afk.new_state(c or cfg())
    st.update(started=started, deadline=started + 12 * HOUR)
    for r in repos:
        st["lanes"][r].update(status="running", t="t-" + r)
    return st


def term(state="working", since=T0):
    return {"state": state, "since": since}


def kinds(acts):
    return [a[:2] for a in acts if a[0] != "boss"]


# --- the launch card ---

def test_card_waits_then_starts_by_itself():
    st = afk.new_state(cfg())
    assert afk.decide(T0 + 9 * MIN, q(), {}, {}, set(), cfg(), st) == []
    acts = afk.decide(T0 + 10 * MIN, q(), {}, {}, set(), cfg(), st)
    assert kinds(acts) == [("launch", "a"), ("launch", "b")]


def test_go_starts_early_and_cancel_ends():
    assert ("launch", "a") in kinds(afk.decide(T0, q(), {}, {}, {"go"}, cfg(), afk.new_state(cfg())))
    acts = afk.decide(T0, q(), {}, {}, {"cancel"}, cfg(), afk.new_state(cfg()))
    assert kinds(acts)[0][0] == "end"


# --- lanes ---

def test_claude_lanes_start_in_code_mode():
    argv = afk.LANE_ARGV["claude"]
    assert not any('"' in a for a in argv)  # PowerShell 5.1 would strip them and the lane would not start
    settings = pathlib.Path(argv[argv.index("--settings") + 1])
    assert json.loads(settings.read_text("utf-8"))["env"]["CLAUDE_CODE_EXPERIMENTAL_CODE_MODE"] == "1"


def test_third_lane_starts_when_one_finishes():
    st, terms = running("a", "b"), {"a": term(), "b": term()}
    assert afk.decide(T0, q(), terms, {}, set(), cfg(), st) == []
    assert kinds(afk.decide(T0, q(), terms, {"a": "merged"}, set(), cfg(), st)) == [("launch", "c")]


def test_run_ends_when_every_lane_is_done():
    st = running("a", "b", "c")
    acts = afk.decide(T0, q(), {}, {"a": "merged", "b": "parked", "c": "nothing"}, set(), cfg(), st)
    assert kinds(acts)[-1][0] == "end"
    assert "1 merged, 1 parked, 1 nothing" in acts[-1][1]


def test_idle_lane_is_reminded_once_then_stalled():
    st, idle = running("a", "b"), {"a": term("idle"), "b": term()}
    seen, now = [], T0 + 5 * MIN
    while now < T0 + HOUR:
        seen += kinds(afk.decide(now, q(), idle, {}, set(), cfg(), st))
        now += 3 * MIN
    assert seen.count(("send", "a")) == 1
    assert st["lanes"]["a"]["status"] == "stalled"
    assert ("launch", "c") in seen


def test_blocked_lane_is_never_messaged_and_gives_up_its_slot():
    st, terms = running("a", "b"), {"a": term("blocked"), "b": term()}
    first = afk.decide(T0 + 15 * MIN, q(), terms, {}, set(), cfg(), st)
    assert [a[0] for a in first] == ["boss"] and "t-a" in first[0][1]
    assert afk.decide(T0 + 30 * MIN, q(), terms, {}, set(), cfg(), st) == []
    # Its terminal is closed first, so a third lane never runs beside two live ones.
    assert kinds(afk.decide(T0 + 45 * MIN, q(), terms, {}, set(), cfg(), st)) == [("kill", "a"), ("launch", "c")]
    assert st["lanes"]["a"]["status"] == "stalled"


def test_block_after_an_earlier_reminder_is_still_reported():
    st = running("a", "b")
    at = lambda minute, state, since: afk.decide(T0 + minute * MIN, q(), {"a": term(state, T0 + since * MIN), "b": term()}, {}, set(), cfg(), st)
    assert kinds(at(12, "idle", 0)) == [("send", "a")]
    assert at(30, "working", 13) == []
    acts = at(60, "blocked", 45)
    assert [a[0] for a in acts] == ["boss"] and st["lanes"]["a"]["status"] == "running"


# --- limits ---

def test_wrap_up_two_points_before_the_level_and_no_launch_after():
    st, terms = running("a", "b"), {"a": term(), "b": term()}
    assert afk.decide(T0, q(used=37), terms, {}, set(), cfg(), st) == []
    assert kinds(afk.decide(T0, q(used=38), terms, {}, set(), cfg(), st)) == [("send", "a"), ("send", "b")]
    assert afk.decide(T0, q(used=39), terms, {}, set(), cfg(), st) == []
    acts = afk.decide(T0, q(used=39), {"b": term()}, {"a": "merged"}, set(), cfg(), st)
    assert ("launch", "c") not in kinds(acts)


def test_level_interrupts_working_lanes_and_ends():
    st = running("a", "b")
    acts = kinds(afk.decide(T0, q(used=40), {"a": term(), "b": term("idle")}, {}, set(), cfg(), st))
    assert acts[0] == ("interrupt", "a") and ("interrupt", "b") not in acts and acts[-1][0] == "end"


def test_weekly_reset_and_twelve_hours_both_end_the_run():
    for resets, end in ((T0 + 3 * HOUR, T0 + 3 * HOUR), (T0 + 90 * HOUR, T0 + 12 * HOUR)):
        c = cfg(week_resets=resets, start_at=T0)
        st = afk.new_state(c)
        afk.decide(T0, q(), {}, {}, set(), c, st)
        assert st["deadline"] == end
        for r in ("a", "b"):
            st["lanes"][r].update(status="running", t=r)
        terms = {"a": term(), "b": term()}
        assert afk.decide(end - 21 * MIN, q(), terms, {}, set(), c, st) == []
        assert kinds(afk.decide(end - 20 * MIN, q(), terms, {}, set(), c, st)) == [("send", "a"), ("send", "b")]
        # The week has reset, so used is back near 0: the run must still end.
        assert kinds(afk.decide(end, q(used=0), terms, {}, set(), c, st))[-1][0] == "end"


def test_five_hour_limit_holds_then_resumes():
    st, idle = running("a", "b"), {"a": term("error"), "b": term("idle")}
    assert afk.decide(T0 + HOUR, q(five=2), idle, {}, set(), cfg(), st) == []
    assert afk.decide(T0 + HOUR, q(five=5), idle, {}, set(), cfg(), st) == []
    assert kinds(afk.decide(T0 + 2 * HOUR, q(five=99), idle, {}, set(), cfg(), st)) == [("send", "a"), ("send", "b")]


def test_unreadable_quota_wraps_up_then_stops():
    st, terms, log = running("a", "b"), {"a": term(), "b": term()}, []
    for _ in range(10):
        log.append(kinds(afk.decide(T0, None, terms, {}, set(), cfg(), st)))
    assert log[4] == [("send", "a"), ("send", "b")] and log[9][-1][0] == "end"
    assert all(x == [] for i, x in enumerate(log) if i not in (4, 9))


# --- quota reading ---

def test_quota_reads_the_right_windows_and_rejects_stale():
    def doc(status, at="22:47:44"):
        return {"generatedAt": "2026-12-29T22:50:00.000Z", "providers": [{"state": {"status": status, "refreshedAt": f"2026-12-29T{at}.000Z"}, "windows": [
            {"id": "gemini_5h", "percentRemaining": 81},
            {"id": "gemini_weekly", "percentRemaining": 77, "resetsAt": "2027-01-03T00:46:21.000Z"}]}]}
    got = afk.parse_quota(doc("fresh"), "agy")
    assert (got["five_left"], got["week_used"]) == (81, 23) and got["week_resets"] > 0
    # Claude's quota endpoint rate-limits, and quota-axi then serves its last reading (seen live 2026-12-30).
    assert afk.parse_quota(doc("stale"), "agy") == got
    for old in (doc("stale", "22:30:00"), {"providers": [{"state": {"status": "error"}, "windows": []}]}):
        with pytest.raises(RuntimeError):
            afk.parse_quota(old, "agy")


# --- picking ---

def git(cwd, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repos(tmp_path, monkeypatch):
    def make(name, open_items=0):
        bare, d = tmp_path / f"{name}.git", tmp_path / name
        git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare))
        git(tmp_path, "clone", "-q", str(bare), str(d))
        git(d, "checkout", "-q", "-B", "main")
        (d / "activeContext.md").write_text("- [ ] x\n" * open_items + "- [x] y\n", "utf-8")
        git(d, "add", "."), git(d, "commit", "-qm", "one"), git(d, "push", "-q", "-u", "origin", "main")
        git(d, "remote", "set-head", "origin", "main")
        return d

    def config(**kw):
        p = tmp_path / "repos.json"
        p.write_text(json.dumps({"root": str(tmp_path), "runs": str(tmp_path), "pool": [], "named_only": [], "never": [], **kw}), "utf-8")
        monkeypatch.setattr(afk, "CONFIG", p)
        monkeypatch.setattr(afk, "trusted", lambda harness, d: d.name != "untrusted")
    make.config, make.root = config, tmp_path
    return make


def test_pick_ranks_ready_repos_and_explains_skips(repos):
    repos("busy", 12), repos("quiet", 1), repos("client", 20)
    (repos("dirty", 9) / "new.txt").write_text("x", "utf-8")
    git(repos("branchy", 9), "checkout", "-qb", "side")
    ahead = repos("ahead", 9)
    git(ahead, "commit", "-q", "--allow-empty", "-m", "unpushed")
    repos("untrusted", 9)
    repos.config(pool=["quiet", "busy", "dirty", "branchy", "ahead", "missing", "untrusted"], named_only=["client"], never=["rules"])
    got = afk.scan("claude", [], [])
    assert [c["repo"] for c in got["candidates"]] == ["busy", "quiet"]
    why = {s["repo"]: s["why"] for s in got["skipped"]}
    assert set(why) == {"dirty", "branchy", "ahead", "missing", "untrusted"}
    assert "side" in why["branchy"] and "unpushed" in why["ahead"]


def test_named_repo_joins_banned_and_never_do_not(repos):
    repos("one", 1), repos("two", 1), repos("client", 1), repos("rules", 1)
    repos.config(pool=["one", "two"], named_only=["client"], never=["rules"])
    got = afk.scan("claude", ["client", "rules"], ["two"])
    assert {c["repo"] for c in got["candidates"]} == {"one", "client"}
    assert next(c for c in got["candidates"] if c["repo"] == "client")["named"] is True
    assert [s["repo"] for s in got["skipped"]] == ["rules"]


def test_named_repo_with_loose_work_runs_with_a_warning(repos):
    (repos("dirty", 1) / "new.txt").write_text("x", "utf-8")
    repos("untrusted", 1)
    repos.config(pool=["dirty"])
    got = afk.scan("claude", ["dirty", "untrusted", "missing"], [])
    assert [(c["repo"], c["warning"]) for c in got["candidates"]] == [("dirty", "uncommitted files")]
    assert {s["repo"] for s in got["skipped"]} == {"untrusted", "missing"}


def test_folder_trust_is_read_per_harness(tmp_path, monkeypatch):
    monkeypatch.setattr(afk.pathlib.Path, "home", lambda: tmp_path)
    repo = tmp_path / "work" / "one"
    (tmp_path / ".gemini/antigravity-cli").mkdir(parents=True)
    agy = tmp_path / ".gemini/antigravity-cli/settings.json"
    claude = tmp_path / ".claude.json"
    # A trusted parent folder does not cover a git repo inside it, in either harness (tested 2026-12-30).
    for folder, want in ((tmp_path / "work", False), (repo, True)):
        claude.write_text(json.dumps({"projects": {folder.as_posix(): {"hasTrustDialogAccepted": True}}}), "utf-8")
        agy.write_text(json.dumps({"trustedWorkspaces": [str(folder)]}), "utf-8")
        assert afk.trusted("claude", repo) is want and afk.trusted("agy", repo) is want
    claude.write_text(json.dumps({"projects": {repo.as_posix(): {"hasTrustDialogAccepted": False}}}), "utf-8")
    assert afk.trusted("claude", repo) is False


def test_recent_run_lowers_the_score(repos):
    repos("one", 5), repos("two", 5)
    repos.config(pool=["one", "two"])
    d = repos.root / "afk-2026-12-30"
    d.mkdir()
    (d / "run.json").write_text(json.dumps({"repos": ["one", "two"], "created": afk.time.time() - 86400}), "utf-8")
    parts = lambda: {c["repo"]: c["parts"]["recent_run"] for c in afk.scan("claude", [], [])["candidates"]}
    assert parts() == {"one": 0, "two": 0}  # cancelled on the card: nothing ran
    (d / "state.json").write_text(json.dumps({"lanes": {"one": {"t": "t1"}, "two": {"t": None}}}), "utf-8")
    assert parts() == {"one": -30, "two": 0}


def test_default_branch_is_found_without_origin_head(repos):
    d = repos("one", 1)
    git(d, "remote", "set-head", "origin", "--delete")
    assert afk.loose_work(d) is None


def test_commands_before_the_start(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(afk.sys, "argv", ["afk.py", "status", "--run", str(tmp_path)])
    (tmp_path / "run.json").write_text(json.dumps({"start_at": T0, "repos": ["one"]}), "utf-8")
    afk.main()
    assert "waiting" in capsys.readouterr().out


def test_approved_vision_counts_from_either_place(repos):
    # A vision approved in STRATEGY.md or VISION.md shows up in the masterplan's scan, not in vision_draft.
    for name, state in (("draft", {"narrative": {"vision_draft": {"approved_date": "2026-12-01"}}}),
                        ("file", {"scan": {"vision": {"status": "approved"}}, "narrative": {}}),
                        ("guess", {"scan": {"vision": {"status": "missing"}}, "narrative": {"vision_draft": {"identity": "x"}}})):
        d = repos(name)
        (d / "reports").mkdir()
        (d / "reports/masterplan.state.json").write_text(json.dumps(state), "utf-8")
        assert afk.score(d, 0)["vision_approved"] is (name != "guess")


def test_level_defaults_and_refusal():
    assert afk.pick_level(None, 28) == 38
    assert afk.pick_level(None, 95) == 100
    assert afk.pick_level(40, 28) == 40
    with pytest.raises(SystemExit):
        afk.pick_level(30, 28)
