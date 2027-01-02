"""Tests for lanes that go on in a fresh conversation, the status page and the pace warning in scripts/afk.py.

Added 2027-01-02: each lane had done its whole list in one conversation, so 96% of the tokens were old text read again,
and after the five-hour pause four cold conversations cost a fifth of the next window."""
import json
import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import afk  # noqa: E402

T0 = 1_800_000_000
MIN, HOUR = 60, 3600


@pytest.fixture
def run(tmp_path, monkeypatch):
    """The real watch loop with fake terminals. Every start gives a new terminal; log holds (minute, what, terminal or text)."""
    def go(minutes, on_tick=lambda m: None, five=lambda m: 80, state=lambda m, t: "working", helper=lambda m, t: False, kill_works=True, repos=("a",)):
        c = {"harness": "agy", "level": 100, "week_used": 20, "start_at": T0, "week_resets": T0 + 90 * HOUR, "repos": list(repos), "boss": "t9",
             "argv": [], "updates": 0, "pool": list(repos), "folders": {r: str(tmp_path) for r in repos}}
        (tmp_path / "run.json").write_text(json.dumps(c), "utf-8")
        clock, log, dead, n = [T0], [], set(), [0]
        minute = lambda: round((clock[0] - T0) / MIN, 1)

        def fake(args, cwd=None, **_):
            if args[:2] == ["hc", "ls"]:
                return json.dumps({"terminals": [{"state": "live", "status": "working", "parent": f"t{i}"} for i in range(1, n[0] + 1) if helper(minute(), f"t{i}")]})
            if args[:2] == ["hc", "get"]:
                t = args[2]
                return json.dumps({"state": "exited"} if t in dead else {"state": "live", "status": {"state": "idle" if t not in told else state(minute(), t)}, "status_ms": (T0 + 1) * 1000})
            if args[:2] == ["hc", "read"]:
                return "the same screen"
            if args[0] == "herdr-app":
                n[0] += 1
                log.append((minute(), "start", f"t{n[0]}"))
                return json.dumps({"terminal": f"t{n[0]}"})
            if args[:2] == ["hc", "kill"]:
                log.append((minute(), "kill", args[2]))
                if not kill_works:
                    raise RuntimeError("hc kill exit 1")
                dead.add(args[2])
            if args[:2] == ["hc", "send"]:
                told.add(args[-2])
                log.append((minute(), "send " + args[-2], args[-1]))
                return '{"started": true}'
            if args[0] == "hermes":
                log.append((minute(), "phone", args[-1]))
            return ""
        told = set()

        def sleep(s):
            clock[0] += s
            on_tick(minute())
            if minute() >= minutes:
                (tmp_path / "cancel").touch()
                for r in repos:
                    (tmp_path / f"{r}.done").write_text("merged", "utf-8")
        monkeypatch.setattr(afk, "run", fake)
        monkeypatch.setattr(afk, "merges", lambda folder, since: 2)
        monkeypatch.setattr(afk, "quota", lambda h: {"five_left": five(minute()), "week_used": 30, "week_resets": None, "five_resets": T0 + 200 * MIN})
        monkeypatch.setattr(afk.time, "time", lambda: clock[0])
        monkeypatch.setattr(afk.time, "sleep", sleep)
        monkeypatch.setattr(afk.ctypes, "windll", type("W", (), {"kernel32": type("K", (), {"SetThreadExecutionState": staticmethod(lambda f: 0)})}))
        afk.watch(tmp_path)
        return log
    return go


@pytest.fixture
def call(tmp_path, monkeypatch, capsys):
    def go(*args):
        monkeypatch.setattr(afk.sys, "argv", ["afk.py", args[0], "--run", str(tmp_path), *args[1:]])
        try:
            afk.main()
        except SystemExit as e:
            return str(e)
        return capsys.readouterr().out
    return go


def starts(log):
    return [(m, t) for m, what, t in log if what == "start"]


def sent(log, t):
    return [text for _, what, text in log if what == "send " + t]


def test_a_lane_goes_on_in_a_fresh_conversation_when_it_asks(run, tmp_path):
    asked = []

    def on_tick(m):
        if m >= 10 and not asked:
            asked.append(m)
            (tmp_path / "a-handover.md").write_text("x", "utf-8")
            (tmp_path / "a.next").touch()
    log = run(20, on_tick=on_tick)
    assert [t for _, t in starts(log)] == ["t1", "t2"]
    what = [(w, t) for _, w, t in log if w in ("start", "kill")]
    assert what == [("start", "t1"), ("kill", "t1"), ("start", "t2")]  # never two agents in one folder
    assert starts(log)[1][0] - asked[0] < 1  # noticed at once, not at the next quota reading
    assert "a.md" in sent(log, "t2")[0] and "a-handover.md" in sent(log, "t2")[0]
    assert not (tmp_path / "a.next").exists()


