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
    c = {"harness": "claude", "level": 40, "week_used": 20, "start_at": T0 + 10 * MIN, "week_resets": T0 + 90 * HOUR, "repos": ["a", "b", "c"]}
    c.update(kw)
    c.setdefault("folders", {r: "x:/" + r for r in [*c["repos"], *c.get("reserves", [])]})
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


def test_run_ends_when_every_lane_is_done_near_the_level():
    st = running("a", "b", "c")
    acts = afk.decide(T0, q(used=39), {}, {"a": "merged", "b": "parked", "c": "nothing"}, set(), cfg(), st)
    assert kinds(acts)[-1][0] == "end"
    assert "1 merged, 1 parked, 1 nothing" in acts[-1][1]


# --- refills: finished lists do not end a run that is below its target ---

ALL_DONE = {"a": "merged", "b": "merged", "c": "parked"}


def test_finished_lanes_below_the_target_ask_for_more_work():
    # 31 December: a run ended at 47% of a 55% target because both task lists were finished.
    st = running("a", "b", "c")
    acts = afk.decide(T0, q(used=22), {}, ALL_DONE, set(), cfg(), st)
    assert [a[0] for a in acts] == ["ask"]
    assert "18 points" in acts[0][1] and "a merged" in acts[0][1] and "c parked" in acts[0][1]
    assert afk.decide(T0 + 3 * MIN, q(used=22), {}, ALL_DONE, set(), cfg(), st) == []  # asked once, not every pass


def test_a_free_slot_asks_while_the_other_lane_works():
    st = running("a", "b", c=cfg(repos=["a", "b"]))
    acts = afk.decide(T0, q(), {"b": term()}, {"a": "merged"}, set(), cfg(repos=["a", "b"]), st)
    assert [a[0] for a in acts] == ["ask"]


def test_a_refill_starts_a_new_lane_and_the_run_goes_on():
    c = cfg(repos=["a", "b"], reserves=["d"])
    st, done = running("a", "b", c=c), {"a": "merged", "b": "merged"}
    afk.decide(T0, q(), {}, done, set(), c, st)
    acts = afk.decide(T0 + 3 * MIN, q(), {}, done, set(), c, st, more=["a.2", "d"])
    assert kinds(acts) == [("kill", "a"), ("launch", "a.2"), ("launch", "d")]  # one agent per folder
    for r in ("a.2", "d"):
        st["lanes"][r]["t"] = "t-" + r
    assert afk.decide(T0 + 6 * MIN, q(), {"a.2": term(), "d": term()}, done, set(), c, st, more=["a.2", "d"]) == []
    acts = afk.decide(T0 + 9 * MIN, q(), {"d": term()}, {**done, "a.2": "merged"}, set(), c, st, more=["a.2", "d"])
    assert [a[0] for a in acts] == ["ask"]


def test_a_refill_waits_while_its_repo_still_has_a_running_lane():
    c = cfg(repos=["a", "b"])
    st = running("a", "b", c=c)
    acts = afk.decide(T0, q(), {"a": term()}, {"b": "merged"}, set(), c, st, more=["a.2"])
    assert kinds(acts) == [] and st["lanes"]["a.2"]["status"] == "queued"
    assert kinds(afk.decide(T0, q(), {}, {"a": "merged", "b": "merged"}, set(), c, st, more=["a.2"]))[:2] == [("kill", "a"), ("launch", "a.2")]


def test_two_empty_requests_in_a_row_end_the_run():
    st = running("a", "b", "c")
    at = lambda minute, *flags, more=(): afk.decide(T0 + minute * MIN, q(used=22), {}, ALL_DONE, set(flags), cfg(), st, more=more)
    first, second = at(0)[0][1], at(3, "refill-none")[0]
    assert second[0] == "ask" and second[1] != first  # the second one says to look further
    assert at(6, "refill-none")[0][:2] == ("end", "no more work worth doing was found (2 merged, 1 parked)")


