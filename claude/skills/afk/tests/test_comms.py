"""Tests for the messages between the boss chat, the lanes and the watcher in scripts/afk.py."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import afk  # noqa: E402

T0 = 1_800_000_000
MIN = 60


def q(five=80, used=20):
    return {"five_left": five, "week_used": used}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A started run with lanes a and b, a fake hc, and a clock. answer(target, text) returns hc's "started" or raises."""
    class World:
        here, sent, clock, answer = tmp_path, [], [T0], staticmethod(lambda t, text: True)
        cfg = {"harness": "claude", "level": 40, "week_used": 20, "start_at": T0, "week_resets": T0 + 9e6, "repos": ["a", "b"],
               "folders": {"a": str(tmp_path), "b": str(tmp_path)}, "boss": "t9", "argv": []}

        def state(self, **kw):
            st = afk.new_state(self.cfg)
            st.update(started=T0, deadline=T0 + 12 * 3600, **kw)
            for r in "ab":
                st["lanes"][r].update(status="running", t="t-" + r, last_msg=T0)
            (tmp_path / "state.json").write_text(json.dumps(st), "utf-8")
            return st

        def tell(self, *args):
            monkeypatch.setattr(afk.sys, "argv", ["afk.py", "tell", "--run", str(tmp_path), *args])
            try:
                afk.main()
            except SystemExit as e:
                return str(e)

        def mail(self):
            return sorted((tmp_path / "mail").glob("*.json"))

        def texts(self, t):
            return [text for who, text in self.sent if who == t]
    w = World()
    (tmp_path / "run.json").write_text(json.dumps(w.cfg), "utf-8")

    def fake(args, **kw):
        if args[:2] == ["hc", "send"]:
            ok = w.answer(args[-2], args[-1])
            if ok is not False:
                w.sent.append((args[-2], args[-1]))
            return json.dumps({"started": ok})
        return '{"terminals": []}' if args[:2] == ["hc", "ls"] else ""
    monkeypatch.setattr(afk, "run", fake)
    monkeypatch.setattr(afk, "quota", lambda h: q())
    monkeypatch.setattr(afk, "terminal", lambda t: {"state": "working", "since": w.clock[0]})
    monkeypatch.setattr(afk.time, "time", lambda: w.clock[0])
    monkeypatch.setattr(afk.time, "sleep", lambda s: w.clock.__setitem__(0, w.clock[0] + s))
    monkeypatch.setattr(afk.ctypes, "windll", type("W", (), {"kernel32": type("K", (), {"SetThreadExecutionState": staticmethod(lambda f: 0)})}))
    w.state()
    return w


def refuse(t, text):
    return False


def test_a_lane_reaches_the_boss_and_the_boss_answers(world, capsys):
    world.tell("--to", "boss", "--from", "a", "Which parser?")
    world.tell("--to", "a", "Keep the old one.")
    assert world.sent == [("t9", "afk a: Which parser?"), ("t-a", "AFK BOSS: Keep the old one.")]
    assert "queued" not in capsys.readouterr().out and not world.mail()
    log = (world.here / "messages.log").read_text("utf-8")
    assert "Which parser?" in log and "Keep the old one." in log


def test_only_running_lanes_take_part(world):
    assert "not running" in world.tell("--to", "c", "hello")
    assert "not running" in world.tell("--to", "boss", "--from", "c", "hello")
    assert "--from" in world.tell("--to", "boss", "hello")
    assert world.sent == []


def test_a_message_that_did_not_start_is_queued_and_delivered_once_in_order(world, capsys):
    world.answer = refuse
    world.tell("--to", "boss", "--from", "a", "one")
    world.answer = lambda t, text: True
    world.tell("--to", "boss", "--from", "b", "two")  # waits behind the first one
    assert world.sent == [] and len(world.mail()) == 2 and capsys.readouterr().out.count("queued") == 2
    st = json.loads((world.here / "state.json").read_text("utf-8"))
    for _ in range(2):
        afk.deliver(world.here, world.cfg, st, print)
    assert world.texts("t9") == ["afk a: one", "afk b: two"] and not world.mail()


def test_one_stuck_target_does_not_hold_the_others(world):
    world.answer = refuse
    for to in ("a", "a", "b"):
        world.tell("--to", to, "x")
    world.answer = lambda t, text: t != "t-a"
    afk.deliver(world.here, world.cfg, world.state(), print)
    assert world.texts("t-b") == ["AFK BOSS: x"] and len(world.mail()) == 2


def test_the_five_hour_limit_holds_messages(world):
    st = world.state(limited=True)
    world.tell("--to", "boss", "--from", "a", "stuck")
    afk.deliver(world.here, world.cfg, st, print)
    assert world.sent == [] and len(world.mail()) == 1
    afk.deliver(world.here, world.cfg, world.state(), print)
    assert world.texts("t9") == ["afk a: stuck"]


