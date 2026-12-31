"""Mechanical half of /afk: score repos, start a run, watch quota, launch and stop lanes. No model calls.

  afk.py pick  --harness claude|agy [--level N] [--ban a,b] [repo ...]
  afk.py start --run DIR --harness claude|agy [--level N] --repos a,b,c [--wait MIN] [--boss tN]
  afk.py go | cancel | status --run DIR
  afk.py done  --run DIR --repo NAME --result merged|parked|nothing
  afk.py watch --run DIR        (started by "start"; do not run it by hand)

Files in DIR: run.json (written once by start), state.json and watch.log (watcher only),
go / cancel / <repo>.done (markers), <repo>.md (brief), <repo>-report.md (lane).
"""
import argparse
import concurrent.futures
import ctypes
import datetime as dt
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

CONFIG = pathlib.Path(os.environ.get("AFK_CONFIG") or pathlib.Path.home() / ".config/afk/repos.json")
WINDOWS = {"claude": ("five_hour", "seven_day"), "agy": ("gemini_5h", "gemini_weekly")}
# How a lane's harness starts; launch() gives it the brief.
# space.new takes no environment, so Code Mode (experimental) is switched on through --settings. A file, because
# Herdr starts lanes through PowerShell 5.1, which strips the quotes from inline JSON (seen live 2026-12-30).
CODE_MODE = pathlib.Path(__file__).resolve().with_name("code-mode.json").as_posix()
LANE_ARGV = {"claude": ["claude", "--model", "opus", "--effort", "high", "--settings", CODE_MODE], "agy": ["agy"]}
MIN, HOUR, DAY = 60, 3600, 86400
PARALLEL, MAX_HOURS, WRAP_POINTS, WRAP_LEAD = 2, 12, 2, 20 * MIN
FIVE_LOW, FIVE_OK = 3, 8
IDLE_FIRST, IDLE_GAP = 10 * MIN, 30 * MIN
BAD_WRAP, BAD_STOP, QUOTA_AGE = 5, 10, 10 * MIN
PASS = 3 * MIN
BOSS_TRIES = 11  # one per PASS, so 30 minutes
RED = ("failure", "timed_out", "startup_failure")  # not "cancelled": a newer push cancels the older run

WRAP_MSG = ("AFK WRAP UP ({why}). Start nothing new. Finish or park the current piece, merge and push only what passed "
            "review and checks, write your report, run the done command from your brief, then stop.")
GO_MSG = "The five-hour limit has reset. Continue your brief where you left off; check git status first."
IDLE_MSG = ("You stopped without running the done command. If work is left, continue your brief. "
            "If you are finished or stuck, write your report and run the done command.")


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
            "week_resets": epoch(week.get("resetsAt"))}


def quota(harness):
    return parse_quota(json.loads(run(["quota-axi", "--provider", harness, "--full", "--json"])), harness)


def pick_level(level, used):
    level = min(used + 10, 100) if level is None else level
    if used >= level - WRAP_POINTS:
        sys.exit(f"Not started: the week is already {used}% used and the stop level is {level}%.")
    return level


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
            created = json.loads(f.read_text("utf-8"))["created"]
            for name, lane in json.loads(state.read_text("utf-8"))["lanes"].items():
                if lane["t"]:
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

def new_state(cfg):
    return {"started": None, "deadline": None, "wrapped": None, "limited": False, "bad": 0,
            "lanes": {r: {"status": "queued", "t": None, "reminded": False, "last_msg": 0} for r in cfg["repos"]}}