def test_a_brief_resets_the_count_of_empty_requests():
    st = running("a", "b", "c")
    afk.decide(T0, q(), {}, ALL_DONE, set(), cfg(), st)
    afk.decide(T0, q(), {}, ALL_DONE, {"refill-none"}, cfg(), st)
    afk.decide(T0, q(), {}, ALL_DONE, set(), cfg(), st, more=["a.2"])
    assert st["empty"] == 0 and st["lanes"]["a.2"]["status"] == "running"


def test_nothing_for_the_second_slot_does_not_end_the_run_early():
    st = running("a", "b", "c")
    afk.decide(T0, q(), {}, ALL_DONE, set(), cfg(), st)
    at = lambda *flags, done=ALL_DONE: [a[0] for a in afk.decide(T0, q(), {"a.2": term()}, done, set(flags), cfg(), st, more=["a.2"])]
    assert at() == ["kill", "launch", "ask"]
    assert at("refill-none") == ["ask"] and at("refill-none") == [] and at() == []  # one lane works on, no more questions
    assert at(done={**ALL_DONE, "a.2": "merged"}) == ["ask"]


def test_a_silent_boss_is_asked_twice_then_the_run_ends():
    st, seen = running("a", "b", "c"), []
    for minute in range(0, 90, 3):
        seen += [(minute, a[0], a[1]) for a in afk.decide(T0 + minute * MIN, q(), {}, ALL_DONE, set(), cfg(), st)]
        if seen[-1][1] == "end":
            break
    assert [(m, k) for m, k, _ in seen] == [(0, "ask"), (30, "ask"), (60, "end")]
    assert "no new brief came" in seen[-1][2]


def test_an_ask_that_did_not_arrive_is_sent_again():
    st = running("a", "b", "c")
    afk.decide(T0, q(), {}, ALL_DONE, set(), cfg(), st)
    st["ask"]["sent"] = False  # what watch() records when the send failed
    assert [a[0] for a in afk.decide(T0 + 3 * MIN, q(), {}, ALL_DONE, set(), cfg(), st)] == ["ask"]
    assert st["ask"]["at"] == T0  # the 30 minutes still count from the first try


def test_the_five_hour_limit_holds_the_request():
    # The boss spends the same quota, so it cannot answer either.
    st = running("a", "b", "c")
    assert afk.decide(T0, q(five=2), {}, ALL_DONE, set(), cfg(), st) == []
    assert [a[0] for a in afk.decide(T0 + HOUR, q(five=99), {}, ALL_DONE, set(), cfg(), st)] == ["ask"]
    assert afk.decide(T0 + 2 * HOUR, q(five=2), {}, ALL_DONE, set(), cfg(), st) == []
    assert afk.decide(T0 + 5 * HOUR, q(five=2), {}, ALL_DONE, set(), cfg(), st) == []
    assert [a[0] for a in afk.decide(T0 + 6 * HOUR, q(five=99), {}, ALL_DONE, set(), cfg(), st)] == ["ask"]


def test_no_request_once_the_run_wraps_up():
    st = running("a", "b", "c")
    acts = afk.decide(T0, q(), {"c": term()}, {"a": "merged", "b": "merged"}, {"cancel"}, cfg(), st)
    assert kinds(acts) == [("send", "c")]


# --- the second quota ---

PEER = {"harness": "agy", "left": 35}


def test_lanes_are_told_once_when_the_peer_nears_its_floor():
    c = cfg(repos=["a", "b"], peer=PEER)
    st, terms = running("a", "b", c=c), {"a": term(), "b": term("blocked")}
    at = lambda used, m: kinds(afk.decide(T0 + m * MIN, q(), terms, {}, set(), c, st, peer=q(used=used) if used else None))
    assert at(62, 0) == [] and at(None, 3) == []  # 38% left; no reading
    assert at(63, 6) == [("send", "a")] and at(64, 9) == []  # 37% left, and never at a prompt


