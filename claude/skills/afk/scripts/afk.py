"""Mechanical half of /afk: score repos, start a run, watch quota, launch and stop lanes. No model calls.

  afk.py pick  --harness claude|agy [--level N] [--ban a,b] [repo ...]
  afk.py start --run DIR --harness claude|agy [--level N] --repos a,b,c [--reserves d,e] [--peer agy --peer-left N] [--wait MIN] [--boss tN]
               [--lanes N] [--updates MIN]            (lanes at once, default 2; minutes between phone summaries, default 60, 0 = none)
  afk.py go | cancel | status --run DIR
  afk.py lanes   --run DIR N                          (run up to N lanes at once, 1 to 4, also in a run that has started)
  afk.py refill  --run DIR --lanes a.2,d | --none     (the boss answers a request for more work)
  afk.py builder --run DIR                            (a lane asks which side builds its next task)
  afk.py done  --run DIR --repo LANE --result merged|parked|nothing
  afk.py next  --run DIR --repo LANE                  (a lane has written its handover and goes on in a fresh conversation)
  afk.py tell  --run DIR --to boss --from LANE "text" | --to LANE "text"     (a lane asks the boss; the boss answers or steers)
  afk.py watch --run DIR        (started by "start"; do not run it by hand)

Files in DIR: run.json (written once by start), state.json and watch.log (watcher only),
go / cancel / lanes / <lane>.done / <lane>.refill / <lane>.next / refill-none (markers), <lane>.md (brief), <lane>-report.md and <lane>-handover.md (lane),
messages.log (who told whom what), mail/ (messages still to be delivered), status.html (live page for the owner, rewritten every three minutes).
The words for the phone and the page are in afk_report.py.
A repo's first lane is named after it; later ones are <repo>.2, <repo>.3.
"""
import argparse
import ast
import concurrent.futures
import ctypes
import datetime as dt
import hashlib
import itertools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

from afk_report import page, repo_of, updates

CONFIG = pathlib.Path(os.environ.get("AFK_CONFIG") or pathlib.Path.home() / ".config/afk/repos.json")
WINDOWS = {"claude": ("five_hour", "seven_day"), "agy": ("gemini_5h", "gemini_weekly")}
# How a lane's harness starts; launch() gives it the brief.
# space.new takes no environment, so Code Mode (experimental) is switched on through --settings. A file, because
# Herdr starts lanes through PowerShell 5.1, which strips the quotes from inline JSON (seen live 2026-12-30).
CODE_MODE = pathlib.Path(__file__).resolve().with_name("code-mode.json").as_posix()
LANE_ARGV = {"claude": ["claude", "--model", "opus", "--effort", "high", "--settings", CODE_MODE], "agy": ["agy"]}
MIN, HOUR, DAY = 60, 3600, 86400
PARALLEL, MAX_LANES, MAX_HOURS, WRAP_LEAD = 2, 4, 12, 20 * MIN
UPDATES = 60  # minutes between summaries on the owner's phone
# A chat is sent whole with every step, so a long one costs more for the same work (2 January: 96% of the tokens were old text).
LONG_TALK = 25 * MIN  # after this, and again each time it passes, a lane is asked to go on in a fresh conversation
FIVE_NOTE = 10  # points left in the five-hour window when lanes write down where they are
COLD = 30 * MIN  # after a pause this long the provider's cache is gone: sending a lane on would reload all of its chat at full price
# Points left when lanes are told to wrap up. Two agy lanes use a point in about 10 minutes, two Claude lanes in about 35 (30 and 31 December).
# More lanes burn faster, so wrap_points() raises this with the number of lanes.
WRAP_POINTS = {"claude": 1, "agy": 2}
FIVE_LOW, FIVE_OK = 3, 8
FROZEN = 5 * MIN  # a working agent's screen always moves; one that stands still this long after a reset is stuck
IDLE_FIRST, IDLE_GAP = 10 * MIN, 30 * MIN
BAD_WRAP, BAD_STOP, QUOTA_AGE = 5, 10, 10 * MIN
PASS = 3 * MIN
SEQ = itertools.count()
TICK = 5  # seconds between looks at the run folder; a new file there starts the next pass at once
BOSS_TRIES = 11  # one per PASS, so 30 minutes
REFILL_WAIT, REFILL_TRIES = 30 * MIN, 2  # no answer in that time counts as "nothing found"; that many in a row end the run
RED = ("failure", "timed_out", "startup_failure")  # not "cancelled": a newer push cancels the older run

WRAP_MSG = ("AFK WRAP UP ({why}). Start nothing new. Finish or park the current piece, merge and push only what passed "
            "review and checks, write your report, run the done command from your brief, then stop.")
GO_MSG = "The five-hour limit has reset. Continue your brief where you left off; check git status first."
IDLE_MSG = ("You stopped without running the done command. If work is left, continue your brief, {brief}. "
            "If you are finished or stuck, write your report and run the done command.")
DONE_MSG = ("{lane} finished: {result}. Read {lane}-report.md. If more can be done there without the owner, write its next brief and add it "
            "with refill, as SKILL.md step 4 says.")
HANDOVER = "{run}/{lane}-handover.md"
NOTE_MSG = ("The five-hour quota is nearly used up. Write where you are to {handover} now, as your brief says, then go on. "
            "After the pause you may continue in a fresh conversation that knows only that file, your brief and the repo.")
LONG_MSG = ("This conversation is getting long, and every step sends all of it again. At the next safe point (work committed on its branch, "
            "nothing running) write {handover} and run the next command from your brief. If you are nearly finished, finish instead.")
PEER_MSG = "{peer} has nearly reached its quota floor. Let it finish what it is doing, give it no new task, and do the rest without it."
ASK_MSG = ("refill. The run is below its target: {left} points of the week left to spend, {slots} free slot(s). Lanes so far: {lanes}. "
           "Write the next brief as SKILL.md step 4 says.")
ASK_AGAIN = " The last request brought nothing, so look further: every reserve repo, the masterplan improvements, the approved visions."


