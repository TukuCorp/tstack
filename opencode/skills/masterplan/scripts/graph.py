"""File-level import graph and the questions /masterplan answers from it."""
from __future__ import annotations

import ast
import posixpath
import re
from collections import Counter, defaultdict, deque
from typing import Callable

JS_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte")
JS_IMPORT_RE = re.compile(
    r"""(?:\bfrom\s*|\bimport\s*\(\s*|\brequire\s*\(\s*|^\s*import\s+)['"]([^'"\n]+)['"]""", re.M
)
Reader = Callable[[str], "str | None"]


def _py_targets(src: str, text: str, files: set[str]) -> set[str]:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    here = posixpath.dirname(src)
    out: set[str] = set()

    def add(base: str, dotted: str) -> bool:
        stem = posixpath.normpath(posixpath.join(base, dotted.replace(".", "/")))
        for cand in (f"{stem}.py", f"{stem}/__init__.py"):
            if cand in files:
                out.add(cand)
                return True
        return False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                add("", a.name) or add(here, a.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                bases = [posixpath.normpath(posixpath.join(here, *[".."] * (node.level - 1)))]
            else:
                bases = ["", here]
            mod = node.module or ""
            for base in bases:
                subs = [add(base, f"{mod}.{a.name}".strip(".")) for a in node.names]
                if not all(subs) and mod:
                    subs.append(add(base, mod))
                if any(subs):
                    break
    return out


def _js_targets(src: str, text: str, files: set[str]) -> set[str]:
    here = posixpath.dirname(src)
    out: set[str] = set()
    for spec in JS_IMPORT_RE.findall(text):
        if spec.startswith("."):
            stems = [posixpath.normpath(posixpath.join(here, spec))]
        elif spec.startswith("@/"):  # assumption: the usual "@/" alias for the nearest src/ or project root
            parts = here.split("/")
            roots = ["/".join(parts[:n]) for n in range(len(parts), -1, -1)]
            stems = [posixpath.join(r, s, spec[2:]) for r in roots for s in ("", "src")]
        else:
            continue
        for stem in stems:
            cands = [stem, *(stem + e for e in JS_EXTS), *(f"{stem}/index{e}" for e in JS_EXTS)]
            if stem.endswith(".js"):  # TypeScript sources import their compiled .js name
                cands += [stem[:-3] + ".ts", stem[:-3] + ".tsx"]
            hit = next((c for c in cands if c in files), None)
            if hit:
                out.add(hit)
                break
    return out


def file_edges(files: list[str], read: Reader) -> list[tuple[str, str]]:
    known = set(files)
    edges = []
    for src in files:
        ext = posixpath.splitext(src)[1].lower()
        if ext != ".py" and ext not in JS_EXTS:
            continue
        text = read(src) or ""
        targets = _py_targets(src, text, known) if ext == ".py" else _js_targets(src, text, known)
        edges += [(src, t) for t in sorted(targets) if t != src]
    return edges


class QueryError(ValueError):
    pass


def _pick(name: str, files: list[str], module_of: Callable[[str], str]) -> list[str]:
    name = name.replace("\\", "/").strip("/")
    if name in files:
        return [name]
    members = [f for f in files if module_of(f) == name or f.startswith(name + "/")]
    if members:
        return members
    tails = [f for f in files if f.endswith("/" + name)]
    if len(tails) == 1:
        return tails
    if tails:
        raise QueryError(f"'{name}' matches several files: {', '.join(tails)}")
    raise QueryError(f"No code file or module named '{name}'. Try: map find \"{name}\"")


def _walk(start: list[str], links: dict[str, list[str]]) -> dict[str, str | None]:
    """Breadth-first: every reachable file -> the file it was reached from."""
    came: dict[str, str | None] = {s: None for s in start}
    queue = deque(start)
    while queue:
        cur = queue.popleft()
        for nxt in links.get(cur, []):
            if nxt not in came:
                came[nxt] = cur
                queue.append(nxt)
    return came


def _trail(came: dict[str, str | None], end: str) -> list[str]:
    steps, cur = [], end
    while cur is not None:
        steps.append(cur)
        cur = came[cur]
    return steps[::-1]


def answer(query: list[str], files: list[str], read: Reader, module_of: Callable[[str], str]) -> str:
    if not query:
        query = ["overview"]
    kind, rest = query[0], query[1:]
    need = {"overview": 0, "show": 1, "impact": 1, "path": 2}
    if (kind not in need and kind != "find") or (kind == "find" and not rest) or len(rest) != need.get(kind, len(rest)):
        raise QueryError('Use: map overview | show <file|module> | impact <file|module> | path <from> <to> | find "<words>"')

    if kind == "find":
        words = " ".join(rest).lower().split()
        hits = []
        for f in files:
            text = (read(f) or "").lower()
            if all(w in text or w in f.lower() for w in words):
                hits.append((-sum(w in f.lower() for w in words), -sum(text.count(w) for w in words), f))
        hits.sort()
        more = [f"... {len(hits) - 20} more"] if len(hits) > 20 else []
        return "\n".join([h[2] for h in hits[:20]] + more) or "No match."

    edges = file_edges(files, read)
    uses: dict[str, list[str]] = defaultdict(list)
    users: dict[str, list[str]] = defaultdict(list)
    for a, b in edges:
        uses[a].append(b)
        users[b].append(a)

    if kind == "overview":
        count = Counter(module_of(f) for f in files)
        links: dict[str, Counter] = defaultdict(Counter)
        for a, b in edges:
            if module_of(a) != module_of(b):
                links[module_of(a)][module_of(b)] += 1
        return "\n".join(
            f"{m} ({n} files)" + (" -> " + ", ".join(f"{d} ({c})" for d, c in links[m].most_common()) if links[m] else "")
            for m, n in count.most_common()
        )

    start = _pick(rest[0], files, module_of)
    if kind == "show":
        inside = set(start)
        used = sorted({t for s in start for t in uses[s]} - inside)
        by = sorted({t for s in start for t in users[s]} - inside)
        return "\n".join(["FILES " + ", ".join(start), "USES " + (", ".join(used) or "nothing in this repo"),
                          "USED BY " + (", ".join(by) or "nothing found")])
    if kind == "impact":
        came = _walk(start, users)
        hit = [f for f in came if f not in start]
        if not hit:
            return "No importer found. Check dynamic imports, config and other languages by hand."
        return "\n".join([f"{len(hit)} files depend on it:"] + [f"{len(_trail(came, f)) - 1} step(s): {f}" for f in hit])
    goal = _pick(rest[1], files, module_of)
    for links_, label in ((uses, ""), (users, " (the second uses the first)")):
        came = _walk(start, links_)
        end = next((g for g in goal if g in came), None)
        if end:
            trail = _trail(came, end)
            return " -> ".join(trail if links_ is uses else trail[::-1]) + label
    return "No import path between them."
