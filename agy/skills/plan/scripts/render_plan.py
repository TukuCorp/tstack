#!/usr/bin/env python3
"""Render a /plan Markdown plan into one self-contained, read-only HTML page.

The page embeds the Markdown verbatim in <script type="text/markdown" id="plan-source">
so any executor can still read the plan as plain text; the rest is a visual view of it:
stat tiles, a phase dependency graph, a files-by-phase grid, test-level badges,
collapsible phase cards and Mermaid diagrams. Standard library only.

Usage: python -X utf8 render_plan.py PLAN.md [-o OUT.html]
Exit 1 when unfilled {{placeholders}} remain (the page is still written for preview).
"""
import argparse
import html
import re
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
MERMAID_CDN = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"
LEVELS = ("e2e", "integration", "golden", "unit")
TAG_RE = re.compile(r"^\*\*((ASM|CON|DEC|RISK|ALT|TEST|MANUAL|OBS)-[\w-]+):\*\*\s*")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)\s*([\w+-]*)")
TASK_RE = re.compile(r"^\[([ xX])\]\s+(.*)$")
PHASE_HEAD_RE = re.compile(r"^(PHASE-\d+)\s*[-–—:]\s*(.*)$")
FILE_RE = re.compile(r"^\s*[-*]\s+`([^`]+)`\s*\((create|modify|delete|rename|move)\b", re.M)
PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]*\}\}")


def esc(s):
    return html.escape(s, quote=True)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "section"


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def level_label(level):
    return {"e2e": "E2E", "none": "no tests"}.get(level, level)


# ---------- inline + block Markdown (the subset the plan template uses) ----------

def _link(m):
    label, href = m.group(1), m.group(2)
    if re.match(r"(?i)\s*(javascript|data|vbscript):", html.unescape(href)):
        return label
    return f'<a href="{href}">{label}</a>'


def inline(text):
    out = []
    for part in re.split(r"(`[^`]+`)", text):
        if len(part) > 1 and part[0] == part[-1] == "`":
            out.append(f"<code>{esc(part[1:-1])}</code>")
            continue
        s = esc(part)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
        out.append(s)
    return "".join(out).replace("<strong>BINDING DEFAULT:</strong>", '<strong class="binding">BINDING DEFAULT:</strong>')


def split_row(line):
    cells, cur, in_code = [], "", False
    s = line.strip().strip("|") if line.strip().endswith("|") else line.strip().lstrip("|")
    for ch in s:
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return cells + [cur.strip()]


