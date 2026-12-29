"""CLI entrypoint for /masterplan: status, scan, render, validate."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from graph import QueryError, answer
from render import render_html
from scan import StateCorruptError, load_state, merge_state, scan_repo, state_path_for, validate_narrative, vision_session
from scan import _module_for, _read_text_safe, changed_modules, code_files
from words import words_needed


def _resolve_paths(repo_arg: str, out_arg: str | None) -> tuple[Path, Path, Path]:
    repo = Path(repo_arg).resolve()
    out_html = Path(out_arg).resolve() if out_arg else (repo / "reports" / "masterplan.html")
    st_path = state_path_for(out_html)
    return repo, out_html, st_path


def cmd_status(repo: Path, out_html: Path, st_path: Path) -> int:
    try:
        prev = load_state(st_path)
    except StateCorruptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if prev is None:
        print(f"STATUS new | html={out_html} | state={st_path}")
        return 0
    sha = prev.get("scan", {}).get("git", {}).get("head_sha") or "none"
    ans = prev.get("user_answers") or []
    conf = sum(1 for a in ans if a.get("status") == "confirmed")
    print(
        f"STATUS existing | run={prev.get('run_count', 1)} | vision_session={vision_session(prev)} | head={sha} "
        f"| answers={len(ans)} (confirmed={conf}) | html={out_html} | state={st_path}"
    )
    return 0


def cmd_scan(repo: Path, out_html: Path, st_path: Path) -> int:
    try:
        prev = load_state(st_path)
    except StateCorruptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    current = scan_repo(repo, out_html)
    current["changed_modules"] = changed_modules(repo, prev)
    state, delta = merge_state(prev, current)
    st_path.parent.mkdir(parents=True, exist_ok=True)
    st_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    mode = "RUN 1 (initial)" if delta.get("is_first_run") else f"RUN {state['run_count']} (update)"
    print(
        f"{mode} | modules={len(current['modules'])} | files={current['code_files']} "
        f"| vision={current['vision']['status']} | vision_session={vision_session(state)} "
        f"| words={'needed' if words_needed(state) else 'done'} | answers={len(state.get('user_answers') or [])} "
        f"| open_tasks={len(current['active_context']['open_tasks'])} "
        f"| done_since_last={len(state['done_since_last'])} | archived={len(state['archived'])}"
    )
    print(f"STATE {st_path}")
    return 0


def cmd_render(repo: Path, out_html: Path, st_path: Path) -> int:
    try:
        state = load_state(st_path)
    except StateCorruptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if state is None:
        print(f"ERROR: State file not found at {st_path}. Run 'scan' first.", file=sys.stderr)
        return 2

    warnings = validate_narrative(state, repo)
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)

    out_html.parent.mkdir(parents=True, exist_ok=True)
    try:
        repo_rel = os.path.relpath(repo, out_html.parent).replace("\\", "/")
    except ValueError:
        repo_rel = ""
    html_text = render_html(state, repo_rel=repo_rel)
    out_html.write_text(html_text, encoding="utf-8")
    print(f"RENDERED {out_html} ({len(html_text.encode('utf-8'))} bytes)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and update a living project masterplan HTML page.")
    parser.add_argument("command", choices=["status", "scan", "render", "map"])
    parser.add_argument("query", nargs="*", help="map only: overview | show X | impact X | path A B | find \"words\"")
    parser.add_argument("--repo", default=".", help="Path to target repository root")
    parser.add_argument("--out", default=None, help="Output HTML path (default: <repo>/reports/masterplan.html)")
    args = parser.parse_args(argv)

    repo, out_html, st_path = _resolve_paths(args.repo, args.out)
    if args.command == "map":
        try:
            print(answer(args.query, code_files(repo), lambda f: _read_text_safe(repo / f), _module_for))
            return 0
        except QueryError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    if args.command == "status":
        return cmd_status(repo, out_html, st_path)
    if args.command == "scan":
        return cmd_scan(repo, out_html, st_path)
    return cmd_render(repo, out_html, st_path)


if __name__ == "__main__":
    raise SystemExit(main())