def run(args, cwd=None, timeout=90):
    exe = shutil.which(args[0]) or args[0]
    p = subprocess.run([exe, *args[1:]], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{' '.join(map(str, args[:3]))} exit {p.returncode}: {(p.stderr or p.stdout).strip()[:200]}")
    return p.stdout.strip()


# --- quota ---

def epoch(iso):
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() if iso else None


def parse_quota(doc, harness):
    p = doc["providers"][0]
    s = p["state"]
    if s["status"] != "fresh":  # rate limited: quota-axi repeats its last reading, good enough while it is recent
        if not s.get("refreshedAt") or epoch(doc["generatedAt"]) - epoch(s["refreshedAt"]) > QUOTA_AGE:
            raise RuntimeError(f"no recent quota reading ({s.get('error') or s['status']})")
    w = {x["id"]: x for x in p["windows"]}
    five, week = (w[k] for k in WINDOWS[harness])
    return {"five_left": five["percentRemaining"], "week_used": 100 - week["percentRemaining"],
            "week_resets": epoch(week.get("resetsAt")), "five_resets": epoch(five.get("resetsAt"))}


def quota(harness):
    return parse_quota(json.loads(run(["quota-axi", "--provider", harness, "--full", "--json"])), harness)


def pick_level(level, used):
    level = min(used + 10, 100) if level is None else level
    if used >= level - max(WRAP_POINTS.values()):
        sys.exit(f"Not started: the week is already {used}% used and the stop level is {level}%.")
    return level


def wrap_points(cfg):
    return max(WRAP_POINTS[cfg["harness"]], WRAP_POINTS[cfg["harness"]] * cfg.get("parallel", PARALLEL) // PARALLEL)


def builder(q, peer, cfg):
    """Which side builds the next task: the one with more points left to spend."""
    p = cfg.get("peer")
    if not p:
        return f"No peer in this run: build with {cfg['harness']}."
    if not q or not peer:
        return f"{p['harness'] if q else cfg['harness']}'s quota could not be read: build with {cfg['harness']}."
    mine = cfg["level"] - q["week_used"]
    theirs = 100 - peer["week_used"] - p["left"]
    side = cfg["harness"]
    if theirs <= WRAP_POINTS[p["harness"]]:
        note = f" Give {p['harness']} no new task: it is at its floor."
    elif peer["five_left"] < 10:
        note = f" Leave {p['harness']} alone for now: its five-hour window is nearly empty."
    else:
        note, side = "", p["harness"] if theirs > mine else side
    return f"{cfg['harness']} has {mine} points left to spend, {p['harness']} {theirs}: build with {side}.{note}"


def result_line(cfg, used, peer=None):
    """used: the highest week reading of the run, so an unreadable quota or a weekly reset at the end does not blur it."""
    line = (f"used {used - cfg['week_used']} of {cfg['level'] - cfg['week_used']} points, "
            f"target {'reached' if used >= cfg['level'] - wrap_points(cfg) else 'missed'}")
    return line + (f"; {cfg['peer']['harness']} {100 - peer['week_used']}% left, floor {cfg['peer']['left']}%" if peer else "")


def burn(cfg, harness):
    """What past runs of this harness used, from their logs: one line per pass with the week's use and the running lanes."""
    out = {"runs": 0, "points": 0, "lanes": 0, "lane_hours": 0.0}
    for f in pathlib.Path(cfg["runs"]).expanduser().glob("afk-*/run.json"):
        past, log, state = json.loads(f.read_text("utf-8")), f.with_name("watch.log"), f.with_name("state.json")
        if past["harness"] != harness or not log.exists() or not state.exists():
            continue
        passes = re.findall(r"week used (\d+)% (\{.*?\}) \[", log.read_text("utf-8"))
        lanes = sum(bool(x["t"]) for x in json.loads(state.read_text("utf-8"))["lanes"].values())
        if passes and lanes:
            out["runs"] += 1
            out["points"] += max(0, max(int(p[0]) for p in passes) - past["week_used"])
            out["lanes"] += lanes
            out["lane_hours"] += sum(len(ast.literal_eval(p[1])) for p in passes) * PASS / HOUR
    return out


def forecast(past, lanes, points, parallel=PARALLEL):
    if past["points"] <= 0 or not past["lane_hours"]:
        return f"Forecast: no past runs to go by; {points} points to spend."
    each, rate = past["points"] / past["lanes"], past["points"] / past["lane_hours"] * parallel
    line = (f"Forecast: past lanes used {each:.1f} points each, so {lanes} lanes use about {lanes * each:.0f} of {points} points. "
            f"All of it takes about {points / rate:.1f} hours with {parallel} lanes at work.")
    return line + (" This card is too small by itself: put more work in the briefs, and expect refills." if lanes * each < 1.5 * points else "")


# --- picking repos ---

def config():
    if not CONFIG.exists():
        sys.exit(f'No repo list at {CONFIG}. Create it: {{"root": "<folder holding the repos>", "pool": [], "named_only": [], "never": []}}')
    c = json.loads(CONFIG.read_text("utf-8"))
    return {"runs": str(pathlib.Path.home() / "Downloads"), "pool": [], "named_only": [], "never": [], **c}


def folder(cfg, name):
    return pathlib.Path(cfg["root"]).expanduser() / name


def trusted(harness, d):
    """Read-only: a lane in an untrusted folder would stop at the trust prompt, which only the owner should answer."""
    f = pathlib.Path.home() / {"claude": ".claude.json", "agy": ".gemini/antigravity-cli/settings.json"}[harness]
    known = json.loads(f.read_text("utf-8")) if f.exists() else {}
    if harness == "claude":
        yes = [p for p, v in known.get("projects", {}).items() if v.get("hasTrustDialogAccepted")]
    else:
        yes = known.get("trustedWorkspaces", [])
    return d in {pathlib.Path(p) for p in yes}  # exact folder: a trusted parent does not cover a repo inside it


def blocker(harness, cfg, name):
    """Reason this repo cannot run at all, or None."""
    d = folder(cfg, name)
    if name in cfg["never"]:
        return "on the never list"
    if not (d / ".git").exists():
        return "no git repo there"
    if not trusted(harness, d):
        return f"folder not trusted yet: open it once in {harness} and accept the prompt"
    return None


def default_branch(d):
    try:
        return run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], d).split("/", 1)[1]
    except RuntimeError:  # origin/HEAD is only set by a clone
        have = run(["git", "branch", "-r", "--format=%(refname:short)"], d).split()
        return next((b for b in ("main", "master") if f"origin/{b}" in have), None) or "main or master"