def stops(m, t):
    return "error" if t == "t1" and m >= 30 else "working"


def test_after_a_long_pause_a_lane_starts_fresh(run):
    long = run(220, five=lambda m: 1 if 30 <= m < 200 else 80, state=stops)
    assert [t for _, t in starts(long)] == ["t1", "t2"] and 200 <= starts(long)[1][0] <= 204
    assert "git status" in sent(long, "t2")[0] and "left no handover" in sent(long, "t2")[0]


def test_after_a_short_pause_a_lane_goes_on_in_the_same_conversation(run):
    log = run(60, five=lambda m: 1 if 30 <= m < 40 else 80, state=stops)
    assert len(starts(log)) == 1 and sum("limit has reset" in text for text in sent(log, "t1")) == 1


def test_a_pause_leaves_prompts_and_working_helpers_alone(run):
    five = lambda m: 1 if 30 <= m < 100 else 80
    assert len(starts(run(104, five=five, state=lambda m, t: "blocked" if m > 20 else "working"))) == 1


def test_a_lane_whose_helper_works_is_sent_on_after_a_pause(run):
    log = run(104, five=lambda m: 1 if 30 <= m < 100 else 80, state=lambda m, t: "idle" if m > 30 else "working", helper=lambda m, t: m > 30)
    assert len(starts(log)) == 1 and any("limit has reset" in x for x in sent(log, "t1"))


def test_a_lane_frozen_after_a_long_pause_starts_fresh(run):
    log = run(120, five=lambda m: 1 if 30 <= m < 100 else 80)
    assert [t for _, t in starts(log)] == ["t1", "t2"] and starts(log)[1][0] > 104


def test_no_second_agent_when_the_old_one_cannot_be_stopped(run, tmp_path):
    log = run(20, on_tick=lambda m: (tmp_path / "a.next").touch() if 10 <= m < 10.2 else None, kill_works=False)
    assert len(starts(log)) == 1


def test_lanes_write_a_handover_before_the_quota_runs_out_and_when_a_talk_gets_long(run):
    log = run(40, five=lambda m: 80 if m < 10 else 9)
    notes = [x for x in sent(log, "t1") if "a-handover.md" in x]
    assert sum("nearly used up" in x for x in notes) == 1 and sum("conversation is getting long" in x for x in notes) == 1


def test_next_needs_a_new_handover_and_a_running_run(call, tmp_path):
    st = afk.new_state({"week_used": 20, "repos": ["a"]})
    st["lanes"]["a"].update(status="running", t="t1", since=T0)
    (tmp_path / "state.json").write_text(json.dumps(st), "utf-8")
    assert "handover" in call("next", "--repo", "a")
    hand = tmp_path / "a-handover.md"
    hand.write_text("x", "utf-8")
    os.utime(hand, (T0 - 5, T0 - 5))
    assert "handover" in call("next", "--repo", "a") and not (tmp_path / "a.next").exists()
    os.utime(hand, (T0 + 5, T0 + 5))
    assert "ok" in call("next", "--repo", "a") and (tmp_path / "a.next").exists()
    st["wrapped"] = "time is up"
    (tmp_path / "state.json").write_text(json.dumps(st), "utf-8")
    assert "done" in call("next", "--repo", "a")
    assert "not running" in call("next", "--repo", "zz")


def test_the_phone_is_warned_once_when_the_pace_is_too_fast(run):
    fast = [(m, t) for m, w, t in run(60, five=lambda m: max(20, 90 - 2 * m)) if w == "phone" and "At this pace" in t]
    assert len(fast) == 1 and fast[0][0] < 30
    near = [f"{afk.dt.datetime.fromtimestamp(T0 + m * MIN):%H:%M}" for m in (44, 45, 46)]
    assert any(x in fast[0][1].split("It is back")[0] for x in near)


def test_a_slow_pace_gives_no_warning(run):
    assert not [1 for _, w, t in run(60, five=lambda m: 90 - m // 10) if w == "phone" and "At this pace" in t]


def test_the_status_page_shows_lanes_and_quota_and_escapes_text(run, tmp_path):
    seen = []

    def on_tick(m):
        if 12 <= m < 12.2:
            (tmp_path / "messages.log").write_text("01-02 10:00 sent a -> boss: <script>x</script>\n", "utf-8")
        if 19 <= m < 19.2:
            seen.append((tmp_path / "status.html").read_text("utf-8"))
    run(20, on_tick=on_tick)
    assert "80%" in seen[0] and ">a<" in seen[0] and "2 merges" in seen[0] and "working" in seen[0]
    assert "<script>" not in seen[0] and "http-equiv=\"refresh\"" in seen[0]
    assert "run over" in (tmp_path / "status.html").read_text("utf-8").lower()
