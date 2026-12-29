"""Responsive HTML/SVG visuals and deterministic renderer for /masterplan."""
from __future__ import annotations

import html
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

from scan import page_vision_date

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
ARROW_SVG = (
    '<svg class="arr-ico" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">'
    '<path d="M3 8h9m-3-3 3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def esc(val: object) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def safe_href(url: str | None) -> str | None:
    if not url:
        return None
    u = str(url).strip()
    if not u or any(ord(ch) < 32 for ch in u):
        return None
    parsed = urlparse(u)
    if parsed.scheme:
        return u if parsed.scheme.lower() in {"http", "https"} else None
    if u.startswith("//"):
        return None
    return u


def _short_tail(path: str, max_len: int = 34) -> str:
    p = str(path)
    if len(p) <= max_len:
        return p
    parts = p.split("/")
    tail = parts[-1]
    for seg in reversed(parts[:-1]):
        cand = f"{seg}/{tail}"
        if len(cand) + 4 <= max_len:
            tail = cand
        else:
            break
    return ".../" + tail


def _obsolete_drawer(items: list[dict], heading: str = "Archived / obsolete") -> str:
    if not items:
        return ""
    rows = []
    for it in items:
        reason = esc(it.get("reason", "Archived"))
        dt = esc(it.get("date", ""))
        label = esc(it.get("label", ""))
        meta = f"{reason} · {dt}" if dt else reason
        rows.append(f'<li><span>{label}</span> <span class="obs-meta">{meta}</span></li>')
    return (
        f'<details class="obsolete"><summary>{esc(heading)} ({len(items)})</summary>'
        f'<ul>{"".join(rows)}</ul></details>'
    )


def _repo_href(href: str | None, repo_rel: str = "") -> str | None:
    safe = safe_href(href)
    if not safe:
        return None
    if safe.lower().startswith(("http://", "https://")):
        return safe
    # Strip trailing :line or :line-line suffix from relative file hrefs (keep it in the label)
    clean = re.sub(r":\d+(?:-\d+)?$", "", safe)
    if clean.startswith(("../", "./", "/")):
        return clean
    if repo_rel and repo_rel != ".":
        return f"{repo_rel.rstrip('/')}/{clean}"
    return clean


def _render_link(href: str | None, text: str, repo_rel: str = "") -> str:
    safe = _repo_href(href, repo_rel)
    if safe:
        attrs = ' target="_blank" rel="noopener noreferrer"' if safe.startswith(("http://", "https://")) else ""
        return f'<a href="{esc(safe)}"{attrs}>{esc(text)}</a>'
    return esc(text)


def _render_structure_board(
    modules: list[dict],
    edges: list[dict],
    mod_summaries: dict,
    add_source,
    changed: dict[str, int],
) -> str:
    if not modules:
        return '<p class="muted">No code modules detected yet.</p>'

    out_edges: dict[str, list[tuple[str, int]]] = defaultdict(list)
    in_edges: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for e in edges:
        out_edges[e["from"]].append((e["to"], e["count"]))
        in_edges[e["to"]].append((e["from"], e["count"]))

    max_loc = max((m.get("loc", 1) for m in modules), default=1) or 1

    def card_html(m: dict) -> str:
        mid = m["id"]
        f_lbl = "1 file" if m["file_count"] == 1 else f'{m["file_count"]} files'
        pct = max(4, int((m.get("loc", 0) / max_loc) * 100))
        summary = mod_summaries.get(mid) or f'{f_lbl}, {m["loc"]} lines.'
        sample = m["sample_files"][0] if m["sample_files"] else ""
        fn_idx = add_source(sample, sample) if sample else 0
        cite = f' <sup class="cite">[{fn_idx}]</sup>' if fn_idx else ""
        new_chip = f' <span class="chip chip-ok">{changed[mid]} changed</span>' if changed.get(mid) else ""
        outs = out_edges.get(mid, [])
        ins = in_edges.get(mid, [])
        nbrs = sorted({t for t, _ in outs} | {f for f, _ in ins})
        dep_chips = "".join(
            f'<span class="dep-chip">{ARROW_SVG} {esc(t)} ({c})</span>'
            for t, c in outs[:4]
        )
        dep_row = f'<div class="dep-row">{dep_chips}</div>' if dep_chips else ""
        return (
            f'<article class="node card" data-node="{esc(mid)}" data-nbrs="{esc(",".join(nbrs))}" tabindex="0">'
            f'<div class="card-head"><h3>{esc(mid)}{new_chip}</h3><span class="meta-line">{f_lbl} · {m["loc"]} lines</span></div>'
            f'<div class="loc-bar"><span style="width:{pct}%"></span></div>'
            f'<p class="mod-sum">{esc(summary)}{cite}</p>'
            f"{dep_row}</article>"
        )

    visible_mods = modules[:6]
    extra_mods = modules[6:]
    hint = '<div id="node-detail" class="node-detail">Tap a module to highlight its connections.</div>'
    board = f'<div class="grid">{"".join(card_html(m) for m in visible_mods)}</div>'
    more = ""
    if extra_mods:
        more = (
            f'<details class="more"><summary>{len(extra_mods)} more modules</summary>'
            f'<div class="grid">{"".join(card_html(m) for m in extra_mods)}</div></details>'
        )
    return hint + board + more


def _render_workflow_pipeline(steps: list[dict]) -> str:
    if not steps:
        return ""
    parts = ['<div class="pipe" role="list" aria-label="Project workflow pipeline">']
    for i, st in enumerate(steps):
        if i > 0:
            parts.append(f'<span class="pipe-arr" aria-hidden="true">{ARROW_SVG}</span>')
        parts.append(
            '<div class="pipe-step" role="listitem">'
            f'<b>{esc(st["label"])}</b><span>{esc(st["detail"])}</span></div>'
        )
    parts.append("</div>")
    return "".join(parts)


def _dicts(val: object) -> list[dict]:
    return [x for x in val if isinstance(x, dict)] if isinstance(val, list) else []


def _render_flows(flows: object) -> str:
    """Step-by-step answers to "what happens when ...", each step tied to a file."""
    parts = []
    for flow in _dicts(flows):
        steps = [{"label": s.get("label", ""), "detail": s.get("file", "")} for s in _dicts(flow.get("steps"))]
        parts.append(f'<h3>{esc(flow.get("title", "Flow"))}</h3>{_render_workflow_pipeline(steps)}')
    return "".join(parts)


def _render_recent_work(items: object) -> str:
    rows = [
        f'<li><b>{esc(w.get("what", ""))}</b> {esc(w.get("why", ""))} '
        f'<span class="meta-line">{esc(", ".join(str(f) for f in w.get("files") or []))}</span></li>'
        for w in _dicts(items)
    ]
    return f'<h3>Recent work</h3><ul class="plain">{"".join(rows)}</ul>' if rows else ""


def _render_health(nar: dict) -> str:
    checked = nar.get("health_checked")
    if not checked:
        return '<h3>Health</h3><p class="muted">Health check not run yet.</p>'
    items = _dicts(nar.get("health"))
    closed = [h for h in items if h.get("status") in {"resolved", "rejected"}]
    cls = {"high": "chip-bad", "medium": "chip-warn"}
    rows = [
        f'<li><span class="chip {cls.get(str(h.get("severity")), "chip-mut")}">{esc(h.get("severity", "low"))}</span> '
        f'<b>{esc(h.get("title", ""))}</b> <code>{esc(h.get("file", ""))}</code> {esc(h.get("problem", ""))} '
        f'<b>Fix:</b> {esc(h.get("fix", ""))}</li>'
        for h in items if h not in closed
    ]
    body = f'<ul class="plain">{"".join(rows)}</ul>' if rows else '<p><span class="chip chip-ok">Clear</span> No problems found.</p>'
    drawer = _obsolete_drawer(
        [{"label": h.get("title", ""), "reason": h.get("reason") or h["status"], "date": h.get("date", "")} for h in closed],
        "Resolved health items",
    )
    return f'<h3>Health <span class="obs-meta">{esc(checked)}</span></h3>{body}{drawer}'


def _render_hotspots(hotspots: list[dict]) -> str:
    items = hotspots[:8]
    if not items:
        return '<p class="muted">No high-churn or large-file hotspots detected.</p>'
    max_score = max((h["score"] for h in items), default=1) or 1
    rows = ['<p class="muted">Bar = attention score: recent changes, fixes and size.</p><div class="hot-list">']
    for h in items:
        pct = max(5, int((h["score"] / max_score) * 100))
        bar_cls = "hot-bad" if h["loc"] > 800 or h["fixes"] >= 3 else ("hot-warn" if h["loc"] > 400 or h["churn"] >= 5 else "hot-ok")
        copies = int(h.get("copies", 1))
        copy_badge = f' <span class="chip chip-mut">x{copies} copies</span>' if copies > 1 else ""
        units = [f'{h["loc"]} lines', f'{h["churn"]} {"change" if h["churn"] == 1 else "changes"}']
        if h["fixes"]:
            units.append(f'{h["fixes"]} {"fix" if h["fixes"] == 1 else "fixes"}')
        rows.append(
            '<div class="hot-row">'
            f'<div class="hot-meta"><code title="{esc(h["path"])}">{esc(_short_tail(h["path"]))}</code>{copy_badge}'
            f'<span class="meta-line">{esc(", ".join(units))}</span></div>'
            f'<div class="loc-bar"><span class="{bar_cls}" style="width:{pct}%"></span></div>'
            "</div>"
        )
    rows.append("</div>")
    return "".join(rows)


def _render_before_after_boxes(imp: dict) -> str:
    before = imp.get("before")
    after = imp.get("after")
    if not before and not after:
        return ""
    b_items = before if isinstance(before, list) else ([str(before)] if before else [])
    b_html = "".join(f'<span class="ba-box ba-before">{esc(x)}</span>' for x in b_items[:6])
    if isinstance(after, dict):
        mod_lbl = esc(after.get("module") or "Deep module")
        ints = after.get("internals") if isinstance(after.get("internals"), list) else []
        int_html = "".join(f'<span class="ba-int">{esc(x)}</span>' for x in ints[:6])
        a_html = f'<div class="ba-deep"><b>{mod_lbl}</b><div class="ba-ints">{int_html}</div></div>'
    elif isinstance(after, list):
        a_html = "".join(f'<span class="ba-box ba-after">{esc(x)}</span>' for x in after[:6])
    else:
        a_html = f'<span class="ba-box ba-after">{esc(after)}</span>'
    return (
        '<div class="ba-grid">'
        f'<div class="ba-col"><div class="ba-lbl">Before</div><div class="ba-boxes">{b_html}</div></div>'
        f'<div class="ba-col"><div class="ba-lbl">After</div>{a_html}</div>'
        "</div>"
    )


def _render_lesson_li(text: str) -> str:
    m = re.match(r"^([^:]{3,60}):\s+(.+)$", text)
    if m and len(m.group(2)) > 65:
        lead, rest = esc(m.group(1)), esc(m.group(2))
        return f'<li><details class="les-item"><summary><b>{lead}</b></summary><p>{rest}</p></details></li>'
    return f"<li><span>{esc(text)}</span></li>"


def render_html(state: dict, repo_rel: str = "") -> str:
    scan = state["scan"]
    nar = state.get("narrative") if isinstance(state.get("narrative"), dict) else {}
    archived = list(state.get("archived") or [])
    raw_agent_arch = nar.get("agent_archived")
    agent_archived = [a for a in raw_agent_arch if isinstance(a, dict)] if isinstance(raw_agent_arch, list) else []
    all_archived = archived + agent_archived
    delta = state.get("delta") or {}

    # R8: index agent-archived items so they leave active lists
    arch_keys: dict[str, set[str]] = defaultdict(set)
    for a in agent_archived:
        knd = str(a.get("kind", "")).lower()
        for fld in ("key", "label"):
            v = str(a.get(fld) or "").strip().lower()
            if v:
                arch_keys[knd].add(v)

    sources: list[tuple[str, str]] = []

    def add_source(label: str, href: str | None = None) -> int:
        key = (label, href or "")
        for idx, s in enumerate(sources, 1):
            if s == key:
                return idx
        sources.append(key)
        return len(sources)

    def by_kind(*kinds: str) -> list[dict]:
        return [a for a in all_archived if a.get("kind") in kinds]

    vision = scan["vision"]
    v_file = vision["status"] == "approved"
    v_page_date = "" if v_file else page_vision_date(state)
    v_ok = v_file or bool(v_page_date)
    open_cnt = len(scan["active_context"]["open_tasks"])
    done_recent = state.get("done_since_last") or []
    flagged_hot = int(scan.get("flagged_hotspots", 0))
    art_cnt = len(scan["docs"]["research"]) + len(scan["docs"]["artifacts"]) + len(scan["docs"]["adrs"])

    stat_tiles = [
        f'<div class="stat"><b class="chip-ok">{len(scan["modules"])}</b><span>Modules</span></div>',
        f'<div class="stat"><b class="chip-ok">{scan["code_files"]}</b><span>Code files</span></div>',
        f'<div class="stat"><b class="{"chip-ok" if v_ok else "chip-warn"}">{"Approved" if v_ok else "Draft"}</b><span>Vision</span></div>',
        f'<div class="stat"><b class="{"chip-warn" if open_cnt else "chip-ok"}">{open_cnt}</b><span>Open tasks</span></div>',
        f'<div class="stat"><b class="{"chip-bad" if flagged_hot >= 3 else ("chip-warn" if flagged_hot else "chip-ok")}">{flagged_hot}</b><span>Flagged hotspots</span></div>',
        f'<div class="stat"><b class="chip-ok">{art_cnt}</b><span>Docs &amp; reports</span></div>',
    ]
    stats_html = "".join(stat_tiles)

    delta_html = ""
    if not delta.get("is_first_run", True):
        prev_sha = esc(delta.get("prev_sha") or "prev")
        head_sha = esc(delta.get("head_sha") or "HEAD")
        bits = [
            f'Updated from <code>{prev_sha}</code> to <code>{head_sha}</code>',
            f'{delta.get("done_since_last", 0)} done since last run',
            f'{len(delta.get("added_modules", []))} added / {len(delta.get("removed_modules", []))} removed modules',
            f'{delta.get("archived_total", 0)} archived',
        ]
        delta_html = f'<div class="delta-bar">{" · ".join(bits)}</div>'

    # 2. Structure (R3 + R11: unified interactive board, no duplicate cards)
    mod_summaries = nar.get("module_summaries") if isinstance(nar.get("module_summaries"), dict) else {}
    structure_html = (
        _render_structure_board(scan["modules"], scan["edges"], mod_summaries, add_source, scan.get("changed_modules") or {})
        + _render_flows(nar.get("flows"))
        + _obsolete_drawer(by_kind("module"), "Removed modules")
    )

    # 3. Workflow & Skills (R5 + R6: compact rows, no silent cap)
    skills = scan["skills"]
    def skill_row(sk: dict) -> str:
        fn_idx = add_source(sk["path"], sk["path"])
        desc = esc(sk["description"] or "Project skill.")
        return f'<li><b>{_render_link(sk["path"], sk["name"], repo_rel)}</b> <sup class="cite">[{fn_idx}]</sup> <span class="sk-desc">{desc}</span></li>'

    skill_matches = _dicts(nar.get("skill_matches"))
    if skill_matches:
        kind_cls = {"repo": "chip-ok", "global": "chip-mut", "gap": "chip-warn"}
        m_rows = []
        for sm in skill_matches:
            knd = str(sm.get("kind") or "global").lower()
            chip = f'<span class="chip {kind_cls.get(knd, "chip-mut")}">{esc(knd)}</span>'
            use_when = esc(sm.get("use_when") or "")
            m_rows.append(f'<li><b>{esc(sm.get("name", ""))}</b> {chip} <span class="sk-desc">{use_when}</span></li>')
        matched_block = f'<h3>Skills for this project ({len(skill_matches)})</h3><ul class="sk-list">{"".join(m_rows)}</ul>'
        if skills:
            all_sk = "".join(skill_row(s) for s in skills)
            repo_sk_block = f'<details class="more"><summary>All repo skills ({len(skills)})</summary><ul class="sk-list">{all_sk}</ul></details>'
        else:
            repo_sk_block = ""
        skills_block = matched_block + repo_sk_block
    elif skills:
        vis_sk = "".join(skill_row(s) for s in skills[:8])
        more_sk = ""
        if len(skills) > 8:
            rest_sk = "".join(skill_row(s) for s in skills[8:])
            more_sk = f'<details class="more"><summary>{len(skills) - 8} more skills</summary><ul class="sk-list">{rest_sk}</ul></details>'
        skills_block = f'<h3>Skills ({len(skills)})</h3><ul class="sk-list">{vis_sk}</ul>{more_sk}'
    else:
        skills_block = '<p class="muted">No local SKILL.md files found in this repository.</p>'

    workflow_html = (
        _render_workflow_pipeline(scan["workflow"])
        + skills_block
        + _obsolete_drawer(by_kind("skill"), "Removed skills")
    )

    # 3b. Words to use (#words)
    raw_vocab = _dicts(nar.get("vocabulary"))
    active_vocab = [
        v for v in raw_vocab
        if str(v.get("term") or "").strip().lower() not in arch_keys["word"]
        and str(v.get("id") or "").strip().lower() not in arch_keys["word"]
    ]

    def word_row_html(v: dict) -> str:
        term = esc(v.get("term", ""))
        meaning = esc(v.get("meaning", ""))
        say = str(v.get("say") or "").strip()
        watch = str(v.get("watch") or "").strip()
        where = str(v.get("where") or "").strip()
        src = str(v.get("source") or "").strip()
        safe_src = safe_href(src)
        cite = ""
        if safe_src:
            fn_idx = add_source(safe_src, safe_src)
            cite = f' <sup class="cite">[{fn_idx}]</sup>'
        say_html = f'<span class="word-lbl">Say this</span><code class="say-line">{esc(say)}</code>' if say else ""
        watch_html = f'<div class="word-meta"><b>Watch out:</b> {esc(watch)}</div>' if watch else ""
        where_html = f'<div class="word-meta"><b>Where:</b> <code>{esc(where)}</code></div>' if where else ""
        return f'<li class="word-row"><div class="word-term">{term}{cite}</div><div class="word-mean">{meaning}</div>{say_html}{watch_html}{where_html}</li>'

    def render_grouped_words(items: list[dict]) -> str:
        groups: dict[str, list[dict]] = defaultdict(list)
        order: list[str] = []
        for it in items:
            g = str(it.get("group") or "Domain").strip() or "Domain"
            if g not in groups:
                order.append(g)
            groups[g].append(it)
        blocks = []
        for g in order:
            rows = "".join(word_row_html(it) for it in groups[g])
            blocks.append(f'<h3>{esc(g)}</h3><ul class="word-list">{rows}</ul>')
        return "".join(blocks)

    if active_vocab:
        vis_words = render_grouped_words(active_vocab[:8])
        more_words = ""
        if len(active_vocab) > 8:
            rest_words = render_grouped_words(active_vocab[8:])
            more_words = f'<details class="more"><summary>{len(active_vocab) - 8} more words</summary>{rest_words}</details>'
        vocab_block = vis_words + more_words
    else:
        vocab_block = '<p class="muted">No field words recorded yet. Run /research or refresh /masterplan.</p>'

    pterms = _dicts(scan.get("project_terms"))
    if pterms:
        add_source("CONTEXT.md", "CONTEXT.md")
        pt_rows = []
        for pt in pterms:
            avoid = f' <span class="word-meta">Avoid: {esc(pt["avoid"])}</span>' if pt.get("avoid") else ""
            pt_rows.append(f'<li><b>{esc(pt.get("term", ""))}:</b> {esc(pt.get("definition", ""))}{avoid}</li>')
        project_words_drawer = (
            f'<details class="more"><summary>Project words ({len(pterms)})</summary>'
            f'<ul class="plain">{"".join(pt_rows)}</ul></details>'
        )
    else:
        project_words_drawer = ""

    words_html = vocab_block + project_words_drawer + _obsolete_drawer(by_kind("word"), "Archived words")

    # 4. Progress & Lessons (R5 + R8 + R11)
    ac = scan["active_context"]
    if not ac["exists"]:
        ac_html = '<p class="muted">No <code>activeContext.md</code> found in this repository.</p>'
    else:
        add_source("activeContext.md", "activeContext.md")
        total_t = len(ac["open_tasks"]) + len(ac["done_tasks"])
        pct = int((len(ac["done_tasks"]) / total_t) * 100) if total_t else 0
        bar = (
            f'<div class="prog-wrap"><div class="prog-bar"><span style="width:{pct}%"></span></div>'
            f'<span class="meta-line">{len(ac["done_tasks"])}/{total_t} checked ({pct}%)</span></div>'
        )
        open_li = "".join(f'<li><span class="chip chip-warn">Open</span> {esc(t["label"])}</li>' for t in ac["open_tasks"])
        done_recent_html = ""
        if done_recent:
            dr_li = "".join(f'<li><span class="chip chip-ok">Done</span> {esc(t["label"])}</li>' for t in done_recent)
            done_recent_html = f'<div class="recent-done"><h3>Done since last run</h3><ul class="plain">{dr_li}</ul></div>'
        ac_html = (
            bar
            + (f'<ul class="plain">{open_li}</ul>' if open_li else '<p class="muted">No open tasks in activeContext.md.</p>')
            + done_recent_html
        )

    git = scan["git"]
    if not git["has_commits"]:
        commits_html = '<p class="muted">No git commits recorded yet.</p>'
    else:
        c_rows = [f'<li><code>{esc(c["sha"])}</code> {esc(c["date"])} · {esc(c["subject"])}</li>' for c in git["recent_commits"][:6]]
        commits_html = f'<h3>Recent commits</h3><ul class="plain">{"".join(c_rows)}</ul>'

    les = scan["lessons"]
    if not les["exists"]:
        les_html = '<p class="muted">No <code>lessons.md</code> found in this repository.</p>'
    else:
        add_source("lessons.md", "lessons.md")
        active_lessons = [
            it for it in les["items"]
            if it["key"].lower() not in arch_keys["lesson"] and it["text"].lower() not in arch_keys["lesson"]
        ]
        if active_lessons:
            vis_l = "".join(_render_lesson_li(it["text"]) for it in active_lessons[:5])
            more_l = ""
            if len(active_lessons) > 5:
                rest_l = "".join(_render_lesson_li(it["text"]) for it in active_lessons[5:])
                more_l = f'<details class="more"><summary>{len(active_lessons) - 5} more lessons</summary><ul class="plain">{rest_l}</ul></details>'
            les_html = f'<h3>Active lessons ({len(active_lessons)})</h3><ul class="plain">{vis_l}</ul>{more_l}'
        else:
            les_html = '<p class="muted">No active lessons recorded.</p>'

    progress_html = (
        ac_html
        + _render_recent_work(nar.get("recent_work"))
        + commits_html
        + les_html
        + _obsolete_drawer(by_kind("task", "lesson"), "Archived tasks & lessons")
    )

    # 5. Research & Artifacts (R8: exclude agent-archived research/artifacts)
    doc_rows = []
    all_docs = scan["docs"]["research"] + scan["docs"]["adrs"] + scan["docs"]["artifacts"]
    for d in all_docs:
        if d["path"].lower() in arch_keys["research"] or d["path"].lower() in arch_keys["artifact"]:
            continue
        if d["title"].lower() in arch_keys["research"] or d["title"].lower() in arch_keys["artifact"]:
            continue
        fn_idx = add_source(d["path"], d["path"])
        doc_rows.append(
            f'<tr><td><span class="chip chip-ok">{esc(d["kind"])}</span></td>'
            f'<td>{_render_link(d["path"], d["title"], repo_rel)} <sup class="cite">[{fn_idx}]</sup></td>'
            f'<td><code>{esc(d["path"])}</code></td></tr>'
        )
    raw_notes = nar.get("research_notes")
    for note in (raw_notes if isinstance(raw_notes, list) else []):
        if not isinstance(note, dict):
            continue
        title = str(note.get("title") or "Reference")
        if title.lower() in arch_keys["research"]:
            continue
        safe = safe_href(note.get("url"))
        fn_idx = add_source(title if safe else (note.get("url") or title), safe)
        doc_rows.append(
            f'<tr><td><span class="chip chip-ok">ref</span></td>'
            f'<td>{_render_link(note.get("url"), title, repo_rel)} <sup class="cite">[{fn_idx}]</sup></td>'
            f'<td>{esc(note.get("takeaway", ""))}</td></tr>'
        )

    if doc_rows:
        vis_rows = "".join(doc_rows[:6])
        tbl = (
            '<div class="tbl"><table><thead><tr><th>Type</th><th>Title</th><th>Path / Note</th></tr></thead>'
            f'<tbody>{vis_rows}</tbody></table></div>'
        )
        more_docs = ""
        if len(doc_rows) > 6:
            rest_rows = "".join(doc_rows[6:])
            more_docs = (
                f'<details class="more"><summary>{len(doc_rows) - 6} more docs &amp; reports</summary>'
                f'<div class="tbl"><table><tbody>{rest_rows}</tbody></table></div></details>'
            )
        research_html = tbl + more_docs
    else:
        research_html = '<p class="muted">No research briefs, reports, or references recorded yet.</p>'
    research_html += _obsolete_drawer(by_kind("research", "artifact"), "Archived research & artifacts")

    # 6. Vision (R11: Direction & priorities at top of Vision)
    if v_file:
        fn_idx = add_source(vision["source_file"], vision["source_file"])
        badge = f'<span class="chip chip-ok">Approved</span> <span class="meta-line">{esc(vision["source_file"])}'
        if vision.get("approved_date"):
            badge += f' · {esc(vision["approved_date"])}'
        badge += f' <sup class="cite">[{fn_idx}]</sup></span>'
        v_data = vision
    else:
        if v_page_date:
            badge = f'<span class="chip chip-ok">Approved by you</span> <span class="meta-line">{esc(v_page_date)}</span>'
        else:
            badge = '<span class="chip chip-warn">Draft (unapproved)</span> <span class="meta-line">The next <code>/masterplan</code> run will go through it with you.</span>'
        v_data = nar.get("vision_draft") if isinstance(nar.get("vision_draft"), dict) else {}

    vision_parts = [f'<div class="vision-head">{badge}</div>']
    user_answers = [ua for ua in (state.get("user_answers") or []) if isinstance(ua, dict)]
    if user_answers:
        ua_rows = []
        for ua in user_answers:
            is_conf = ua.get("status") == "confirmed"
            chip = '<span class="chip chip-ok">Confirmed</span>' if is_conf else '<span class="chip chip-warn">Guess</span>'
            q = esc(ua.get("question") or ua.get("topic") or "Direction")
            a = esc(ua.get("answer") or "")
            dt = esc(ua.get("date") or "")
            meta = f' <span class="obs-meta">{dt}</span>' if dt else ""
            ua_rows.append(f'<li>{chip} <b>{q}</b> {a}{meta}</li>')
        vision_parts.append(f'<div class="dir-box"><h3>Direction &amp; priorities</h3><ul class="plain">{"".join(ua_rows)}</ul></div>')
    elif not v_ok:
        vision_parts.append('<p class="muted"><span class="chip chip-warn">Guess</span> No user answers saved yet; draft items below are guesses from the repo.</p>')

    v_identity = esc(v_data.get("identity") or f"{scan['project_name']} has no approved vision yet.")
    vision_parts.append(f'<p class="lead">{v_identity}</p>')
    v_princ = "".join(f'<li>{esc(p)}</li>' for p in (v_data.get("principles") or []))
    v_ng = "".join(f'<li>{esc(n)}</li>' for n in (v_data.get("non_goals") or []))
    v_acc = "".join(f'<li>{esc(a)}</li>' for a in (v_data.get("accept_when") or []))
    v_res = "".join(f'<li>{esc(r)}</li>' for r in (v_data.get("resist_when") or []))
    if v_princ:
        vision_parts.append(f'<h3>Principles</h3><ul>{v_princ}</ul>')
    if v_ng:
        vision_parts.append(f'<h3>Non-goals</h3><ul>{v_ng}</ul>')
    if v_acc or v_res:
        vision_parts.append(
            '<div class="two-col">'
            f'<div class="card"><h3>Accept when</h3><ul>{v_acc or "<li>Not decided yet.</li>"}</ul></div>'
            f'<div class="card"><h3>Resist when</h3><ul>{v_res or "<li>Not decided yet.</li>"}</ul></div>'
            '</div>'
        )
    vision_parts.append(_obsolete_drawer(by_kind("vision"), "Earlier visions"))
    vision_html = "".join(vision_parts)

    # 7. Codebase Improvements (R4 + R8 + R10 + R12)
    imp_cards = []
    imp_archived = list(by_kind("improvement"))
    raw_imps = nar.get("improvements")
    for imp in sorted(_dicts(raw_imps), key=lambda i: not i.get("first")):
        imp_id = str(imp.get("id") or "").lower()
        imp_title = str(imp.get("title") or "Deepening candidate")
        if imp_id in arch_keys["improvement"] or imp_title.lower() in arch_keys["improvement"]:
            continue
        if imp.get("status") in {"resolved", "rejected"}:
            imp_archived.append({
                "kind": "improvement",
                "label": imp_title,
                "reason": imp.get("reason") or imp.get("status"),
                "date": imp.get("date", ""),
            })
            continue
        strength = str(imp.get("strength", "Worth exploring"))
        s_cls = "chip-ok" if strength == "Strong" else ("chip-warn" if strength == "Worth exploring" else "chip-mut")
        enf = str(imp.get("enforcement", "test"))
        flist = imp.get("files") if isinstance(imp.get("files"), list) else []
        files_str = ", ".join(str(f) for f in flist)
        for f in flist[:2]:
            add_source(str(f), str(f))
        imp_cards.append(
            '<article class="card">'
            f'<div class="card-head"><h3>{esc(imp_title)}</h3>'
            + ('<span class="chip chip-ok">Do first</span>' if imp.get("first") else "")
            + f'<span class="chip {s_cls}">{esc(strength)}</span></div>'
            f'<div class="meta-line"><code>{esc(files_str)}</code></div>'
            + _render_before_after_boxes(imp)
            + f'<p><b>Problem:</b> {esc(imp.get("problem", ""))}</p>'
            f'<p><b>Solution:</b> {esc(imp.get("solution", ""))}</p>'
            f'<p class="meta-line"><span class="chip chip-ok">{esc(enf)}</span> {esc(imp.get("enforcement_detail", ""))}</p>'
            "</article>"
        )
    imp_block = (
        f'<div class="grid">{"".join(imp_cards)}</div>'
        if imp_cards
        else '<p class="muted">No improvement candidates recorded yet.</p>'
    )
    improvements_html = (
        _render_health(nar)
        + _render_hotspots(scan["hotspots"])
        + imp_block
        + _obsolete_drawer(imp_archived, "Resolved or rejected improvements")
    )

    # 8. Sources (R11: collapsed drawer)
    if sources:
        src_li = "".join(f'<li>{_render_link(href, label, repo_rel)}</li>' for label, href in sources)
        sources_html = f'<details class="more"><summary>Sources ({len(sources)})</summary><ol class="sources">{src_li}</ol></details>'
    else:
        sources_html = '<p class="muted">No external or file citations recorded.</p>'

    template = (ASSETS_DIR / "template.html").read_text(encoding="utf-8")
    run_label = f"Run {state.get('run_count', 1)} · {scan['git'].get('head_sha') or 'no-git'} · {scan['scanned_at'][:10]}"
    replacements = {
        "{{TITLE}}": esc(f"Masterplan: {scan['project_name']}"),
        "{{PROJECT_NAME}}": esc(scan["project_name"]),
        "{{RUN_META}}": esc(run_label),
        "{{PROJECT_SUMMARY}}": esc(nar.get("project_summary") or ""),
        "{{STATS}}": stats_html,
        "{{DELTA}}": delta_html,
        "{{STRUCTURE}}": structure_html,
        "{{WORKFLOW}}": workflow_html,
        "{{WORDS}}": words_html,
        "{{PROGRESS}}": progress_html,
        "{{RESEARCH}}": research_html,
        "{{VISION}}": vision_html,
        "{{IMPROVEMENTS}}": improvements_html,
        "{{SOURCES}}": sources_html,
    }
    # R9: single-pass regex substitution so literal {{TOKENS}} in narrative never expand
    return re.sub(r"\{\{[A-Z_]+\}\}", lambda m: replacements.get(m.group(0), m.group(0)), template)