def is_table_sep(line):
    return bool(re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", line))


class Ctx:
    """Render state: checkbox ids for items without a TASK id, and whether Mermaid is used."""
    def __init__(self):
        self.mermaid = False
        self.prefix = "item"
        self.n = 0

    def next_id(self):
        self.n += 1
        return f"{self.prefix}-{self.n}"


def parse_list(lines, i):
    root, last = [], None
    stack = [(-1, root)]
    while i < len(lines):
        m = LIST_RE.match(lines[i])
        if m:
            ind = len(m.group(1).expandtabs(4))
            node = {"ordered": m.group(2)[0].isdigit(), "text": m.group(3), "children": []}
            while stack[-1][0] >= ind:
                stack.pop()
            stack[-1][1].append(node)
            stack.append((ind, node["children"]))
            last = node
        elif last and lines[i].strip() and lines[i][:1] in (" ", "\t"):
            last["text"] += " " + lines[i].strip()
        else:
            break
        i += 1
    return root, i


def emit_item(n, ctx):
    kids = emit_list(n["children"], ctx) if n["children"] else ""
    t = TASK_RE.match(n["text"])
    if t:
        rest = t.group(2)
        tid = re.match(r"(TASK-[\w-]+)", rest)
        tid = tid.group(1) if tid else ctx.next_id()
        checked = " checked" if t.group(1) in "xX" else ""
        return (f'<li class="task"><label><input type="checkbox" data-task="{esc(tid)}"{checked}>'
                f"<span>{inline(rest)}</span></label>{kids}</li>")
    g = TAG_RE.match(n["text"])
    if g:
        kind = g.group(2).lower()
        return (f'<li class="tag tag-{kind}"><span class="chip">{esc(g.group(1))}</span> '
                f"{inline(n['text'][g.end():])}{kids}</li>")
    return f"<li>{inline(n['text'])}{kids}</li>"


def emit_list(nodes, ctx):
    tag = "ol" if nodes[0]["ordered"] else "ul"
    cls = ' class="tasks"' if any(TASK_RE.match(n["text"]) for n in nodes) else ""
    return f"<{tag}{cls}>" + "".join(emit_item(n, ctx) for n in nodes) + f"</{tag}>"


def blocks(lines, ctx):
    out, i, para = [], 0, []

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        fence = FENCE_RE.match(line)
        if fence:
            flush()
            mark, lang, body = fence.group(1), fence.group(2).lower(), []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(mark):
                body.append(lines[i])
                i += 1
            i += 1
            code = esc("\n".join(body))
            if lang == "mermaid":
                ctx.mermaid = True
                out.append(f'<figure class="diagram"><pre class="mermaid">{code}</pre></figure>')
            else:
                out.append(f'<pre class="code"><code data-lang="{esc(lang)}">{code}</code></pre>')
            continue
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        if h:
            flush()
            lvl = min(len(h.group(1)) + 1, 6)
            out.append(f'<h{lvl} id="{slug(h.group(2))}">{inline(h.group(2))}</h{lvl}>')
        elif line.lstrip().startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            flush()
            head = split_row(line)
            rows, i = [], i + 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            th = "".join(f"<th>{inline(c)}</th>" for c in head)
            tb = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>')
            continue
        elif LIST_RE.match(line):
            flush()
            nodes, i = parse_list(lines, i)
            out.append(emit_list(nodes, ctx))
            continue
        elif re.match(r"^\s*\*\*[^*]+\*\*\s*$", line):
            flush()
            out.append(f'<h4 class="label">{esc(line.strip().strip("*"))}</h4>')
        elif re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            flush()
            out.append("<hr>")
        elif not line.strip():
            flush()
        else:
            para.append(line.strip())
        i += 1
    flush()
    return "".join(out)


# ---------- plan structure ----------

def outside_fences(text, fn):
    parts = re.split(r"(^\s*```.*?^\s*```[^\n]*$)", text, flags=re.M | re.S)
    return "".join(fn(p) if k % 2 == 0 else p for k, p in enumerate(parts))


def frontmatter(text):
    m = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    meta, key = {}, None
    for line in m.group(1).splitlines():
        kv = re.match(r'^([\w-]+):\s*"?(.*?)"?\s*$', line)
        item = re.match(r'^\s*-\s*"?(.*?)"?\s*$', line)
        if kv:
            key = kv.group(1)
            meta[key] = kv.group(2)
        elif item and key:
            meta[key] = ([] if not isinstance(meta[key], list) else meta[key]) + [item.group(1)]
    return meta, text[m.end():]


def split_on(lines, prefix):
    """Split lines at headings starting with `prefix` (outside fences) -> (intro, [(title, lines)])."""
    intro, secs, fenced = [], [], False
    for line in lines:
        if FENCE_RE.match(line):
            fenced = not fenced
        if not fenced and line.startswith(prefix):
            secs.append((line[len(prefix):].strip(), []))
        elif secs:
            secs[-1][1].append(line)
        else:
            intro.append(line)
    return intro, secs


def label_block(text, label):
    m = re.search(rf"^\*\*{label}\*\*\s*\n(.*?)(?=^\*\*[^*\n]+\*\*\s*$|\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def read_phases(sections):
    sec = dict(sections)
    summary = {}
    for line in sec.get("Phase Summary", []):
        cells = split_row(line) if line.lstrip().startswith("|") else []
        if cells and re.match(r"^PHASE-\d+$", cells[0]):
            summary[cells[0]] = {"goal": cells[1] if len(cells) > 1 else "",
                                 "deps": re.findall(r"PHASE-\d+", cells[2] if len(cells) > 2 else "")}
    _, heads = split_on(sec.get("Detailed Phases", []), "### ")
    phases = []
    for title, lines in heads:
        m = PHASE_HEAD_RE.match(title)
        if not m:  # only template phases (### PHASE-NN - Name) feed the visuals
            continue
        pid, name = m.group(1), m.group(2)
        text = "\n".join(lines)
        lvl = re.search(r"\*\*Level:\*\*\s*\{*([A-Za-z0-9-]+)", text)
        lvl = lvl.group(1).lower() if lvl else "none"
        deps = set(summary.get(pid, {}).get("deps", [])) | set(re.findall(r"PHASE-\d+", label_block(text, "Dependencies")))
        deps.discard(pid)
        phases.append({
            "id": pid, "name": name or summary.get(pid, {}).get("goal", ""), "title": title, "lines": lines,
            "level": lvl if lvl in LEVELS else "none", "deps": sorted(deps),
            "tasks": re.findall(r"^\s*[-*]\s+\[[ xX]\]\s+(TASK-[\w-]+)", text, re.M),
            "files": [(p, a) for p, a in FILE_RE.findall(label_block(text, "File Changes")) if "{{" not in p],
        })
    return phases


def phase_graph(phases):
    by = {p["id"]: p for p in phases}
    depth = {}

    def d(pid, seen=()):
        if pid not in depth:
            ds = [d(x, seen + (pid,)) for x in by[pid]["deps"] if x in by and x not in seen]
            depth[pid] = 1 + max(ds) if ds else 0
        return depth[pid]

    for p in phases:
        d(p["id"])
    rows = {}
    for p in phases:
        rows.setdefault(depth[p["id"]], []).append(p)
    W, H, GX, GY, PAD = 208, 78, 20, 44, 14
    width = max(len(r) for r in rows.values()) * (W + GX) - GX + 2 * PAD
    height = len(rows) * (H + GY) - GY + 2 * PAD
    pos = {}
    for r, ps in rows.items():
        x0 = (width - (len(ps) * (W + GX) - GX)) / 2
        for k, p in enumerate(ps):
            pos[p["id"]] = (x0 + k * (W + GX), PAD + r * (H + GY))
    edges, nodes = [], []
    for p in phases:
        x2, y2 = pos[p["id"]]
        for dep in p["deps"]:
            if dep in pos:
                x1, y1 = pos[dep]
                a, b, c = x1 + W / 2, y1 + H, x2 + W / 2
                edges.append(f'<path class="edge" data-to="{p["id"]}" d="M{a:.0f} {b:.0f} C{a:.0f} {b + GY / 2:.0f} '
                             f'{c:.0f} {y2 - GY / 2:.0f} {c:.0f} {y2 - 3:.0f}" marker-end="url(#arrow)"/>')
        words, l1, l2 = re.sub(r"[`*]", "", p["name"]).split(), "", ""  # SVG text is plain
        for w in words:
            if not l1 or (len(l1) + len(w) < 27 and not l2):
                l1 = f"{l1} {w}".strip()
            else:
                l2 = f"{l2} {w}".strip()
        l1, l2 = (s if len(s) <= 27 else s[:26] + "…" for s in (l1, l2))
        meta = f'{plural(len(p["tasks"]), "task")} · {plural(len({f for f, _ in p["files"]}), "file")}'
        nodes.append(
            f'<a href="#{slug(p["id"])}"><g class="node" data-level="{p["level"]}" transform="translate({x2:.0f} {y2:.0f})">'
            f'<title>{esc(p["title"])}</title><rect width="{W}" height="{H}" rx="10"/><rect class="stripe" width="6" height="{H}" rx="3"/>'
            f'<text class="nid" x="16" y="19">{esc(p["id"])} · {level_label(p["level"])}</text>'
            f'<text class="nname" x="16" y="39">{esc(l1)}</text><text class="nname" x="16" y="55">{esc(l2)}</text>'
            f'<text class="nmeta" x="16" y="71">{meta}</text></g></a>')
    return (f'<svg class="graph" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" role="img" '
            f'aria-label="Phase dependency graph"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z"/></marker></defs>'
            + "".join(edges) + "".join(nodes) + "</svg>")


def files_grid(phases):
    order, grid = [], {}
    for p in phases:
        for f, a in p["files"]:
            if f not in grid:
                order.append(f)
                grid[f] = {}
            grid[f][p["id"]] = a
    if not order:
        return '<p class="muted">No file changes listed.</p>'
    sym = {"create": "+", "modify": "~", "delete": "−", "rename": "→", "move": "→"}
    th = "".join(f'<th title="{esc(p["id"])}"><a href="#{slug(p["id"])}">P{int(p["id"].split("-")[1])}</a></th>' for p in phases)
    rows = []
    for f in order:
        cells = "".join(
            f'<td class="act act-{grid[f][p["id"]]}" title="{grid[f][p["id"]]}">{sym[grid[f][p["id"]]]}</td>'
            if p["id"] in grid[f] else "<td></td>" for p in phases)
        path = esc(f).replace("/", "/<wbr>")
        rows.append(f'<tr data-path="{esc(f.lower())}"><td class="path"><code>{path}</code></td>{cells}</tr>')
    return ('<input type="search" class="filter" placeholder="Filter files" aria-label="Filter files" data-file-filter>'
            f'<div class="table-wrap"><table class="files"><thead><tr><th>File</th>{th}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            '<p class="legend"><span class="act-create">+ create</span> <span class="act-modify">~ modify</span> '
            '<span class="act-delete">− delete</span></p>')


def tiles(phases, body):
    files = {f: a for p in phases for f, a in p["files"]}
    creates = sum(1 for a in files.values() if a == "create")
    count = lambda pat: len(re.findall(pat, body, re.M))
    data = [
        ("phases", len(phases), "Phases", f'{sum(1 for p in phases if not p["deps"])} can start now'),
        ("tasks", sum(len(p["tasks"]) for p in phases), "Tasks", '<span data-done>0</span> done here'),
        ("files", len(files), "Files", f"{creates} new · {len(files) - creates} changed"),
        ("assumptions", count(r"^\s*[-*]\s+\*\*ASM-"), "Assumptions", plural(count(r"BINDING DEFAULT"), "binding default")),
        ("risks", count(r"^\s*[-*]\s+\*\*RISK-"), "Risks", plural(count(r"^\s*[-*]\s+\*\*ALT-"), "alternative")),
        ("checks", count(r"^\s*[-*]\s+\*\*(TEST|MANUAL|OBS)-"), "Checks", "in Verification"),
    ]
    return '<div class="tiles">' + "".join(
        f'<div class="tile" data-stat="{k}"><b>{v}</b><span>{label}</span><small>{sub}</small></div>'
        for k, v, label, sub in data) + "</div>"


def render_phase(p, ctx):
    ctx.prefix, ctx.n = f'{p["id"]}-check', 0
    deps = ", ".join(f'<a href="#{slug(d)}">{d}</a>' for d in p["deps"]) or "none"
    lvl = level_label(p["level"])
    return (f'<details class="phase" id="{slug(p["id"])}" open><summary>'
            f'<span class="pid">{esc(p["id"])}</span><span class="pname">{inline(p["name"])}</span>'
            f'<span class="badge lvl-{p["level"]}">{lvl}</span>'
            f'<span class="prog" data-progress-for="{esc(p["id"])}">0/{len(p["tasks"])}</span></summary>'
            f'<p class="needs">Needs: {deps}</p><div class="phase-body">{blocks(p["lines"], ctx)}</div></details>')


def render(md):
    meta, rest = frontmatter(md)
    body = outside_fences(rest, lambda s: re.sub(r"<!--.*?-->\n?", "", s, flags=re.S))
    lines = body.splitlines()
    intro, sections = split_on(lines, "## ")
    title = meta.get("title") or next((l[2:].strip() for l in intro if l.startswith("# ")), "Plan")
    title = re.sub(r"^Plan:\s*", "", title)
    phases = read_phases(sections)
    ctx = Ctx()
    toc, out = [('overview', 'Overview')], []
    overview = (f'<section class="card overview" id="overview"><h2>Overview</h2>{tiles(phases, body)}'
                f'<div class="ov-grid"><div><h3>Phase map</h3><div class="graph-wrap">{phase_graph(phases) if phases else ""}</div>'
                '<p class="legend"><span class="lvl-e2e">E2E</span> <span class="lvl-integration">integration</span> '
                '<span class="lvl-golden">golden</span> <span class="lvl-unit">unit</span></p></div>'
                f'<div><h3>Files by phase</h3>{files_grid(phases)}</div></div></section>')
    placed = False
    for name, sec_lines in sections:
        sid = slug(name)
        toc.append((sid, name))
        if name == "Detailed Phases" and phases:
            intro, heads = split_on(sec_lines, "### ")
            by_title = {p["title"]: p for p in phases}
            inner = ('<div class="phase-tools" hidden><button data-expand>Expand all</button>'
                     '<button data-collapse>Collapse all</button></div>' + blocks(intro, ctx)
                     + "".join(render_phase(by_title[t], ctx) if t in by_title else blocks(["### " + t] + ls, ctx)
                               for t, ls in heads))
        else:
            inner = blocks(sec_lines, ctx)
        out.append(f'<section class="card" id="{sid}"><h2>{esc(name)}</h2>{inner}</section>')
        if name == "Objective" and phases:
            out.append(overview)
            placed = True
    if phases and not placed:
        out.insert(0, overview)
    if not phases:  # free-form document: no phase data to draw, so no Overview
        toc.pop(0)
    toc_html = "".join(f'<a href="#{i}">{esc(t)}</a>' for i, t in toc)
    research = meta.get("research_inputs") or []
    research = [r for r in (research if isinstance(research, list) else [research])
                if r and not re.match(r"(?i)(none|no\b|n/a)", r)]
    head_meta = " · ".join(esc(x) for x in (meta.get("date", ""), meta.get("status", ""), meta.get("plan_type", "")) if x)
    css = (ASSETS / "plan-page.css").read_text(encoding="utf-8")
    js = (ASSETS / "plan-page.js").read_text(encoding="utf-8")
    source = md.replace("</script", "<\\/script").replace("<!--", "<\\!--")
    mermaid = (f'<script type="module">{js_mermaid()}</script>' if ctx.mermaid else "")
    key = slug(f'{title}-{meta.get("date", "")}')
    return f"""<!DOCTYPE html>
<!-- Plan source: the complete Markdown plan is embedded verbatim in <script type="text/markdown" id="plan-source"> below,
     with two escapes only: "<\\/script" stands for a closing script tag and "<\\!--" for a comment opener.
     That Markdown is the source of truth; everything after it is a rendered view of the same plan. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plan: {esc(title)}</title>
<script type="text/markdown" id="plan-source">
{source}</script>
<style>
{css}</style>
</head>
<body data-plan-key="{key}">
<nav class="toc" aria-label="Contents">{toc_html}</nav>
<main>
<header class="hero">
<p class="eyebrow">Implementation plan{' · ' + head_meta if head_meta else ''}</p>
<h1>{esc(title)}</h1>
{f'<p class="request">{inline(meta["request"])}</p>' if meta.get("request") else ''}
{('<p class="research">Research: ' + ', '.join(f'<code>{esc(r)}</code>' for r in research) + '</p>') if research else ''}
<div class="actions" hidden><button data-copy>Copy Markdown</button><button data-download>Download .md</button></div>
</header>
{''.join(out)}
<footer>Rendered from the embedded Markdown. Task ticks are saved in this browser only.</footer>
</main>
<script>
{js}</script>
{mermaid}
</body>
</html>
"""


def js_mermaid():
    return (
            f'import("{MERMAID_CDN}").then(({{default:m}})=>{{'
            "m.initialize({startOnLoad:false,securityLevel:'strict',"
            "theme:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'neutral'});"
            "m.run({querySelector:'pre.mermaid'});}).catch(()=>document.body.classList.add('no-mermaid'));")


def unfilled(md):
    # Code fences and spans may hold real {{ }} (templating); Mermaid fences never do, so they are checked.
    kept, fence = [], None
    for line in md.splitlines():
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = (m.group(1), m.group(2).lower())
        elif fence and line.strip().startswith(fence[0]):
            fence = None
        elif fence is None:
            kept.append(re.sub(r"`[^`\n]*`", "", line))
        elif fence[1] == "mermaid":
            kept.append(line)
    return PLACEHOLDER_RE.findall("\n".join(kept))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan", type=Path, help="Markdown plan to render")
    ap.add_argument("-o", "--out", type=Path, help="output .html (default: next to the plan)")
    a = ap.parse_args(argv)
    md = a.plan.read_text(encoding="utf-8").replace("\r\n", "\n")
    out = a.out or a.plan.with_suffix(".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(md), encoding="utf-8", newline="\n")
    left = unfilled(md)
    if left:
        print(f"{len(left)} unfilled placeholder(s), e.g. {', '.join(left[:3])}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