def loose_work(d):
    """Reason not to pick this repo by itself, or None. A named repo still runs, with this as a warning."""
    try:
        run(["git", "fetch", "-q", "origin"], d)
        default = default_branch(d)
        branch = run(["git", "branch", "--show-current"], d)
        if branch != default:
            return f"on branch {branch or '(detached)'}, not {default}"
        if run(["git", "status", "--porcelain"], d):
            return "uncommitted files"
        ahead = int(run(["git", "rev-list", "--count", f"origin/{default}..HEAD"], d))
        return f"{ahead} unpushed commits" if ahead else None
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        return str(e)[:160]


def last_runs(cfg):
    out = {}
    for f in pathlib.Path(cfg["runs"]).expanduser().glob("afk-*/run.json"):
        state = f.with_name("state.json")
        if state.exists():  # none when the run was cancelled on the card
            past = json.loads(f.read_text("utf-8"))
            created = past["created"]
            for name, lane in json.loads(state.read_text("utf-8"))["lanes"].items():
                if lane["t"]:
                    name = repo_of(past, name)
                    out[name] = max(out.get(name, 0), created)
    return out


def score(d, last):
    ctx, state = d / "activeContext.md", d / "reports/masterplan.state.json"
    open_items = len(re.findall(r"^\s*[-*] \[ \]", ctx.read_text("utf-8", errors="replace"), re.M)) if ctx.exists() else 0
    page = json.loads(state.read_text("utf-8")) if state.exists() else {}
    plan = page.get("narrative") or {}
    ideas = len(plan.get("improvements") or [])
    tests = sum(1 for f in run(["git", "ls-files"], d).splitlines() if re.search(r"(^|/)(tests?|e2e|spec)/|test_|[._]test\.", f))
    ci = any((d / ".github/workflows").glob("*.y*ml"))
    commits = int(run(["git", "rev-list", "--count", "--since=90.days", "HEAD"], d))
    in_file = ((page.get("scan") or {}).get("vision") or {}).get("status") == "approved"  # STRATEGY.md or VISION.md
    vision = in_file or bool((plan.get("vision_draft") or {}).get("approved_date"))
    days = (time.time() - last) / DAY if last else None
    parts = {"ready_work": min(open_items + ideas, 20) * 2, "checks": (15 if tests else 0) + (10 if ci else 0),
             "activity": min(commits, 40) // 2, "vision": 15 if vision else 0, "recent_run": -30 if days is not None and days < 7 else 0}
    return {"score": sum(parts.values()), "parts": parts, "open_items": open_items, "masterplan_improvements": ideas,
            "test_files": tests, "commits_90d": commits, "vision_approved": vision}


def visibility(d):
    try:
        return json.loads(run(["gh", "repo", "view", "--json", "visibility"], d))["visibility"].lower()
    except Exception:
        return "unknown, treat as public"


def scan(harness, named, ban):
    cfg = config()
    last = last_runs(cfg)
    names = [n for n in dict.fromkeys([*named, *cfg["pool"]]) if n not in ban]

    def one(name):
        d = folder(cfg, name)
        why = blocker(harness, cfg, name)
        warning = None if why else loose_work(d)
        if why or (warning and name not in named):
            return {"repo": name, "why": why or warning}
        return {"repo": name, "named": name in named, "warning": warning, "folder": d.as_posix(),
                **score(d, last.get(name, 0)), "visibility": visibility(d)}

    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one, names))
    listed = {*cfg["pool"], *cfg["named_only"], *cfg["never"]}
    return {"candidates": sorted((g for g in got if "score" in g), key=lambda g: (not g["named"], -g["score"])),
            "skipped": [g for g in got if "why" in g],
            "in_no_list": sorted(p.parent.name for p in pathlib.Path(cfg["root"]).expanduser().glob("*/.git") if p.parent.name not in listed)}