@pytest.mark.parametrize("used, peer_used, build, note", [
    (45, 51, "agy", ""),        # 10 points to the level, 14 to the floor
    (47, 60, "claude", ""),     # 8 against 5
    (47, 63, "claude", "no new task"),
    (47, None, "claude", "could not be read"),
])
def test_the_side_with_more_points_left_builds(used, peer_used, build, note):
    out = afk.builder(q(used=used), q(used=peer_used) if peer_used else None, cfg(level=55, peer=PEER))
    assert f"build with {build}" in out and note in out


def test_builder_answers_without_its_own_quota_reading():
    assert afk.builder(None, q(used=51), cfg(level=55, peer=PEER)) == "claude's quota could not be read: build with claude."


def test_a_peer_with_a_nearly_empty_five_hour_window_rests():
    out = afk.builder(q(used=45), q(five=5, used=51), cfg(level=55, peer=PEER))
    assert "build with claude" in out and "five-hour" in out


# --- target and forecast ---

def test_result_line_leads_with_the_target():
    c = cfg(level=55, week_used=45, peer=PEER)
    assert afk.result_line(c, 47, q(used=62)) == "used 2 of 10 points, target missed; agy 38% left, floor 35%"
    assert afk.result_line(c, 53) == "used 8 of 10 points, target missed"
    assert afk.result_line(c, 54) == "used 9 of 10 points, target reached"  # Claude lanes wrap up 1 point early


def test_the_highest_reading_counts_after_a_weekly_reset():
    st = running("a", "b", "c")
    afk.decide(T0, q(used=33), {}, {}, set(), cfg(), st)
    afk.decide(T0, q(used=0), {}, {}, set(), cfg(), st)
    afk.decide(T0, None, {}, {}, set(), cfg(), st)
    assert st["peak"] == 33


def test_no_question_before_a_lane_has_finished_or_without_an_idle_repo():
    c = cfg(repos=["a"], reserves=["d"])
    st = running("a", c=c)
    assert afk.decide(T0, q(), {"a": term()}, {}, set(), c, st) == []
    alone = cfg(repos=["a"])
    st = running("a", c=alone)
    acts = afk.decide(T0, q(), {}, {"a": "merged"}, set(), alone, st, more=["a.2"])
    assert kinds(acts) == [("kill", "a"), ("launch", "a.2")]  # and no request: its only repo is busy


def past_run(root, name, harness, start, lines, terminals):
    d = root / name
    d.mkdir()
    (d / "run.json").write_text(json.dumps({"harness": harness, "week_used": start, "created": 1, "folders": {}}), "utf-8")
    (d / "watch.log").write_text("\n".join(lines), "utf-8")
    (d / "state.json").write_text(json.dumps({"lanes": {r: {"t": t} for r, t in terminals.items()}}), "utf-8")


def test_burn_comes_from_past_logs_of_the_same_harness(tmp_path):
    line = "12-31 07:32 5h left 91% week used {}% {} []".format
    two, one = "{'a': 'working', 'b': 'done+helper'}", "{'b': 'working'}"
    past_run(tmp_path, "afk-1", "claude", 45, [line(45, "{}"), *[line(46, two)] * 10, "12-31 08:00 no reading {'b': 'working'} []", *[line(49, one)] * 20, line(0, "{}")],
             {"a": "t1", "b": "t2", "c": None})
    past_run(tmp_path, "afk-2", "agy", 10, [line(40, two)] * 20, {"a": "t1"})
    past_run(tmp_path, "afk-3", "claude", 45, [line(45, "{}")], {"a": None})  # cancelled on the card
    (tmp_path / "afk-4").mkdir()
    assert afk.burn({"runs": str(tmp_path)}, "claude") == {"runs": 1, "points": 4, "lanes": 2, "lane_hours": 2.0}


def test_forecast_says_when_the_card_is_too_small():
    past = {"runs": 1, "points": 4, "lanes": 2, "lane_hours": 2.0}
    short = afk.forecast(past, 2, 10)
    assert "about 4 of 10 points" in short and "refills" in short and "2.5 hours" in short
    assert "refills" not in afk.forecast(past, 3, 4)
    assert "no past" in afk.forecast({"runs": 0, "points": 0, "lanes": 0, "lane_hours": 0}, 2, 10)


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


