"""What the owner sees of a run: lines for the phone and the live status page. Pure text, no commands and no model calls."""
import datetime as dt
import html

MIN = 60
ENDED = {"merged": "finished, merged", "parked": "finished, some work parked", "nothing": "finished, nothing to merge",
         "gone": "stopped, its terminal is gone", "stalled": "stopped answering", "failed": "could not start"}
PACE_SPAN = 9 * MIN, 20 * MIN  # the burn is measured over at least and at most this long
PACE_WARN = 60 * MIN  # warn when the window would be empty within this time


def repo_of(cfg, lane):
    return lane if lane in cfg["folders"] else lane.rpartition(".")[0]


def clock(t):
    return f"{dt.datetime.fromtimestamp(t):%H:%M}"


def lane_state(r, x, terms, done):
    """One word for a lane: queued, working, idle, blocked, or how it ended."""
    if x["status"] == "done":
        return done.get(r) or "done"
    if x["status"] != "running":
        return x["status"]
    t = terms.get(r, {})
    return "blocked" if t.get("state") == "blocked" else "working" if t.get("helper") or t.get("state", "working") in ("working", "unknown") else "idle"


def runs_out(now, q, told):
    """When the five-hour window will be empty at the pace of the last minutes, or None while that is unknown or after its reset."""
    seen = told.setdefault("pace", [])
    if seen and q["five_left"] > seen[-1][1] + 2:  # a new window
        seen.clear()
        told["warned"] = False
    if not seen or now - seen[-1][0] >= 2 * MIN:
        seen.append([now, q["five_left"]])
    while now - seen[0][0] > PACE_SPAN[1]:
        seen.pop(0)
    used = seen[0][1] - q["five_left"]
    if now - seen[0][0] < PACE_SPAN[0] or used <= 0:
        return None
    empty = now + q["five_left"] * (now - seen[0][0]) / used
    return empty if empty < (q.get("five_resets") or float("inf")) else None


def updates(now, q, terms, done, cfg, st, counts):
    """What the owner has not been told yet, as lines; a summary every cfg["updates"] minutes, except during the five-hour limit.
    counts: {lane: commits merged in its repo since the start, or None}."""
    if not st["started"]:
        return []
    every = cfg.get("updates", 60) * MIN
    told = st.setdefault("phone", {"limited": False, "wrapped": False, "lanes": {}, "due": st["started"] + every, "unsent": []})
    lanes, out, harness = st["lanes"], [], cfg["harness"]

    def name(r):  # only repos in the public pool go out by name: the others may belong to clients
        return r if repo_of(cfg, r) in cfg.get("pool", []) else f"lane {list(lanes).index(r) + 1}"
    live = [r for r, x in lanes.items() if x["status"] == "running"]
    new = [r for r in live if r not in told["lanes"]]
    if new:
        out.append("Started: " + ", ".join(map(name, new)) + ".")
    for r, x in lanes.items():
        waits = x["status"] == "running" and x["reminded"] and terms.get(r, {}).get("state") == "blocked"
        state = "blocked" if waits else (done.get(r) or x["status"]) if x["status"] == "done" else x["status"]
        if state not in ("queued", "running") and told["lanes"].get(r) != state:
            out.append(f"{name(r)}: " + ("waits at a prompt that only you can answer." if waits else ENDED.get(state, state) + "."))
        if state != "queued":
            told["lanes"][r] = state
    if st["wrapped"] and not told["wrapped"]:
        told["wrapped"] = True
        out.append(f"Wrapping up: {st['wrapped']}.")
    if st["limited"] != told["limited"]:
        told["limited"] = st["limited"]
        n = f"{len(live)} lane{'s' * (len(live) != 1)}"
        until = f" until {clock(q['five_resets'])}" if q and q.get("five_resets") else ""
        out.append(f"{harness}'s five-hour quota is used up: {n} on hold{until}." if st["limited"]
                   else f"{harness}'s five-hour quota is back: {n} told to go on.")
    if q and not st["limited"]:
        empty = told["empty"] = runs_out(now, q, told)
        if empty and empty - now <= PACE_WARN and not told.get("warned") and not st["wrapped"]:
            told["warned"] = True
            back = f" It is back at {clock(q['five_resets'])}." if q.get("five_resets") else ""
            out.append(f"At this pace {harness}'s five-hour quota runs out at {clock(empty)}.{back}")
    if every and now >= told["due"]:
        told["due"] = now + every
        if q and not st["limited"]:
            rows = []
            for r in live:
                n, state = counts.get(r), lane_state(r, lanes[r], terms, done)
                rows.append(f"{name(r)} {'idle' if state == 'blocked' else state}" + (f", {n} merge{'s' * (n != 1)}" if n is not None else ""))
            out.append("; ".join(rows or ["No lane at work"]) + f". {harness}: {q['five_left']}% of its five-hour quota left, "
                       f"{q['week_used']}% of the week used. Ends by {clock(st['deadline'])}.")
    return out