def free():
    class M(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
    m = M()
    m.len = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return {"ram_gb": round(m.b / 2**30, 1), "disk_gb": round(shutil.disk_usage(pathlib.Path.home()).free / 2**30, 1)}


# --- GitHub ---

def ci_runs(folder, since):
    """(lines on red and unfinished runs on the default branch since then, links of workflows whose newest run is red)."""
    try:
        after = dt.datetime.fromtimestamp(since, dt.timezone.utc)
        runs = json.loads(run(["gh", "run", "list", "--branch", default_branch(folder), "--created", f">={after:%Y-%m-%dT%H:%M:%SZ}",
                               "--limit", "100", "--json", "databaseId,workflowName,status,conclusion,url"], folder))
    except Exception as e:
        return [f"GitHub runs not checked: {e}"], []
    newest = {}
    for r in runs:  # gh lists the newest first
        newest.setdefault(r["workflowName"], r)
    lines = [f"{r['conclusion'] or r['status']}: {r['workflowName']} {r['url']}" for r in runs if r["status"] != "completed" or r["conclusion"] in RED]
    return lines or ["no red or unfinished GitHub runs"], [r["url"] for r in newest.values() if r["conclusion"] in RED]


# --- the watcher ---

def new_lane():
    return {"status": "queued", "t": None, "reminded": False, "last_msg": 0, "since": None, "nudges": 0, "round": 1}


def new_state(cfg):
    return {"started": None, "deadline": None, "wrapped": None, "limited": False, "bad": 0,
            "ask": None, "empty": 0, "ended": 0, "peer_off": False, "peak": cfg["week_used"], "lanes": {r: new_lane() for r in cfg["repos"]}}


def idle_msg(cfg, lane):
    return IDLE_MSG.format(brief=f"{cfg.get('run', '')}/{lane}.md")  # the path, in case the first prompt never arrived


def decide(now, q, terms, done, flags, cfg, st, more=(), peer=None, nexts=()):
    """Pure apart from st. q: quota reading or None; terms: live lanes' {state, since, helper, screen}; done: {lane: result};
    more: every lane the boss has added; peer: the second quota or None;
    nexts: lanes that asked for a fresh conversation. Returns (launch|restart|send|interrupt|kill|boss|ask|end, lane or text, text) actions."""
    lanes = st["lanes"]
    if not st["started"]:
        if "cancel" in flags:
            return [("end", "cancelled before it started", "")]
        if "go" not in flags and now < cfg["start_at"]:
            return []
        st["started"] = now
        st["deadline"] = min(now + MAX_HOURS * HOUR, cfg["week_resets"] or float("inf"))
    acts = []
    for r, lane in lanes.items():
        if r in done:
            lane["status"] = "done"
        elif lane["status"] == "running" and terms.get(r, {}).get("state") == "gone":
            lane["status"] = "gone"
            acts.append(("boss", f"{r}: its terminal is gone and it left no done marker.", ""))
    for r in more:
        if r not in lanes:
            lanes[r] = new_lane()
            st["ask"], st["empty"] = None, 0
    live = [r for r, lane in lanes.items() if lane["status"] == "running"]

    def state(r):
        return terms.get(r, {}).get("state", "unknown")

    def tell(r, text):
        lanes[r]["last_msg"] = now
        acts.append(("send", r, text))

    def restart(r, why):
        lanes[r].update(last_msg=now, since=now, nudges=0, reminded=False, round=lanes[r].get("round", 1) + 1)
        lanes[r].pop("check", None)
        acts.append(("restart", r, why))

    def handover(text, r):
        return text.format(handover=HANDOVER.format(run=cfg.get("run", ""), lane=r))

    st["bad"] = 0 if q else st["bad"] + 1
    st["peak"] = max(st["peak"], q["week_used"] if q else 0)
    stop = (f"level reached, {q['week_used']}% of the week used" if q and q["week_used"] >= cfg["level"]
            else "time is up" if now >= st["deadline"]
            else "quota could not be read for 30 minutes" if st["bad"] >= BAD_STOP else None)
    if stop:
        return acts + [("interrupt", r, "") for r in live if state(r) == "working"] + [("end", stop, "")]
    if not st["wrapped"]:
        st["wrapped"] = (f"{q['week_used']}% of the week used, stop level {cfg['level']}%" if q and q["week_used"] >= cfg["level"] - wrap_points(cfg)
                         else "the time limit is close" if now >= st["deadline"] - WRAP_LEAD
                         else "quota cannot be read" if st["bad"] >= BAD_WRAP
                         else "stopped by the owner" if "cancel" in flags else None)
        if st["wrapped"]:
            for r in live:
                if state(r) != "blocked":
                    tell(r, WRAP_MSG.format(why=st["wrapped"]))
    ended = sum(x["status"] not in ("queued", "running") for x in lanes.values())
    if ended != st["ended"]:  # its report may hold new work, so an earlier "nothing found" no longer counts
        st["ended"], st["empty"] = ended, 0
    silent = st["ask"] and q and q["five_left"] > FIVE_LOW and not st["limited"] and now - st["ask"]["at"] >= REFILL_WAIT
    if st["ask"] and ("refill-none" in flags or silent):
        st["ask"], st["empty"] = None, st["empty"] + 1
        st["why"] = "no new brief came" if silent else "no more work worth doing was found"
    queued = [r for r, x in lanes.items() if x["status"] == "queued"]
    if not live and (st["wrapped"] or (not queued and st["empty"] >= REFILL_TRIES)):
        results = [done.get(r) or x["status"] for r, x in lanes.items()]
        count = ", ".join(f"{results.count(k)} {k}" for k in dict.fromkeys(results))
        return acts + [("end", f"{st['wrapped'] or st['why']} ({count})", "")]
    if peer and not st["peer_off"] and 100 - peer["week_used"] <= cfg["peer"]["left"] + WRAP_POINTS[cfg["peer"]["harness"]]:
        st["peer_off"] = True
        for r in live:
            if state(r) != "blocked":
                tell(r, PEER_MSG.format(peer=cfg["peer"]["harness"]))
    if q and q["five_left"] <= FIVE_LOW:
        if not st["limited"]:
            st["limited"], st["limited_at"] = True, now
    elif q and q["five_left"] >= FIVE_OK and st["limited"]:
        st["limited"] = st["noted"] = False
        cold = now - st.get("limited_at", now) >= COLD
        st["ask"] = None  # the boss spends the same quota, so it could not answer: ask again
        for r in live:
            lanes[r]["reminded"] = False
            if r in nexts and not st["wrapped"]:
                continue  # restarted below
            if state(r) == "working":
                lanes[r]["check"] = {"screen": None, "at": now, "cold": cold}  # it may only look at work, stuck on the limit error
            elif state(r) != "blocked":
                if cold and not st["wrapped"] and not terms.get(r, {}).get("helper"):  # a restart would end its helper too
                    restart(r, "pause")
                else:
                    tell(r, WRAP_MSG.format(why=st["wrapped"]) if st["wrapped"] else GO_MSG)
    if st["limited"] or not q:
        return acts
    note_now = q["five_left"] <= FIVE_NOTE and not st.get("noted") and not st["wrapped"]
    if note_now:
        st["noted"] = True
    for r in live:
        lane = lanes[r]
        if r in nexts and not st["wrapped"]:
            restart(r, "next")
            continue
        if state(r) == "working" and not st["wrapped"]:
            if note_now:
                tell(r, handover(NOTE_MSG, r))
            elif now - (lane.get("since") or now) >= LONG_TALK * (lane.get("nudges", 0) + 1):
                lane["nudges"] = lane.get("nudges", 0) + 1
                tell(r, handover(LONG_MSG, r))
        check, screen = lane.get("check"), terms.get(r, {}).get("screen")
        if check and state(r) != "working":
            del lane["check"]
        elif check and screen and check["screen"] is None:
            check.update(screen=screen, at=now)
        elif check and screen and screen != check["screen"]:
            del lane["check"]
        elif check and screen and now - check["at"] >= FROZEN:
            del lane["check"]
            if check.get("cold") and not st["wrapped"] and not terms[r].get("helper"):
                restart(r, "pause")
                continue
            acts.append(("interrupt", r, ""))  # a message alone would wait behind the stuck turn
            tell(r, WRAP_MSG.format(why=st["wrapped"]) if st["wrapped"] else GO_MSG)
        helper = terms.get(r, {}).get("helper") and state(r) != "blocked"
        if helper:  # it waits for a terminal it started, such as a coop peer; its idle time starts when that one stops
            lane["helped"] = now
        if helper or state(r) in ("working", "unknown"):
            if now - lane["last_msg"] >= IDLE_FIRST:  # really at work again, not just answering the reminder
                lane["reminded"] = False
            continue
        if now - max(terms[r]["since"], lane["last_msg"], lane.get("helped", 0)) < (IDLE_GAP if lane["reminded"] else IDLE_FIRST):
            continue
        if lane["reminded"]:
            lane["status"] = "stalled"
            acts.append(("kill", r, ""))  # its slot goes to the next repo, so it must not keep running
        elif state(r) == "blocked":
            lane["last_msg"] = now
            acts.append(("boss", f"{r}: {lane['t']} waits at a prompt. Leave it unanswered and put it in the report.", ""))
        else:
            tell(r, idle_msg(cfg, r))
        lane["reminded"] = True
    if not st["wrapped"]:
        busy = [repo_of(cfg, r) for r, x in lanes.items() if x["status"] == "running"]
        for r in queued:
            repo = repo_of(cfg, r)
            if len(busy) >= cfg.get("parallel", PARALLEL) or repo in busy:
                continue
            # One agent per folder: the finished lane's terminal goes before the repo's next one starts.
            acts += [("kill", x, "") for x in lanes if x != r and repo_of(cfg, x) == repo and lanes[x]["t"] and lanes[x]["status"] == "done"][-1:]
            lanes[r].update(status="running", last_msg=now, since=now)
            busy.append(repo)
            acts.append(("launch", r, ""))
        free_slots = cfg.get("parallel", PARALLEL) - len(busy)
        news = [r for r, x in lanes.items() if x["status"] == "done" and done.get(r) != "merged" and not x.get("told")]
        for r in news:
            lanes[r]["told"] = True
        idle_repo = any(r not in busy for r in cfg["folders"])  # a repo with a running lane cannot take a second one
        if st["ended"] and free_slots and idle_repo and st["empty"] < REFILL_TRIES and not any(x["status"] == "queued" for x in lanes.values()) and not (st["ask"] or {}).get("sent"):
            st["ask"] = {"at": (st["ask"] or {"at": now})["at"], "sent": True}
            so_far = ", ".join(f"{r} {done.get(r) or x['status']}" for r, x in lanes.items())
            acts.append(("ask", ASK_MSG.format(left=cfg["level"] - q["week_used"], slots=free_slots, lanes=so_far) + ASK_AGAIN * bool(st["empty"]), ""))
        else:  # a request names every lane's result already; a merged lane can wait for the end, since each message costs quota
            acts += [("boss", DONE_MSG.format(lane=r, result=done.get(r)), "") for r in news]
    return acts


def terminal(t):
    try:
        d = json.loads(run(["hc", "get", t]))
    except Exception:
        return {"state": "gone", "since": 0}
    if d.get("state") != "live":
        return {"state": "gone", "since": 0}
    return {"state": (d.get("status") or {}).get("state", "unknown"), "since": (d.get("status_ms") or 0) / 1000}


def screen_of(t):
    """A short mark of what the terminal shows, or None; two equal marks mean that nothing moved."""
    try:
        return hashlib.sha256(run(["hc", "read", t, "--lines", "0"]).encode()).hexdigest()
    except Exception:
        return None


def helped_lanes():
    """Terminals that have a child at work."""
    return {t.get("parent") for t in json.loads(run(["hc", "ls"]))["terminals"] if t["state"] == "live" and t.get("status") == "working"} - {None}


# --- messages between the boss chat, the lanes and the watcher ---

def send(t, msg):
    if json.loads(run(["hc", "send", t, msg])).get("started") is False:  # typed in, but the chat did not pick it up
        raise RuntimeError(f"{t} did not start on it")


def tell_boss(cfg, msg):
    send(cfg["boss"], msg)


def swap(path, text):
    """Write a file in one step, so another process never reads half of it."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, "utf-8")
    for n in range(20):
        try:
            return os.replace(tmp, path)
        except PermissionError:  # Windows: someone is reading it right now
            if n == 19:
                raise
            time.sleep(0.1)


def mail(here):
    """Undelivered messages, oldest first."""
    out = []
    for f in sorted((here / "mail").glob("*.json")):
        try:
            out.append((f, json.loads(f.read_text("utf-8"))))
        except FileNotFoundError:  # the watcher delivered it just now
            pass
    return out


def note(here, state, sender, to, text):
    with open(here / "messages.log", "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%m-%d %H:%M} {state} {sender} -> {to}: {text}\n")


def post(here, cfg, st, sender, to, text):
    """Send now. If that fails, queue it for the watcher; True when it arrived. to: "boss" or a lane."""
    why = "the five-hour limit" if st["limited"] else "older messages wait" if any(m["to"] == to for _, m in mail(here)) else None
    if not why:
        try:
            send(cfg["boss"] if to == "boss" else st["lanes"][to]["t"], text)
            note(here, "sent", sender, to, text)
            return True
        except Exception as e:
            why = str(e)[:160]
    (here / "mail").mkdir(exist_ok=True)
    swap(here / "mail" / f"{time.time_ns()}-{os.getpid()}-{next(SEQ):04d}.json", json.dumps({"from": sender, "to": to, "text": text}))
    note(here, f"queued ({why})", sender, to, text)
    return False


def deliver(here, cfg, st, log):
    """Send what is queued, in order for each target. What fails stays for the next pass."""
    if st["limited"]:
        return
    stuck = set()
    for f, m in mail(here):
        to = m["to"]
        if to in stuck:
            continue
        if to != "boss" and st["lanes"][to]["status"] != "running":
            f.unlink()
            note(here, "dropped, the lane has ended", m["from"], to, m["text"])
            if m["from"] == "boss":
                post(here, cfg, st, "watcher", "boss", f"afk: {to} ended before your message arrived: {m['text']}")
            continue
        try:
            send(cfg["boss"] if to == "boss" else st["lanes"][to]["t"], m["text"])
        except Exception as e:
            stuck.add(to)
            log("FAILED message to", to, e)
            continue
        f.unlink()
        note(here, "sent", m["from"], to, m["text"])


def markers(here):
    """Files that ask the watcher to act."""
    return {f.name for pattern in ("*.done", "*.refill", "refill-none", "cancel", "lanes", "*.next", "mail/*.json") for f in here.glob(pattern)}


# --- updates on the owner's phone: no model calls, so they cost no quota ---

def load_run(here):
    cfg = json.loads((here / "run.json").read_text("utf-8"))
    if (here / "lanes").exists():
        cfg["parallel"] = int((here / "lanes").read_text("utf-8"))
    return cfg


def merges(folder, since):
    """Commits that reached the default branch since then, by this clone's last fetch or push; None if unknown."""
    try:
        return int(run(["git", "rev-list", "--count", "--first-parent", f"--since=@{int(since)}", f"origin/{default_branch(folder)}"], folder))
    except Exception:
        return None


def tell_owner(st, lines, log):
    """Send to the phone; what fails goes out with the next pass."""
    unsent = st.get("phone", {}).get("unsent", []) + lines
    if not unsent:
        return
    try:
        run(["hermes", "send", "-q", "-t", "push", "AFK. " + "\n".join(unsent)])
        unsent = []
    except Exception as e:
        log("FAILED phone", e)
    st["phone"]["unsent"] = unsent[-10:]


def finish(cfg, here, why, push, log):
    """Tell the boss chat, then the owner's phone, then keep trying a stuck boss."""
    for n in range(BOSS_TRIES):
        if n:
            time.sleep(PASS)
        try:
            tell_boss(cfg, f"afk: run over, {why}. Close out {here.as_posix()} as SKILL.md step 5 says.")
            stuck = ""
        except Exception as e:
            log("FAILED end", e)
            stuck = f" Its chat {cfg['boss']} is stuck: open it to get the report."
        if push and not n:
            try:
                run(["hermes", "send", "-q", "-t", "push", push + stuck])
            except Exception as e:
                log("FAILED phone", e)
        if not stuck or terminal(cfg["boss"])["state"] == "gone":
            return


def launch(cfg, here, repo, again=None):
    """Start a lane in a new terminal. again: "next" or "pause" when it goes on from an earlier conversation."""
    task = (f"Read {(here / (repo + '.md')).as_posix()} first. It is the full brief from the owner: goal, tasks in order, limits, landing and "
            "report. Do the tasks in order, through to merge and push to the default branch as it describes. The owner is away: no questions.")
    if again:
        hand = pathlib.Path(HANDOVER.format(run=here.as_posix(), lane=repo))
        task += (f" This lane is already under way: an earlier conversation {'handed over to you' if again == 'next' else 'was cut off by the quota limit'}. "
                 f"Don't redo what is finished. {f'Then read {hand.as_posix()}' if hand.exists() else 'It left no handover, so then read its report'}, "
                 "check git status, the branches and the last commits for work in progress, and go on from there. The repo is right where the notes differ.")
    spec = {"name": repo, "folder": cfg["folders"][repo_of(cfg, repo)], "argv": cfg["argv"], "focus": False}
    if cfg["harness"] == "claude":
        spec["task"] = task
    t = json.loads(run(["herdr-app", "do", "space.new", json.dumps(spec)]))["terminal"]
    if cfg["harness"] == "agy":
        # agy started with --remote-control drops its -i prompt (seen live 2026-12-30), so send the brief once it is up.
        up = time.time() + 2 * MIN
        while terminal(t)["state"] != "idle" and time.time() < up:
            time.sleep(2)
        time.sleep(5)
        try:
            run(["hc", "send", "--if", "idle", t, task])
        except Exception:
            run(["hc", "kill", t])
            raise
    return t


def restart(cfg, here, lane, t, why):
    """The lane's old terminal goes first: two agents must never work in one folder."""
    try:
        run(["hc", "kill", t])
    except Exception:
        if terminal(t)["state"] != "gone":
            raise
    try:
        run(["hc", "rm", t])
    except Exception:  # only tidying
        pass
    return launch(cfg, here, lane, why)


def show(here, cfg, st, q, peer, terms, done, counts, end=None):
    """Rewrite status.html, the owner's live page."""
    log = here / "messages.log"
    news = log.read_text("utf-8", errors="replace").splitlines()[-12:] if log.exists() else []
    swap(here / "status.html", page(time.time(), cfg, st, q, peer, terms, done, counts, news[::-1], end))


def watch(here):
    cfg = {**load_run(here), "run": here.as_posix()}
    sp = here / "state.json"
    st = json.loads(sp.read_text("utf-8")) if sp.exists() else new_state(cfg)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # keep Windows awake while this process lives

    def log(*a):
        line = f"{dt.datetime.now():%m-%d %H:%M} " + " ".join(map(str, a))
        print(line, flush=True)
        with open(here / "watch.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")

    q, peer, counts = None, None, {}
    due = 0  # when the next full pass, with a quota reading, is due
    while True:
        seen = markers(here)
        cfg["parallel"] = load_run(here).get("parallel", PARALLEL)
        flags = {f for f in ("go", "cancel") if (here / f).exists()}
        if not (st["started"] or flags or time.time() >= cfg["start_at"]):
            time.sleep(5)
            continue
        full = not q or time.time() >= due  # an early pass, for a new file, uses the last reading
        if full:
            due = time.time() + PASS
            try:
                q = quota(cfg["harness"])
            except Exception as e:
                q = None
                log("quota:", e)
            try:
                peer = quota(cfg["peer"]["harness"]) if cfg.get("peer") else None
            except Exception as e:
                peer = None
                log("peer quota:", e)
        terms = {r: terminal(x["t"]) for r, x in st["lanes"].items() if x["t"] and x["status"] == "running"}
        try:
            helped = helped_lanes() if terms else set()
        except Exception as e:
            helped = set()
            log("helpers:", e)
        for r in terms:
            terms[r]["helper"] = st["lanes"][r]["t"] in helped
            if full and st["lanes"][r].get("check"):
                terms[r]["screen"] = screen_of(st["lanes"][r]["t"])
        done = {f.stem: f.read_text("utf-8").strip() for f in here.glob("*.done")}
        if (here / "refill-none").exists():
            flags.add("refill-none")
            (here / "refill-none").unlink()
        more = [f.stem for f in sorted(here.glob("*.refill"), key=lambda f: f.stat().st_mtime)]
        nexts = {f.stem for f in here.glob("*.next")}
        acts = decide(time.time(), q, terms, done, flags, cfg, st, more, peer, nexts)
        # burn() counts every "week used" line as a full pass, so an early one is worded differently.
        log("early pass" if not full else f"5h left {q['five_left']}% week used {q['week_used']}%" if q else "no reading", {r: s["state"] + "+helper" * s["helper"] for r, s in terms.items()}, [a[:2] for a in acts],
            f"{cfg['peer']['harness']} left {100 - peer['week_used']}%" if peer else "")
        deliver(here, cfg, st, log)  # before the new messages, so each target gets them in order
        for kind, who, text in acts:
            try:
                if kind == "launch":
                    st["lanes"][who]["t"] = launch(cfg, here, who)
                elif kind == "restart":
                    (here / f"{who}.next").unlink(missing_ok=True)
                    st["lanes"][who]["t"] = restart(cfg, here, who, st["lanes"][who]["t"], text)
                elif kind in ("interrupt", "kill"):
                    run(["hc", kind, st["lanes"][who]["t"]])
                elif kind == "send":
                    post(here, cfg, st, "watcher", who, text)
                elif kind == "boss":
                    post(here, cfg, st, "watcher", "boss", f"afk: {who} Run folder: {here.as_posix()}")
                elif kind == "ask":
                    tell_boss(cfg, f"afk: {who} Run folder: {here.as_posix()}")
            except Exception as e:
                log("FAILED", kind, who, e)
                if kind in ("launch", "restart"):  # never retry: the space may exist, and a second copy would fight the first
                    st["lanes"][who]["status"] = "failed"
                if kind == "ask":
                    st["ask"]["sent"] = False
        end = next((a[1] for a in acts if a[0] == "end"), None)
        if full:
            counts = {r: merges(cfg["folders"][repo_of(cfg, r)], st["started"]) for r, x in st["lanes"].items() if x["t"] and st["started"]}
        if not end:  # the end has its own message
            tell_owner(st, updates(time.time(), q, terms, done, cfg, st, counts), log)
        try:
            show(here, cfg, st, q, peer, terms, done, counts, end)
        except Exception as e:  # the page is a convenience; the run goes on without it
            log("FAILED page", e)
        swap(sp, json.dumps(st, indent=1))
        if end:
            if st["started"]:
                end = f"{result_line(cfg, st['peak'], peer)}: {end}"
            finish(cfg, here, end, f"AFK run over, {end}." if st["started"] else None, log)
            return
        if st["wrapped"]:  # a lane that asked just before got the wrap-up message instead
            for f in here.glob("*.next"):
                f.unlink()
        seen &= markers(here)  # refill-none was used up above, and may come again
        time.sleep(TICK)
        while time.time() < due and not markers(here) - seen:
            time.sleep(TICK)


# --- commands ---

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("names", nargs="*")
    p.add_argument("--ban", default="")
    s = sub.add_parser("start")
    s.add_argument("--boss", default=os.environ.get("HC_TERMINAL_ID"))
    s.add_argument("--repos", required=True)
    s.add_argument("--reserves", default="")
    s.add_argument("--peer", choices=WINDOWS)
    s.add_argument("--peer-left", type=int)
    s.add_argument("--wait", type=float, default=10)
    s.add_argument("--lanes", type=int, choices=range(1, MAX_LANES + 1), default=PARALLEL)
    s.add_argument("--updates", type=int, default=UPDATES)
    n = sub.add_parser("lanes")
    n.add_argument("count", type=int, choices=range(1, MAX_LANES + 1))
    for x in (p, s):
        x.add_argument("--harness", choices=WINDOWS, required=True)
        x.add_argument("--level", type=int)
    d = sub.add_parser("done")
    d.add_argument("--repo", required=True)
    d.add_argument("--result", choices=("merged", "parked", "nothing"), required=True)
    x = sub.add_parser("next")
    x.add_argument("--repo", required=True)
    x.add_argument("--run", type=lambda p: pathlib.Path(p).expanduser().resolve(), required=True)
    t = sub.add_parser("tell")
    t.add_argument("--to", required=True, help="boss, or a lane")
    t.add_argument("--from", dest="sender", default="boss", help="the lane that writes to the boss")
    t.add_argument("text")
    f = sub.add_parser("refill")
    answer = f.add_mutually_exclusive_group(required=True)
    answer.add_argument("--lanes")
    answer.add_argument("--none", action="store_true")
    for x in (s, d, t, f, n, *(sub.add_parser(c) for c in ("go", "cancel", "status", "builder", "watch"))):
        x.add_argument("--run", type=lambda p: pathlib.Path(p).expanduser().resolve(), required=True)
    a = ap.parse_args()

    if a.cmd == "pick":
        q = quota(a.harness)
        level = pick_level(a.level, q["week_used"])
        print(json.dumps({"quota": q, "level": level, "free": free(), "forecast": forecast(burn(config(), a.harness), 3, level - q["week_used"]),
                          **scan(a.harness, a.names, a.ban.split(","))}, indent=1))
    elif a.cmd == "start":
        if bool(a.peer) != (a.peer_left is not None) or a.peer == a.harness:
            sys.exit("Not started: --peer names the other harness and needs --peer-left.")
        cfg, q, names = config(), quota(a.harness), a.repos.split(",")
        reserves = [n for n in a.reserves.split(",") if n and n not in names]
        level = pick_level(a.level, q["week_used"])
        bad = {n: blocker(a.harness, cfg, n) for n in [*names, *reserves]}
        bad = {n: w for n, w in bad.items() if w} | {n: "no brief" for n in names if not (a.run / f"{n}.md").exists()}
        if bad or len(names) > max(3, a.lanes) or not a.boss:
            sys.exit(f"Not started: {bad or (f'at most {max(3, a.lanes)} repos' if a.boss else 'HC_TERMINAL_ID is empty, so this is not a Herdr terminal')}")
        (a.run / "run.json").write_text(json.dumps({
            "harness": a.harness, "level": level, "week_used": q["week_used"], "week_resets": q["week_resets"], "boss": a.boss, "repos": names,
            "reserves": reserves, "peer": {"harness": a.peer, "left": a.peer_left} if a.peer else None,
            "folders": {n: folder(cfg, n).as_posix() for n in [*names, *reserves]}, "argv": cfg.get("argv", {}).get(a.harness, LANE_ARGV[a.harness]),
            "parallel": a.lanes, "updates": a.updates, "pool": cfg.get("pool", []), "created": time.time(), "start_at": time.time() + a.wait * MIN}, indent=1), "utf-8")
        name = "watch-" + re.sub(r"[^a-z0-9_-]", "-", a.run.name.lower())[:26]
        print(run(["hc", "run", "--bg", "--rm", "--no-notify", "--outlive-parent", "--name", name, "--cwd", str(a.run), "--",
                   sys.executable, "-X", "utf8", str(pathlib.Path(__file__).resolve()), "watch", "--run", str(a.run)]))
        print(forecast(burn(cfg, a.harness), len(names), level - q["week_used"], a.lanes))
    elif a.cmd == "refill":
        cfg = json.loads((a.run / "run.json").read_text("utf-8"))
        lanes = [] if a.none else a.lanes.split(",")
        for n in lanes:
            why = ("not on the card" if repo_of(cfg, n) not in cfg["folders"] else "no brief" if not (a.run / f"{n}.md").exists()
                   else "already used, take the next number" if n in cfg["repos"] or (a.run / f"{n}.refill").exists() else None)
            if why:
                sys.exit(f"Nothing added: {n}: {why}.")
        for name in [f"{n}.refill" for n in lanes] or ["refill-none"]:
            (a.run / name).write_text("", "utf-8")
            print("ok:", name)
    elif a.cmd == "tell":
        if (a.to == "boss") == (a.sender == "boss"):
            sys.exit("Not sent: a lane writes with --to boss --from <lane>, the boss with --to <lane>.")
        if not (a.run / "state.json").exists():
            sys.exit("Not sent: the run has not started.")
        cfg, st = (json.loads((a.run / n).read_text("utf-8")) for n in ("run.json", "state.json"))
        lane = a.sender if a.to == "boss" else a.to
        x = st["lanes"].get(lane)
        if not x or x["status"] != "running" or not x["t"]:
            sys.exit(f"Not sent: {lane} is not running.")
        text = f"afk {lane}: {a.text}" if a.to == "boss" else f"AFK BOSS: {a.text}"
        print("ok: delivered" if post(a.run, cfg, st, a.sender, a.to, text) else "ok: queued, the watcher delivers it as soon as it can")
    elif a.cmd == "next":
        st = json.loads((a.run / "state.json").read_text("utf-8"))
        x, hand = st["lanes"].get(a.repo), a.run / f"{a.repo}-handover.md"
        if not x or x["status"] != "running":
            sys.exit(f"Not recorded: {a.repo} is not running.")
        if st["wrapped"]:
            sys.exit("Not recorded: the run is wrapping up. Write your report and run the done command instead.")
        if not hand.exists() or hand.stat().st_mtime < (x.get("since") or 0):
            sys.exit(f"Not recorded: write the handover for this conversation first, to {hand.as_posix()}.")
        (a.run / f"{a.repo}.next").write_text("", "utf-8")
        print("ok: stop here. This terminal closes and a fresh conversation goes on from your handover.")
    elif a.cmd == "builder":
        cfg = json.loads((a.run / "run.json").read_text("utf-8"))

        def reading(harness):
            try:
                return quota(harness)
            except Exception:  # a lane must get an answer even while quota-axi is rate limited
                return None
        print(builder(reading(cfg["harness"]), reading(cfg["peer"]["harness"]) if cfg["peer"] else None, cfg))
    elif a.cmd == "lanes":
        swap(a.run / "lanes", str(a.count))
        print(f"ok: up to {a.count} lanes at once")
    elif a.cmd == "watch":
        watch(a.run)
    elif a.cmd == "status":
        if not (a.run / "state.json").exists():
            cfg = json.loads((a.run / "run.json").read_text("utf-8"))
            print(f"waiting to start {', '.join(cfg['repos'])} at {dt.datetime.fromtimestamp(cfg['start_at']):%H:%M}")
            return
        print((a.run / "state.json").read_text("utf-8"))
        print("\n".join((a.run / "watch.log").read_text("utf-8").splitlines()[-5:]))
        cfg = load_run(a.run)
        st = json.loads((a.run / "state.json").read_text("utf-8"))
        if "peak" in st:
            print(result_line(cfg, st["peak"]))
        for r in dict.fromkeys(repo_of(cfg, n) for n, x in st["lanes"].items() if x["t"]):
            print(f"{r}:", *ci_runs(cfg["folders"][r], cfg["created"])[0], sep="\n  ")
    else:
        name, text = (f"{a.repo}.done", a.result) if a.cmd == "done" else (a.cmd, "")
        if a.cmd == "done":
            cfg = json.loads((a.run / "run.json").read_text("utf-8"))
            lines, red = ci_runs(cfg["folders"][repo_of(cfg, a.repo)], cfg["created"])
            if red and a.result == "merged":
                sys.exit(f"Not recorded: the newest GitHub run failed on the default branch: {', '.join(red)}. "
                         "Fix or revert it and push, or use --result parked and say why in the report.")
            print("Put these in your report:", *lines, sep="\n  ")
        (a.run / name).write_text(text, "utf-8")
        print("ok:", name)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        sys.exit(f"Failed: {e}")