def test_lane_with_a_working_helper_is_left_alone():
    # 30 December: two healthy lanes were told "You stopped" while their coop reviewer was still working.
    st = running("a", "b")
    at = lambda minute, state="idle", since=0, helper=False: kinds(afk.decide(
        T0 + minute * MIN, q(), {"a": {**term(state, T0 + since * MIN), "helper": helper}, "b": term()}, {}, set(), cfg(), st))
    assert at(12) == [("send", "a")]  # reminded once, so the next long idle spell would close it
    for minute in range(15, 90, 3):
        assert at(minute, helper=True) == []
    assert at(93) == []  # the helper just stopped: the lane gets the usual time to pick up the answer
    assert at(99) == [("send", "a")] and st["lanes"]["a"]["status"] == "running"


def test_blocked_lane_is_reported_even_with_a_working_helper():
    st = running("a", "b")
    terms = {"a": {**term("blocked"), "helper": True}, "b": term()}
    assert [a[0] for a in afk.decide(T0 + 15 * MIN, q(), terms, {}, set(), cfg(), st)] == ["boss"]


def test_helpers_are_live_working_children(monkeypatch):
    listed = [("t1", None, "live", "done"), ("t2", "t1", "live", "working"), ("t4", "t3", "live", "idle"), ("t6", "t5", "finished", "working")]
    monkeypatch.setattr(afk, "run", lambda args, **kw: json.dumps({"terminals": [
        {"address": a, "state": s, "status": w, **({"parent": p} if p else {})} for a, p, s, w in listed]}))
    assert afk.helped_lanes() == {"t1"}


# --- the end of the run ---

@pytest.fixture
def ending(tmp_path, monkeypatch):
    """Run watch() to its end with a fake hc, hermes and clock. Returns (sends to the boss, pushes, minutes slept, log)."""
    def go(boss, state="blocked", phone_ok=True, flags=("go",), done=("a",)):
        sends, pushes, slept = [], [], []

        def fake(args, **kw):
            if args[:2] == ["hc", "send"]:
                sends.append(args[3])
                return boss(len(sends))
            if args[0] == "hermes":
                pushes.append(args[-1])
                if not phone_ok:
                    raise RuntimeError("hermes exit 1")
            return json.dumps({"terminals": []}) if args[:2] == ["hc", "ls"] else ""
        c = cfg(repos=["a"], boss="t9", folders={"a": str(tmp_path)})
        (tmp_path / "run.json").write_text(json.dumps(c), "utf-8")
        for f in flags:
            (tmp_path / f).write_text("", "utf-8")
        for r in done:
            (tmp_path / f"{r}.done").write_text("merged", "utf-8")
        monkeypatch.setattr(afk, "run", fake)
        monkeypatch.setattr(afk, "quota", lambda h: q(used=39))
        monkeypatch.setattr(afk, "terminal", lambda t: {"state": state, "since": 0})
        monkeypatch.setattr(afk.time, "sleep", lambda s: slept.append(s / MIN))
        monkeypatch.setattr(afk.ctypes, "windll", type("W", (), {"kernel32": type("K", (), {"SetThreadExecutionState": staticmethod(lambda f: 0)})}))
        afk.watch(tmp_path)
        return sends, pushes, sum(slept), (tmp_path / "watch.log").read_text("utf-8")
    return go


def stuck(n):
    raise RuntimeError("hc send t9 exit 9: t9 is blocked (waiting)")


def test_end_reaches_the_phone_and_a_free_boss_once(ending):
    sends, pushes, slept, _ = ending(lambda n: '{"started":true}')
    assert len(sends) == len(pushes) == 1 and slept == 0
    assert "1 merged" in pushes[0] and "used 19 of 20 points, target reached" in pushes[0] and "used 19 of 20" in sends[0] and "stuck" not in pushes[0]


def test_stuck_boss_is_retried_and_the_phone_says_so(ending):
    # 30 December: the boss chat was blocked at the end, the watcher tried once, and nobody was told for two hours.
    sends, pushes, slept, _ = ending(lambda n: '{"started":true}' if n == 4 else '{"started":false}' if n == 3 else stuck(n))
    assert len(sends) == 4 and slept == 9
    assert len(pushes) == 1 and "t9 is stuck" in pushes[0]