STYLE = """:root{color-scheme:light dark;--bg:#fbfbf8;--ink:#1d2521;--soft:#5c6a62;--line:#dfe5e0;--card:#fff;--go:#11603f;--warn:#a4480a}
@media(prefers-color-scheme:dark){:root{--bg:#141816;--ink:#e6ece8;--soft:#9aa8a0;--line:#2c3530;--card:#1c221f;--go:#6fcf9f;--warn:#f0a35e}}
body{font:16px/1.5 system-ui;max-width:44rem;margin:auto;padding:1rem;color:var(--ink);background:var(--bg)}h1{font-size:1.3rem;margin:.2rem 0}h2{font-size:1.05rem;margin:1.5rem 0 .4rem}
p{margin:.3rem 0}.soft{color:var(--soft);font-size:.9rem}.row{display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap}.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.6rem .8rem;margin:.5rem 0}
.bar{height:10px;border-radius:5px;background:var(--line);overflow:hidden;margin:.25rem 0 .7rem}.bar i{display:block;height:100%;background:var(--go)}.working,.merged{color:var(--go)}.blocked,.failed,.gone,.stalled,.parked{color:var(--warn)}
li{margin:.3rem 0;overflow-wrap:anywhere}ul{padding-left:1.1rem}"""


def page(now, cfg, st, q, peer, terms, done, counts, news, end=None):
    """The live page as HTML. It is a local file, so repos have their real names."""
    e = html.escape

    def bar(label, left):
        return f'<div class="row"><span>{e(label)}</span><b>{left}% left</b></div><div class="bar"><i style="width:{max(0, min(100, left))}%"></i></div>'
    told = st.get("phone", {})
    head = (f"Run over: {end}" if end else "Waiting to start" if not st["started"] else f"Wrapping up: {st['wrapped']}" if st["wrapped"]
            else f"On hold: {cfg['harness']}'s five-hour quota is used up" if st["limited"] else "Running")
    times = [f"back at {clock(q['five_resets'])}" if st["limited"] and q and q.get("five_resets") else None,
             f"quota runs out at {clock(told['empty'])} at this pace" if told.get("empty") and not st["limited"] and not end else None,
             f"ends by {clock(st['deadline'])}" if st["started"] and not end else None]
    bars = (bar(f"{cfg['harness']}, five hours", q["five_left"]) + bar(f"{cfg['harness']}, week (stops at {100 - cfg['level']}%)", 100 - q["week_used"])) if q else "<p>Quota could not be read.</p>"
    if peer:
        bars += bar(f"{cfg['peer']['harness']}, week (floor {cfg['peer']['left']}%)", 100 - peer["week_used"])
    rows = ""
    for r, x in st["lanes"].items():
        state, n = lane_state(r, x, terms, done), counts.get(r)
        facts = [f"{n} merge{'s' * (n != 1)} in this repo" if n is not None else None, f"conversation {x['round']}" if x.get("round", 1) > 1 else None]
        rows += (f'<div class="card"><div class="row"><b>{e(r)}</b><span class="{e(state)}">{e(ENDED.get(state, state))}</span></div>'
                 f'<div class="soft">{e(", ".join(f for f in facts if f))}</div></div>')
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'{"" if end else "<meta http-equiv=" + chr(34) + "refresh" + chr(34) + " content=" + chr(34) + "60" + chr(34) + ">"}<title>AFK run status</title><style>{STYLE}</style>'
            f'<h1>{e(head)}</h1><p class="soft">{e(", ".join(t for t in times if t))}</p><p class="soft">Updated {clock(now)}. {"" if end else "If this is more than 10 minutes old, the watcher has stopped."}</p>'
            f'<h2>Quota</h2>{bars}<h2>Lanes</h2>{rows}<h2>Latest messages</h2><ul>{"".join(f"<li>{e(m[:300])}</li>" for m in news) or "<li>None yet</li>"}</ul></html>')