def decide(now, q, terms, done, flags, cfg, st):
    """Pure apart from st. q: quota reading or None; terms: live lanes' {state, since, helper}; done: {repo: result}.
    Returns (launch|send|interrupt|kill|boss|end, repo or text, text) actions."""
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
    live = [r for r, lane in lanes.items() if lane["status"] == "running"]

    def state(r):
        return terms.get(r, {}).get("state", "unknown")

    def tell(r, text):
        lanes[r]["last_msg"] = now
        acts.append(("send", r, text))

    st["bad"] = 0 if q else st["bad"] + 1
    stop = (f"level reached, {q['week_used']}% of the week used" if q and q["week_used"] >= cfg["level"]
            else "time is up" if now >= st["deadline"]
            else "quota could not be read for 30 minutes" if st["bad"] >= BAD_STOP else None)
    if stop:
        return acts + [("interrupt", r, "") for r in live if state(r) == "working"] + [("end", stop, "")]
    if not st["wrapped"]:
        st["wrapped"] = (f"{q['week_used']}% of the week used, stop level {cfg['level']}%" if q and q["week_used"] >= cfg["level"] - WRAP_POINTS
                         else "the time limit is close" if now >= st["deadline"] - WRAP_LEAD
                         else "quota cannot be read" if st["bad"] >= BAD_WRAP
                         else "stopped by the owner" if "cancel" in flags else None)
        if st["wrapped"]:
            for r in live:
                if state(r) != "blocked":
                    tell(r, WRAP_MSG.format(why=st["wrapped"]))
    if not live and (st["wrapped"] or all(x["status"] != "queued" for x in lanes.values())):
        results = [done.get(r) or x["status"] for r, x in lanes.items()]
        count = ", ".join(f"{results.count(k)} {k}" for k in dict.fromkeys(results))
        return acts + [("end", f"{st['wrapped'] or 'nothing left to run'} ({count})", "")]
    if q and q["five_left"] <= FIVE_LOW:
        st["limited"] = True
    elif q and q["five_left"] >= FIVE_OK and st["limited"]:
        st["limited"] = False
        for r in live:
            lanes[r]["reminded"] = False
            if state(r) not in ("working", "blocked"):
                tell(r, WRAP_MSG.format(why=st["wrapped"]) if st["wrapped"] else GO_MSG)
    if st["limited"] or not q:
        return acts
    for r in live:
        lane = lanes[r]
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
            tell(r, IDLE_MSG)
        lane["reminded"] = True
    if not st["wrapped"]:
        slots = PARALLEL - sum(x["status"] == "running" for x in lanes.values())
        for r in [r for r, x in lanes.items() if x["status"] == "queued"][:max(slots, 0)]:
            lanes[r].update(status="running", last_msg=now)
            acts.append(("launch", r, ""))
    return acts


def terminal(t):
    try:
        d = json.loads(run(["hc", "get", t]))
    except Exception:
        return {"state": "gone", "since": 0}
    if d.get("state") != "live":
        return {"state": "gone", "since": 0}
    return {"state": (d.get("status") or {}).get("state", "unknown"), "since": (d.get("status_ms") or 0) / 1000}


def helped_lanes():
    """Terminals that have a child at work."""
    return {t.get("parent") for t in json.loads(run(["hc", "ls"]))["terminals"] if t["state"] == "live" and t.get("status") == "working"} - {None}


def tell_boss(cfg, msg):
    if json.loads(run(["hc", "send", cfg["boss"], msg])).get("started") is False:  # typed in, but the chat did not pick it up
        raise RuntimeError(f"{cfg['boss']} did not start on it")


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


def launch(cfg, here, repo):
    task = (f"Read {(here / (repo + '.md')).as_posix()} first. It is the full brief from the owner: goal, tasks in order, limits, landing and "
            "report. Do the tasks in order, through to merge and push to the default branch as it describes. The owner is away: no questions.")
    spec = {"name": repo, "folder": cfg["folders"][repo], "argv": cfg["argv"], "focus": False}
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