def test_retries_stop_after_thirty_minutes_or_when_the_boss_is_gone(ending):
    sends, pushes, slept, log = ending(stuck)
    assert (len(sends), len(pushes), slept) == (11, 1, 30) and "FAILED end" in log
    assert len(ending(stuck, state="gone")[0]) == 1


def test_failed_push_is_logged(ending):
    assert "FAILED phone" in ending(lambda n: '{"started":null}', phone_ok=False)[3]


def test_card_cancelled_before_the_start_sends_no_push(ending):
    sends, pushes, *_ = ending(lambda n: '{"started":true}', flags=("cancel",), done=())
    assert len(sends) == 1 and pushes == []


# --- a whole run through watch() ---

def test_a_run_that_finishes_its_list_early_goes_on_to_the_target(tmp_path, monkeypatch):
    """Lanes finish 30 minutes after they start and use 2 points each; the boss answers every request with one brief."""
    c = cfg(repos=["a", "b"], reserves=["d"], boss="t9", argv=[], folders={r: str(tmp_path) for r in "abd"}, start_at=T0)
    (tmp_path / "run.json").write_text(json.dumps(c), "utf-8")
    clock, started, sends, pushes, briefs = [T0], {}, [], [], iter(["d", "a.2", "b.2", "a.3", "d.2", "b.3", "a.4", "d.3", "b.4"])

    def fake(args, **kw):
        if args[:2] == ["hc", "ls"]:
            return '{"terminals": []}'
        if args[:3] == ["hc", "send", "t9"]:
            sends.append(args[3])
            if "refill" in args[3]:
                (tmp_path / f"{next(briefs)}.refill").write_text("", "utf-8")
            return '{"started":true}'
        if args[:2] == ["hc", "send"]:
            return '{"started":true}'
        if args[0] == "hermes":
            pushes.append(args[-1])
        return ""

    def sleep(seconds):
        clock[0] += seconds
        for r, at in started.items():
            if clock[0] - at >= 30 * MIN:
                (tmp_path / f"{r}.done").write_text("merged", "utf-8")

    monkeypatch.setattr(afk, "run", fake)
    monkeypatch.setattr(afk, "launch", lambda cfg, here, r: started.setdefault(r, clock[0]) and "t-" + r)
    monkeypatch.setattr(afk, "terminal", lambda t: {"state": "working", "since": 0})
    monkeypatch.setattr(afk, "quota", lambda h: q(used=20 + int(sum(min(clock[0] - at, 1800) / 900 for at in started.values()))))
    monkeypatch.setattr(afk.time, "time", lambda: clock[0])
    monkeypatch.setattr(afk.time, "sleep", sleep)
    monkeypatch.setattr(afk.ctypes, "windll", type("W", (), {"kernel32": type("K", (), {"SetThreadExecutionState": staticmethod(lambda f: 0)})}))
    afk.watch(tmp_path)
    assert len(started) >= 9 and "target reached" in pushes[-1] and "target reached" in sends[-1]


@pytest.fixture
def refill(tmp_path, monkeypatch):
    def go(*args):
        (tmp_path / "run.json").write_text(json.dumps(cfg(repos=["a.b"], reserves=["d"])), "utf-8")
        monkeypatch.setattr(afk.sys, "argv", ["afk.py", "refill", "--run", str(tmp_path), *args])
        try:
            afk.main()
        except SystemExit as e:
            return str(e)
        return sorted(p.name for p in tmp_path.glob("*refill*"))
    return go


