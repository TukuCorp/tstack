"""Tests for the phone updates and the number of lanes at once in scripts/afk.py (added 2027-01-02: a run sat at the
five-hour limit for three hours and the owner was never told)."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import afk  # noqa: E402

T0 = 1_800_000_000
MIN, HOUR = 60, 3600


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Run the real watch loop with fake lanes, quota and clock. Returns [(minute, text)] of phone messages and the log."""
    def go(minutes, five=lambda m: 80, on_tick=lambda m: None, state=lambda m, r: "working", phone=lambda m: True, **kw):
        c = {"harness": "agy", "level": 100, "week_used": 20, "start_at": T0, "week_resets": T0 + 90 * HOUR, "repos": ["a", "b"],
             "boss": "t9", "argv": [], "pool": ["a", "b", "c", "d"], **kw}
        c["folders"] = {r: str(tmp_path) for r in c["repos"]}
        (tmp_path / "run.json").write_text(json.dumps(c), "utf-8")
        clock, got = [T0], []
        minute = lambda: (clock[0] - T0) / MIN

        def fake(args, cwd=None, **_):
            if args[0] == "hermes":
                if not phone(minute()):
                    raise RuntimeError("hermes exit 1")
                got.append((round(minute()), args[-1]))
            if args[:2] == ["git", "rev-list"]:
                return "2"
            return '{"terminals": []}' if args[:2] == ["hc", "ls"] else '{"started": true}'

        def sleep(s):
            clock[0] += s
            on_tick(minute())
            if minute() >= minutes:
                (tmp_path / "cancel").touch()
                for r in c["repos"]:
                    if not (tmp_path / f"{r}.done").exists():
                        (tmp_path / f"{r}.done").write_text("merged", "utf-8")
        monkeypatch.setattr(afk, "run", fake)
        monkeypatch.setattr(afk, "default_branch", lambda d: "main")
        monkeypatch.setattr(afk, "launch", lambda cfg, here, r: "t-" + r)
        monkeypatch.setattr(afk, "terminal", lambda t: {"state": state(minute(), t[2:]), "since": T0})
        monkeypatch.setattr(afk, "quota", lambda h: {"five_left": five(minute()), "week_used": 30, "week_resets": None, "five_resets": T0 + 200 * MIN})
        monkeypatch.setattr(afk.time, "time", lambda: clock[0])
        monkeypatch.setattr(afk.time, "sleep", sleep)
        monkeypatch.setattr(afk.ctypes, "windll", type("W", (), {"kernel32": type("K", (), {"SetThreadExecutionState": staticmethod(lambda f: 0)})}))
        afk.watch(tmp_path)
        return got, (tmp_path / "watch.log").read_text("utf-8")
    return go


def test_the_phone_hears_when_quota_runs_out_and_when_it_is_back(run):
    got, _ = run(260, five=lambda m: 1 if 30 <= m < 200 else 80)
    out = [x for x in got if "used up" in x[1]]
    back = [x for x in got if "is back" in x[1]]
    assert len(out) == len(back) == 1
    assert 30 <= out[0][0] <= 34 and 200 <= back[0][0] <= 204
    clock = afk.dt.datetime.fromtimestamp(T0 + 200 * MIN)
    assert f"{clock:%H:%M}" in out[0][1] and "2 lanes" in out[0][1]
    assert not [x for x in got if 34 < x[0] < 200]  # nothing changes during the pause, so no summaries


def test_a_summary_comes_every_hour_with_state_merges_and_quota(run):
    got, _ = run(150)
    hourly = [x for x in got if "five-hour quota" in x[1]]
    assert [round(m / 60) for m, _ in hourly] == [1, 2]
    assert "a working, 2 merges" in hourly[0][1] and "30% of the week used" in hourly[0][1]


def test_summaries_can_be_turned_off_but_events_still_come(run):
    got, _ = run(150, updates=0)
    assert not [x for x in got if "five-hour quota" in x[1]] and "Started: a, b" in got[0][1]


def test_a_finished_lane_and_a_lane_at_a_prompt_are_told_once(run, tmp_path):
    def on_tick(m):
        if m >= 20 and not (tmp_path / "a.done").exists():
            (tmp_path / "a.done").write_text("parked", "utf-8")
    got, _ = run(28, on_tick=on_tick, state=lambda m, r: "blocked" if r == "b" else "working")
    text = "\n".join(t for _, t in got)
    assert text.count("a: finished, some work parked") == 1 and text.count("b: waits at a prompt") == 1


def test_client_repo_names_stay_off_the_phone(run):
    got, _ = run(70, pool=["a"])
    text = "\n".join(t for _, t in got)
    assert "a working" in text and "lane 2 working" in text and "b" not in text.replace("lane", "").split()


def test_an_update_that_did_not_arrive_is_sent_again(run):
    got, log = run(20, phone=lambda m: m >= 5)
    assert "FAILED phone" in log and sum("Started: a, b" in t for _, t in got) == 1


def test_four_lanes_start_at_once_when_asked(run):
    _, log = run(10, repos=["a", "b", "c", "d"], parallel=4)
    assert all(f"('launch', '{r}')" in log.splitlines()[0] for r in "abcd")


def test_the_number_of_lanes_can_be_raised_during_a_run(run, tmp_path, monkeypatch, capsys):
    def on_tick(m):
        if m >= 10 and not (tmp_path / "lanes").exists():
            monkeypatch.setattr(afk.sys, "argv", ["afk.py", "lanes", "--run", str(tmp_path), "4"])
            afk.main()
    _, log = run(20, repos=["a", "b", "c"], on_tick=on_tick)
    first, later = log.splitlines()[0], next(x for x in log.splitlines() if "('launch', 'c')" in x)
    assert "('launch', 'b')" in first and later != first and "early pass" in later


def test_more_lanes_wrap_up_earlier():
    # 2 January: four agy lanes used about a point a minute, so 2 points left was two minutes.
    assert afk.wrap_points({"harness": "agy"}) == 2 and afk.wrap_points({"harness": "agy", "parallel": 4}) == 4
    assert afk.wrap_points({"harness": "claude", "parallel": 1}) == 1


def test_start_stores_lanes_and_updates(tmp_path, monkeypatch, capsys):
    def call(*args):
        monkeypatch.setattr(afk.sys, "argv", ["afk.py", "start", "--run", str(tmp_path), "--harness", "agy", "--boss", "t9", *args])
        try:
            afk.main()
        except SystemExit as e:
            return str(e)
        return capsys.readouterr().out
    monkeypatch.setattr(afk, "config", lambda: {"root": str(tmp_path), "runs": str(tmp_path / "runs"), "never": [], "pool": ["a"]})
    monkeypatch.setattr(afk, "blocker", lambda h, c, n: None)
    monkeypatch.setattr(afk, "quota", lambda h: {"five_left": 80, "week_used": 20, "week_resets": None, "five_resets": None})
    monkeypatch.setattr(afk, "run", lambda args, cwd=None, **kw: "started")
    for r in "abcd":
        (tmp_path / f"{r}.md").write_text("x", "utf-8")
    assert "at most 3 repos" in call("--repos", "a,b,c,d")
    call("--repos", "a,b,c,d", "--lanes", "4", "--updates", "30")
    c = json.loads((tmp_path / "run.json").read_text("utf-8"))
    assert (c["parallel"], c["updates"], c["pool"]) == (4, 30, ["a"])