def watch(here):
    cfg = json.loads((here / "run.json").read_text("utf-8"))
    sp = here / "state.json"
    st = json.loads(sp.read_text("utf-8")) if sp.exists() else new_state(cfg)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # keep Windows awake while this process lives

    def log(*a):
        line = f"{dt.datetime.now():%m-%d %H:%M} " + " ".join(map(str, a))
        print(line, flush=True)
        with open(here / "watch.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")

    while True:
        flags = {f for f in ("go", "cancel") if (here / f).exists()}
        if not (st["started"] or flags or time.time() >= cfg["start_at"]):
            time.sleep(5)
            continue
        try:
            q = quota(cfg["harness"])
        except Exception as e:
            q = None
            log("quota:", e)
        terms = {r: terminal(x["t"]) for r, x in st["lanes"].items() if x["t"] and x["status"] == "running"}
        try:
            helped = helped_lanes() if terms else set()
        except Exception as e:
            helped = set()
            log("helpers:", e)
        for r in terms:
            terms[r]["helper"] = st["lanes"][r]["t"] in helped
        done = {f.stem: f.read_text("utf-8").strip() for f in here.glob("*.done")}
        acts = decide(time.time(), q, terms, done, flags, cfg, st)
        log(f"5h left {q['five_left']}% week used {q['week_used']}%" if q else "no reading", {r: s["state"] + "+helper" * s["helper"] for r, s in terms.items()}, [a[:2] for a in acts])
        for kind, who, text in acts:
            try:
                if kind == "launch":
                    st["lanes"][who]["t"] = launch(cfg, here, who)
                elif kind in ("send", "interrupt", "kill"):
                    run(["hc", kind, st["lanes"][who]["t"], *([text] if text else [])])
                elif kind == "boss":
                    tell_boss(cfg, f"afk: {who}")
            except Exception as e:
                log("FAILED", kind, who, e)
                if kind == "launch":  # never retry: the space may exist, and a second copy would fight the first
                    st["lanes"][who]["status"] = "failed"
        sp.write_text(json.dumps(st, indent=1), "utf-8")
        end = next((a[1] for a in acts if a[0] == "end"), None)
        if end:
            week = f", week at {q['week_used']}%" if q else ""
            finish(cfg, here, end, f"AFK run over: {end}{week}." if st["started"] else None, log)
            return
        time.sleep(PASS)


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
    s.add_argument("--wait", type=float, default=10)
    for x in (p, s):
        x.add_argument("--harness", choices=WINDOWS, required=True)
        x.add_argument("--level", type=int)
    d = sub.add_parser("done")
    d.add_argument("--repo", required=True)
    d.add_argument("--result", choices=("merged", "parked", "nothing"), required=True)
    for x in (s, d, *(sub.add_parser(c) for c in ("go", "cancel", "status", "watch"))):
        x.add_argument("--run", type=lambda p: pathlib.Path(p).expanduser().resolve(), required=True)
    a = ap.parse_args()

    if a.cmd == "pick":
        q = quota(a.harness)
        print(json.dumps({"quota": q, "level": pick_level(a.level, q["week_used"]), "free": free(),
                          **scan(a.harness, a.names, a.ban.split(","))}, indent=1))
    elif a.cmd == "start":
        cfg, q, names = config(), quota(a.harness), a.repos.split(",")
        level = pick_level(a.level, q["week_used"])
        bad = {n: blocker(a.harness, cfg, n) for n in names}
        bad = {n: w for n, w in bad.items() if w} | {n: "no brief" for n in names if not (a.run / f"{n}.md").exists()}
        if bad or len(names) > 3 or not a.boss:
            sys.exit(f"Not started: {bad or ('at most 3 repos' if a.boss else 'HC_TERMINAL_ID is empty, so this is not a Herdr terminal')}")
        (a.run / "run.json").write_text(json.dumps({
            "harness": a.harness, "level": level, "week_used": q["week_used"], "week_resets": q["week_resets"], "boss": a.boss, "repos": names,
            "folders": {n: folder(cfg, n).as_posix() for n in names}, "argv": cfg.get("argv", {}).get(a.harness, LANE_ARGV[a.harness]),
            "created": time.time(), "start_at": time.time() + a.wait * MIN}, indent=1), "utf-8")
        name = "watch-" + re.sub(r"[^a-z0-9_-]", "-", a.run.name.lower())[:26]
        print(run(["hc", "run", "--bg", "--rm", "--no-notify", "--outlive-parent", "--name", name, "--cwd", str(a.run), "--",
                   sys.executable, "-X", "utf8", str(pathlib.Path(__file__).resolve()), "watch", "--run", str(a.run)]))
    elif a.cmd == "watch":
        watch(a.run)
    elif a.cmd == "status":
        if not (a.run / "state.json").exists():
            cfg = json.loads((a.run / "run.json").read_text("utf-8"))
            print(f"waiting to start {', '.join(cfg['repos'])} at {dt.datetime.fromtimestamp(cfg['start_at']):%H:%M}")
            return
        print((a.run / "state.json").read_text("utf-8"))
        print("\n".join((a.run / "watch.log").read_text("utf-8").splitlines()[-5:]))
        cfg = json.loads((a.run / "run.json").read_text("utf-8"))
        for r in cfg["repos"]:
            print(f"{r}:", *ci_runs(cfg["folders"][r], cfg["created"])[0], sep="\n  ")
    else:
        name, text = (f"{a.repo}.done", a.result) if a.cmd == "done" else (a.cmd, "")
        if a.cmd == "done":
            cfg = json.loads((a.run / "run.json").read_text("utf-8"))
            lines, red = ci_runs(cfg["folders"][a.repo], cfg["created"])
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