def test_start_takes_reserves_and_a_peer_and_later_lanes_use_the_repo_folder(tmp_path, monkeypatch, capsys):
    def call(*args):
        monkeypatch.setattr(afk.sys, "argv", ["afk.py", args[0], "--run", str(tmp_path), *args[1:]])
        try:
            afk.main()
        except SystemExit as e:
            return str(e)
        return capsys.readouterr().out
    asked = []
    monkeypatch.setattr(afk, "config", lambda: {"root": str(tmp_path / "repos"), "runs": str(tmp_path / "runs"), "never": []})
    monkeypatch.setattr(afk, "blocker", lambda h, c, n: "not trusted" if n == "bad" else None)
    monkeypatch.setattr(afk, "quota", lambda h: {**q(used=45 if h == "claude" else 51), "week_resets": None})
    monkeypatch.setattr(afk, "run", lambda args, cwd=None, **kw: "started")
    monkeypatch.setattr(afk, "ci_runs", lambda folder, since: asked.append(folder) or (["no red runs"], []))
    (tmp_path / "a.md").write_text("x", "utf-8")
    card = ("start", "--harness", "claude", "--level", "55", "--boss", "t9", "--repos", "a")
    assert "needs --peer-left" in call(*card, "--peer", "agy")
    assert "needs --peer-left" in call(*card, "--peer", "claude", "--peer-left", "35")
    assert "not trusted" in call(*card, "--reserves", "bad")
    assert "Forecast" in call(*card, "--reserves", "a,d", "--peer", "agy", "--peer-left", "35")
    c = json.loads((tmp_path / "run.json").read_text("utf-8"))
    assert c["repos"] == ["a"] and c["reserves"] == ["d"] and set(c["folders"]) == {"a", "d"}
    assert "build with agy" in call("builder")
    assert "ok: a.2.done" in call("done", "--repo", "a.2", "--result", "merged") and asked == [c["folders"]["a"]]


def test_refill_takes_only_repos_on_the_card_that_have_a_brief(refill, tmp_path):
    assert "no brief" in refill("--lanes", "d")
    for r in ("a.b", "d", "a.b.2", "e"):
        (tmp_path / f"{r}.md").write_text("x", "utf-8")
    assert "not on the card" in refill("--lanes", "e")
    assert "already used" in refill("--lanes", "a.b")
    assert refill("--lanes", "d,a.b.2") == ["a.b.2.refill", "d.refill"]
    assert "already used" in refill("--lanes", "d")
    assert "refill-none" in refill("--none")


# --- GitHub runs ---

@pytest.fixture
def finish(tmp_path, monkeypatch, capsys):
    """Run "afk.py done" with a fake gh that returns these runs, newest first: (id, workflow, status, conclusion)."""
    def go(result, runs):
        asked = []

        def fake(args, cwd=None, **kw):
            if args[0] == "git":
                return "origin/main"
            asked.append(args)
            if isinstance(runs, Exception):
                raise runs
            return json.dumps([{"databaseId": i, "workflowName": w, "status": s, "conclusion": c, "url": f"u/{i}"} for i, w, s, c in runs])
        monkeypatch.setattr(afk, "run", fake)
        (tmp_path / "run.json").write_text(json.dumps({"folders": {"one": str(tmp_path)}, "created": T0}), "utf-8")
        (tmp_path / "one.done").unlink(missing_ok=True)
        monkeypatch.setattr(afk.sys, "argv", ["afk.py", "done", "--run", str(tmp_path), "--repo", "one", "--result", result])
        try:
            afk.main()
        except SystemExit as e:
            return False, str(e), asked
        return (tmp_path / "one.done").read_text("utf-8") == result, capsys.readouterr().out, asked
    return go


def test_done_refuses_merged_while_the_newest_run_is_red(finish):
    runs = [(3, "docs", "completed", "success"), (2, "test", "completed", "failure"), (1, "test", "completed", "success")]
    ok, out, asked = finish("merged", runs)
    assert not ok and "u/2" in out and "parked" in out
    assert "main" in asked[0] and ">=2027-01-15T08:00:00Z" in asked[0]
    assert finish("parked", runs)[0]


def test_done_lists_an_earlier_red_run_and_never_waits(finish):
    ok, out, _ = finish("merged", [(3, "test", "in_progress", ""), (2, "test", "completed", "failure"), (1, "test", "completed", "cancelled")])
    assert ok and "u/3" in out and "u/2" in out and "u/1" not in out