def test_mail_for_a_lane_that_ended_goes_back_to_the_boss(world):
    world.answer = refuse
    world.tell("--to", "a", "also fix the title")
    world.answer = lambda t, text: True
    st = world.state()
    st["lanes"]["a"]["status"] = "done"
    afk.deliver(world.here, world.cfg, st, print)
    assert world.texts("t-a") == [] and not world.mail()
    assert len(world.texts("t9")) == 1 and "also fix the title" in world.texts("t9")[0]


def test_two_messages_in_the_same_moment_both_survive(world):
    world.answer = refuse
    for n in range(5):
        world.tell("--to", "boss", "--from", "a", str(n))
    assert len(world.mail()) == 5


def test_two_messages_in_one_clock_tick_keep_their_order(world, monkeypatch):
    world.answer = refuse
    monkeypatch.setattr(afk.time, "time_ns", lambda: 7)
    for n in range(12):
        world.tell("--to", "boss", "--from", "a", str(n))
    assert [m["text"] for _, m in afk.mail(world.here)] == [f"afk a: {n}" for n in range(12)]


def test_a_message_delivered_while_another_process_reads_the_queue(world, monkeypatch):
    world.answer = refuse
    world.tell("--to", "boss", "--from", "a", "one")
    gone = world.here / "mail" / "0-gone.json"
    real = pathlib.Path.glob
    monkeypatch.setattr(pathlib.Path, "glob", lambda self, p: [*real(self, p), gone] if self.name == "mail" else real(self, p))
    assert [m["text"] for _, m in afk.mail(world.here)] == ["afk a: one"]


def test_tell_before_the_start_says_so(world):
    (world.here / "state.json").unlink()
    assert "not started" in world.tell("--to", "a", "hello")


def run_watch(world, until, on_tick=lambda minute: None):
    """Run the real watch loop; cancel and finish both lanes at the given minute."""
    sleep = afk.time.sleep

    def tick(s):
        sleep(s)
        minute = (world.clock[0] - T0) / MIN
        on_tick(minute)
        if minute >= until:
            (world.here / "cancel").touch()
            for r in "ab":
                (world.here / f"{r}.done").write_text("merged", "utf-8")
    afk.time.sleep = tick  # monkeypatch in the fixture restores it
    afk.watch(world.here)


def test_a_lost_wrap_up_is_sent_again(world):
    # Before 2 January a wrap-up that did not arrive was logged and never repeated.
    tries = []

    def answer(t, text):
        if t == "t-a" and "WRAP UP" in text:
            tries.append(world.clock[0])
            return len(tries) > 2
        return True
    world.answer = answer
    (world.here / "cancel").touch()
    run_watch(world, until=12)
    assert len(tries) == 3 and len([x for x in world.texts("t-a") if "WRAP UP" in x]) == 1
    assert tries[1] - tries[0] >= afk.TICK  # one quick retry, never in the same moment
    assert tries[2] - tries[1] >= 2 * MIN  # then it waits for the next pass


def test_a_finished_lane_is_noticed_in_seconds_without_a_new_quota_reading(world, monkeypatch):
    reads, seen = [], []
    monkeypatch.setattr(afk, "quota", lambda h: reads.append(world.clock[0]) or q())

    def on_tick(minute):
        if minute >= 1 and not (world.here / "a.done").exists():
            (world.here / "a.done").write_text("parked", "utf-8")
        if not seen and any("a finished: parked" in x or "a parked" in x for x in world.texts("t9")):
            seen.append(minute)
    run_watch(world, until=8, on_tick=on_tick)
    assert seen and seen[0] < 1.5
    assert all(b - a >= 2.9 * MIN for a, b in zip(reads, reads[1:]))
    log = (world.here / "watch.log").read_text("utf-8")
    assert log.count("week used") == len(reads)  # the forecast counts these lines as three minutes each


def test_the_boss_hears_about_a_lane_that_did_not_merge(world):
    c = {**world.cfg, "repos": ["a", "b", "c", "d"], "folders": {r: r for r in "abcd"}}
    st = afk.new_state(c)
    st.update(started=T0, deadline=T0 + 9e5)
    for r in "ab":
        st["lanes"][r].update(status="running", t="t-" + r, last_msg=T0)
    terms = {r: {"state": "working", "since": T0} for r in "abc"}
    at = lambda done: [a for a in afk.decide(T0, q(), terms, done, set(), c, st) if a[0] == "boss"]
    assert at({"a": "merged"}) == []  # a good result waits for the end: a message costs quota
    told = at({"a": "merged", "b": "parked"})
    assert len(told) == 1 and "b finished: parked" in told[0][1]
    assert at({"a": "merged", "b": "parked"}) == []


def test_the_idle_reminder_names_the_brief(world):
    assert "a.md" in afk.idle_msg(world.cfg | {"run": world.here.as_posix()}, "a")