def test_done_works_without_github(finish):
    for gone in (RuntimeError("gh run list exit 1: no GitHub remote"), FileNotFoundError("gh")):
        ok, out, _ = finish("merged", gone)
        assert ok and "not checked" in out


# --- limits ---

@pytest.mark.parametrize("harness, wrap_at", [("claude", 39), ("agy", 38)])
def test_wrap_up_just_before_the_level_and_no_launch_after(harness, wrap_at):
    st, terms = running("a", "b"), {"a": term(), "b": term()}
    assert afk.decide(T0, q(used=wrap_at - 1), terms, {}, set(), cfg(harness=harness), st) == []
    assert kinds(afk.decide(T0, q(used=wrap_at), terms, {}, set(), cfg(harness=harness), st)) == [("send", "a"), ("send", "b")]
    assert afk.decide(T0, q(used=39), terms, {}, set(), cfg(harness=harness), st) == []
    acts = afk.decide(T0, q(used=39), {"b": term()}, {"a": "merged"}, set(), cfg(harness=harness), st)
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
            st["lanes"][r].update(status="running", t=r, since=None)
        terms = {"a": term(), "b": term()}
        assert afk.decide(end - 21 * MIN, q(), terms, {}, set(), c, st) == []
        assert kinds(afk.decide(end - 20 * MIN, q(), terms, {}, set(), c, st)) == [("send", "a"), ("send", "b")]
        # The week has reset, so used is back near 0: the run must still end.
        assert kinds(afk.decide(end, q(used=0), terms, {}, set(), c, st))[-1][0] == "end"


def test_five_hour_limit_holds_then_resumes():
    st, idle = running("a", "b"), {"a": term("error"), "b": term("idle")}
    assert afk.decide(T0 + HOUR, q(five=2), idle, {}, set(), cfg(), st) == []
    assert afk.decide(T0 + HOUR, q(five=5), idle, {}, set(), cfg(), st) == []
    assert kinds(afk.decide(T0 + HOUR + 20 * MIN, q(five=99), idle, {}, set(), cfg(), st)) == [("send", "a"), ("send", "b")]


def test_a_lane_frozen_at_the_limit_is_interrupted_and_sent_on():
    st = running("a", "b", c=cfg(repos=["a", "b"]))
    st["limited"] = True

    def at(minutes, a, b, five=90):
        terms = {"a": {**term(), "screen": a}, "b": {**term(), "screen": b}}
        return kinds(afk.decide(T0 + minutes * MIN, q(five=five), terms, {}, set(), cfg(repos=["a", "b"]), st))
    assert at(0, None, None) == []  # both say "working", so nothing is sent at the reset itself
    assert at(3, "limit reached", "step 1") == []
    assert at(6, "limit reached", "step 2") == []
    assert at(9, "limit reached", "step 2") == [("interrupt", "a"), ("send", "a")]  # b moved after the reset, so it is fine
    assert at(12, "limit reached", "step 2") == []  # once per reset


def test_a_frozen_lane_is_told_to_wrap_up_when_the_run_is_wrapping():
    st = running("a", c=cfg(repos=["a"]))
    st.update(limited=True, wrapped="the time limit is close")
    acts = []
    for m in (0, 3, 6, 9):
        acts += afk.decide(T0 + m * MIN, q(five=90), {"a": {**term(), "screen": "x"}}, {}, set(), cfg(repos=["a"]), st)
    assert [a[0] for a in acts] == ["interrupt", "send"] and acts[1][2].startswith("AFK WRAP UP")


def test_a_pass_without_a_screen_reading_does_not_count_as_frozen():
    st = running("a", c=cfg(repos=["a"]))
    st["limited"] = True
    for m in (0, 3, 6, 9, 12):
        assert kinds(afk.decide(T0 + m * MIN, q(five=90), {"a": term()}, {}, set(), cfg(repos=["a"]), st)) == []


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
    (d / "run.json").write_text(json.dumps({"repos": ["one", "two"], "folders": {"one": "x", "two": "x"}, "created": afk.time.time() - 86400}), "utf-8")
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
