"""Mechanical repo scanner, state diffing, and narrative validator for /masterplan."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".coop",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
    "target",
    "vendor",
}
CODE_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".cs", ".php", ".rb",
    ".ps1", ".sh", ".sql", ".html", ".css", ".vue", ".svelte",
}
PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.,\s]+))", re.M)
JS_IMPORT_RE = re.compile(
    r"""(?:import\s+[^'"]*?\s+from\s+['"]([^'"]+)['"]|import\s*\(\s*['"]([^'"]+)['"]\s*\)|require\(\s*['"]([^'"]+)['"]\s*\))"""
)
URL_RE = re.compile(r"https?://[^\s)\]>\"'`]+")
VISION_APPROVED_RE = re.compile(r"<!--\s*vision:\s*author-approved\s+(\d{4}-\d{2}-\d{2})\s*-->")


class StateCorruptError(RuntimeError):
    """Raised when an existing masterplan state file cannot be parsed safely."""


def state_path_for(out_html: Path) -> Path:
    return out_html.with_name(f"{out_html.stem}.state.json")


def load_state(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StateCorruptError(
            f"Corrupt state file at {path}: {exc}. Fix or remove it before re-running."
        ) from exc
    if not isinstance(data, dict) or not isinstance(data.get("scan"), dict) or not isinstance(data.get("runs"), list):
        raise StateCorruptError(
            f"Corrupt state file at {path}: missing required 'scan' or 'runs' fields."
        )
    return data


def _run_git(repo: Path, *args: str) -> str | None:
    try:
        res = subprocess.run(
            ["git", *args],
            cwd=repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        return res.stdout.strip() if res.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _read_text_safe(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw[:2048]:
        return None
    return raw.decode("utf-8", errors="replace")


def _module_for(rel_posix: str) -> str:
    parts = rel_posix.split("/")
    if len(parts) == 1:
        return "(root)"
    if parts[0] in {"src", "app", "packages", "lib"} and len(parts) >= 3:
        return f"{parts[0]}/{parts[1]}"
    return parts[0]


def _scan_git(repo: Path) -> dict:
    inside = _run_git(repo, "rev-parse", "--is-inside-work-tree")
    if inside != "true":
        return {"is_git": False, "has_commits": False, "head_sha": None, "branch": None,
                "commit_count": 0, "recent_commits": [], "churn": {}, "fix_counts": {}}
    head_sha = _run_git(repo, "rev-parse", "--short", "HEAD")
    branch = _run_git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if not head_sha:
        return {"is_git": True, "has_commits": False, "head_sha": None, "branch": branch,
                "commit_count": 0, "recent_commits": [], "churn": {}, "fix_counts": {}}
    count_str = _run_git(repo, "rev-list", "--count", "HEAD") or "0"
    commit_count = int(count_str) if count_str.isdigit() else 0

    log_raw = _run_git(repo, "log", "-n", "12", "--pretty=format:%h\t%cs\t%s") or ""
    recent_commits = []
    for line in log_raw.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            recent_commits.append({"sha": parts[0], "date": parts[1], "subject": parts[2]})

    churn: Counter[str] = Counter()
    fix_counts: Counter[str] = Counter()
    hist = _run_git(repo, "log", "-n", "200", "--name-only", "--pretty=format:COMMIT\t%s") or ""
    is_fix = False
    for line in hist.splitlines():
        if line.startswith("COMMIT\t"):
            subj = line[7:].lower()
            is_fix = bool(re.search(r"\b(fix|revert|bug|hotfix|patch)\b", subj))
        elif line.strip():
            f = line.strip().replace("\\", "/")
            churn[f] += 1
            if is_fix:
                fix_counts[f] += 1

    return {
        "is_git": True,
        "has_commits": True,
        "head_sha": head_sha,
        "branch": branch,
        "commit_count": commit_count,
        "recent_commits": recent_commits,
        "churn": dict(churn.most_common(120)),
        "fix_counts": dict(fix_counts.most_common(120)),
    }


def _list_repo_files(repo: Path, is_git: bool) -> list[str]:
    if is_git:
        try:
            res = subprocess.run(
                ["git", "ls-files", "-co", "--exclude-standard", "-z"],
                cwd=repo,
                capture_output=True,
                timeout=15,
            )
            if res.returncode == 0:
                out: list[str] = []
                for chunk in res.stdout.split(b"\x00"):
                    if not chunk:
                        continue
                    rel = chunk.decode("utf-8", errors="replace").replace("\\", "/")
                    parts = set(rel.split("/")[:-1])
                    if parts & SKIP_DIRS:
                        continue
                    if (repo / rel).is_file():
                        out.append(rel)
                return sorted(set(out))
        except (OSError, subprocess.SubprocessError):
            pass

    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            full = Path(dirpath) / fn
            try:
                rel = full.relative_to(repo).as_posix()
            except ValueError:
                continue
            files.append(rel)
    return files


def _resolve_py_import(mod_name: str, known_mods: set[str], file_to_mod: dict[str, str]) -> str | None:
    parts = mod_name.split(".")
    for n in range(len(parts), 0, -1):
        prefix = "/".join(parts[:n])
        if prefix in known_mods:
            return prefix
        for cand in (f"{prefix}.py", f"{prefix}/__init__.py"):
            if cand in file_to_mod:
                return file_to_mod[cand]
    return None


def _resolve_js_import(src_rel: str, spec: str, file_to_mod: dict[str, str]) -> str | None:
    if not spec.startswith("."):
        return None
    base = Path(src_rel).parent
    joined = Path(os.path.normpath((base / spec).as_posix())).as_posix()
    exts = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", "/index.ts", "/index.js")
    for ext in exts:
        cand = f"{joined}{ext}"
        if cand in file_to_mod:
            return file_to_mod[cand]
    return None


def _parse_active_context(repo: Path) -> dict:
    p = repo / "activeContext.md"
    if not p.is_file():
        return {"exists": False, "open_tasks": [], "done_tasks": [], "sections": []}
    text = (_read_text_safe(p) or "").replace("\r\n", "\n")
    sections: list[str] = []
    open_tasks: list[dict] = []
    done_tasks: list[dict] = []
    current_sec = "General"
    for line in text.splitlines():
        m_sec = re.match(r"^##\s+(.+)$", line.strip())
        if m_sec:
            current_sec = m_sec.group(1).strip()
            sections.append(current_sec)
            continue
        m_task = re.match(r"^\s*[-*]\s+\[([ xX])\]\s+(.+)$", line)
        if m_task:
            checked = m_task.group(1).lower() == "x"
            label = m_task.group(2).strip()
            sec_norm = re.sub(r"\s+", " ", current_sec.lower())
            lbl_norm = re.sub(r"\s+", " ", label.lower())
            key = f"{sec_norm}::{lbl_norm}"
            item = {"key": key, "label": label, "section": current_sec}
            (done_tasks if checked else open_tasks).append(item)
    return {"exists": True, "open_tasks": open_tasks, "done_tasks": done_tasks, "sections": sections}


def _parse_lessons(repo: Path) -> dict:
    p = repo / "lessons.md"
    if not p.is_file():
        return {"exists": False, "items": []}
    text = (_read_text_safe(p) or "").replace("\r\n", "\n")
    items: list[dict] = []
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s+(.+)$", line)
        if m:
            raw = m.group(1).strip()
            clean = re.sub(r"\*\*", "", raw)
            key = hashlib.sha1(re.sub(r"\s+", " ", clean.lower()).encode("utf-8")).hexdigest()[:12]
            items.append({"key": key, "text": clean})
    return {"exists": True, "items": items}


def _parse_vision(repo: Path) -> dict:
    v_path = repo / "VISION.md"
    s_path = repo / "STRATEGY.md"
    source_file = None
    section_text = ""
    approved = False
    approved_date = None

    if v_path.is_file():
        source_file = "VISION.md"
        section_text = (_read_text_safe(v_path) or "").replace("\r\n", "\n")
        m = VISION_APPROVED_RE.search(section_text)
        approved = bool(section_text.strip())
        approved_date = m.group(1) if m else None
    elif s_path.is_file():
        text = (_read_text_safe(s_path) or "").replace("\r\n", "\n")
        m_head = re.search(r"^##\s+Vision\s*$", text, re.I | re.M)
        if m_head:
            rest = text[m_head.end():]
            m_next = re.search(r"^#{1,2}\s+", rest, re.M)
            section_text = rest[: m_next.start()] if m_next else rest
            m = VISION_APPROVED_RE.search(section_text)
            source_file = "STRATEGY.md"
            approved = bool(m)
            approved_date = m.group(1) if m else None

    if not source_file or not section_text.strip():
        return {"status": "missing", "source_file": None, "approved_date": None,
                "identity": "", "principles": [], "non_goals": [], "accept_when": [], "resist_when": []}

    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip() and not ln.strip().startswith("<!--")]
    identity = ""
    principles: list[str] = []
    non_goals: list[str] = []
    accept_when: list[str] = []
    resist_when: list[str] = []
    mode = "intro"
    for ln in lines:
        if ln.startswith("#"):
            h = ln.lstrip("#").strip().lower()
            if "scope" in h or "non-goal" in h:
                mode = "scope"
            elif "vision" in h:
                mode = "intro"
            else:
                mode = "principles"
                principles.append(ln.lstrip("#").strip())
            continue
        low = ln.lower()
        if low.startswith("a change aligns when"):
            accept_when.append(ln)
        elif low.startswith("a change should be resisted when"):
            resist_when.append(ln)
        elif mode == "intro" and not identity:
            identity = ln
        elif mode == "scope":
            non_goals.append(ln)
        elif mode == "principles":
            if len(principles) < 8:
                principles.append(ln)

    return {
        "status": "approved" if approved else "draft_file",
        "source_file": source_file,
        "approved_date": approved_date,
        "identity": identity,
        "principles": principles[:8],
        "non_goals": non_goals[:6],
        "accept_when": accept_when[:4],
        "resist_when": resist_when[:4],
    }


def _cut_clean(text: str, limit: int = 140) -> str:
    s = re.sub(r"\s+", " ", text).strip()
    if len(s) <= limit:
        return s
    m = re.match(r"^([^.!?]{20," + str(limit) + r"}[.!?])\s", s)
    if m:
        return m.group(1)
    cut = s[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return (cut or s[:limit]) + "..."


def _parse_frontmatter(text: str) -> dict[str, str]:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    m_fm = re.match(r"\A---\n(.*?)\n---(?:\n|\Z)", norm, re.S)
    if not m_fm:
        return {}
    lines = m_fm.group(1).splitlines()
    out: dict[str, str] = {}
    i = 0
    while i < len(lines):
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        key, val = m.group(1).strip().lower(), m.group(2).strip()
        if val in {">", "|", ">-", "|-", ">+", "|+"}:
            buf: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                if lines[i].strip():
                    buf.append(lines[i].strip())
                i += 1
            out[key] = " ".join(buf)
        else:
            out[key] = val.strip("\"'")
            i += 1
    return out


def _scan_skills(repo: Path, all_files: list[str]) -> list[dict]:
    skills = []
    seen_names: set[str] = set()
    for rel in all_files:
        if not rel.endswith("/SKILL.md") and rel != "SKILL.md":
            continue
        text = _read_text_safe(repo / rel) or ""
        fm = _parse_frontmatter(text)
        name = fm.get("name") or Path(rel).parent.name or repo.name
        desc = _cut_clean(fm.get("description", ""), 140) if fm.get("description") else ""
        if name in seen_names:
            continue
        seen_names.add(name)
        skills.append({"key": f"{name}:{rel}", "name": name, "path": rel, "description": desc})
    return skills


def _walk_disk_dir(repo: Path, sub: str) -> list[str]:
    base = repo / sub
    if not base.is_dir():
        return []
    out: list[str] = []
    for dp, dns, fns in os.walk(base):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        for fn in sorted(fns):
            full = Path(dp) / fn
            try:
                out.append(full.relative_to(repo).as_posix())
            except ValueError:
                continue
    return out


def _scan_docs_and_artifacts(repo: Path, all_files: list[str], out_rel: str) -> dict:
    # R2 exception: include reports/ and research/ from disk even when git-ignored
    candidates = sorted(set(all_files) | set(_walk_disk_dir(repo, "reports")) | set(_walk_disk_dir(repo, "research")))
    research = []
    artifacts = []
    adrs = []
    for rel in candidates:
        if rel == out_rel or rel.endswith(".state.json") or rel.endswith(".share.json"):
            continue
        low = rel.lower()
        if low.startswith("research/") and low.endswith(".md"):
            title = Path(rel).stem.replace("_", " ").replace("-", " ")
            research.append({"path": rel, "title": title, "kind": "research"})
        elif low.startswith("reports/") and (low.endswith(".html") or low.endswith(".md")):
            artifacts.append({"path": rel, "title": Path(rel).stem, "kind": "report"})
        elif low.startswith("docs/adr/") and low.endswith(".md"):
            adrs.append({"path": rel, "title": Path(rel).stem, "kind": "adr"})
        elif rel == "CONTEXT.md":
            research.append({"path": rel, "title": "Domain Context", "kind": "context"})

    readme_urls: list[str] = []
    readme = repo / "README.md"
    if readme.is_file():
        rtext = _read_text_safe(readme) or ""
        for u in URL_RE.findall(rtext):
            u = u.rstrip(".,;:)")
            if u not in readme_urls:
                readme_urls.append(u)
    return {"research": research, "artifacts": artifacts, "adrs": adrs, "readme_urls": readme_urls[:12]}


def _scan_workflow(repo: Path, all_files: list[str]) -> list[dict]:
    steps: list[dict] = []
    if (repo / "AGENTS.md").is_file() or (repo / "CLAUDE.md").is_file():
        steps.append({"label": "Rules & Setup", "detail": "AGENTS.md / CLAUDE.md"})
    if (repo / "package.json").is_file():
        steps.append({"label": "Node Build", "detail": "package.json"})
    if (repo / "pyproject.toml").is_file() or (repo / "sync.py").is_file():
        detail = "sync.py" if (repo / "sync.py").is_file() else "pyproject.toml"
        steps.append({"label": "Python Pipeline", "detail": detail})
    has_tests = any(f.startswith("tests/") or "/tests/" in f for f in all_files)
    if has_tests:
        steps.append({"label": "Test Suite", "detail": "tests/"})
    if any(f.startswith(".github/workflows/") for f in all_files):
        steps.append({"label": "CI Workflows", "detail": ".github/workflows/"})
    if not steps:
        steps.append({"label": "Local Dev", "detail": "Direct repo workflow"})
    return steps[:6]


def scan_repo(repo: Path, out_html: Path) -> dict:
    repo = repo.resolve()
    try:
        out_rel = out_html.resolve().relative_to(repo).as_posix()
    except ValueError:
        out_rel = out_html.name

    git_info = _scan_git(repo)
    all_files = _list_repo_files(repo, git_info["is_git"])

    mod_files: dict[str, list[str]] = defaultdict(list)
    mod_loc: Counter[str] = Counter()
    file_loc: dict[str, int] = {}
    file_hash: dict[str, str] = {}
    file_to_mod: dict[str, str] = {}

    for rel in all_files:
        ext = Path(rel).suffix.lower()
        if ext not in CODE_EXTS:
            continue
        mod = _module_for(rel)
        mod_files[mod].append(rel)
        file_to_mod[rel] = mod
        text = _read_text_safe(repo / rel)
        lines = len(text.splitlines()) if text is not None else 0
        file_loc[rel] = lines
        file_hash[rel] = hashlib.sha1((text or "").encode("utf-8", errors="replace")).hexdigest()[:12]
        mod_loc[mod] += lines

    known_mods = set(mod_files.keys())
    edge_counts: Counter[tuple[str, str]] = Counter()
    for rel, src_mod in file_to_mod.items():
        ext = Path(rel).suffix.lower()
        if ext not in {".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"}:
            continue
        text = _read_text_safe(repo / rel)
        if not text:
            continue
        if ext == ".py":
            for m in PY_IMPORT_RE.finditer(text):
                raw = m.group(1) or m.group(2) or ""
                for tok in raw.split(","):
                    name = tok.strip().split(" as ")[0].strip()
                    if not name:
                        continue
                    dst = _resolve_py_import(name, known_mods, file_to_mod)
                    if dst and dst != src_mod:
                        edge_counts[(src_mod, dst)] += 1
        else:
            for m in JS_IMPORT_RE.finditer(text):
                spec = m.group(1) or m.group(2) or m.group(3) or ""
                dst = _resolve_js_import(rel, spec, file_to_mod)
                if dst and dst != src_mod:
                    edge_counts[(src_mod, dst)] += 1

    modules = [
        {
            "id": mod,
            "file_count": len(flist),
            "loc": mod_loc[mod],
            "sample_files": flist[:5],
        }
        for mod, flist in sorted(mod_files.items(), key=lambda kv: (-mod_loc[kv[0]], kv[0]))
    ]
    edges = [
        {"from": a, "to": b, "count": c}
        for (a, b), c in edge_counts.most_common(40)
    ]

    # R10: deduplicate identical mirrored hotspot copies with count
    grouped: dict[tuple[str, str], dict] = {}
    for rel, lines in file_loc.items():
        ch = git_info["churn"].get(rel, 0)
        fx = git_info["fix_counts"].get(rel, 0)
        score = ch * 3 + fx * 5 + (lines // 100)
        if score <= 0 and lines < 200:
            continue
        gkey = (Path(rel).name, file_hash[rel])
        if gkey in grouped:
            entry = grouped[gkey]
            entry["copies"] += 1
            entry["churn"] = max(entry["churn"], ch)
            entry["fixes"] = max(entry["fixes"], fx)
            entry["score"] = max(entry["score"], score)
        else:
            grouped[gkey] = {
                "path": rel,
                "loc": lines,
                "churn": ch,
                "fixes": fx,
                "score": score,
                "copies": 1,
                "flagged": (lines > 500 or fx >= 2 or ch >= 10),
            }
    hotspots = sorted(grouped.values(), key=lambda x: (-x["score"], -x["loc"], x["path"]))
    flagged_hotspots = sum(1 for h in hotspots if h["flagged"])

    floorplan_hint = None
    fp_graph = repo / "floorplan" / "graph.json"
    if fp_graph.is_file():
        fp_text = _read_text_safe(fp_graph)
        try:
            fp_data = json.loads(fp_text or "{}")
            floorplan_hint = {
                "present": True,
                "nodes": len(fp_data.get("nodes", [])) if isinstance(fp_data, dict) else 0,
            }
        except json.JSONDecodeError:
            floorplan_hint = {"present": True, "nodes": 0}

    return {
        "project_name": repo.name,
        "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_files": len(all_files),
        "code_files": len(file_to_mod),
        "git": git_info,
        "modules": modules,
        "edges": edges,
        "hotspots": hotspots[:10],
        "flagged_hotspots": flagged_hotspots,
        "active_context": _parse_active_context(repo),
        "lessons": _parse_lessons(repo),
        "vision": _parse_vision(repo),
        "skills": _scan_skills(repo, all_files),
        "docs": _scan_docs_and_artifacts(repo, all_files, out_rel),
        "workflow": _scan_workflow(repo, all_files),
        "floorplan_hint": floorplan_hint,
    }


def _default_narrative(scan: dict) -> dict:
    return {
        "project_summary": f"{scan['project_name']} repository overview.",
        "module_summaries": {},
        "research_notes": [],
        "vision_draft": {
            "identity": f"{scan['project_name']} has no approved VISION.md or STRATEGY.md Vision section yet.",
            "principles": [],
            "non_goals": [],
            "accept_when": [],
            "resist_when": [],
        },
        "improvements": [],
        "agent_archived": [],
    }


def merge_state(prev: dict | None, scan: dict) -> tuple[dict, dict]:
    now = scan["scanned_at"]
    today = now[:10]
    if prev is None:
        # R7: tasks already done at first scan go into the closed drawer from Run 1
        init_archived = [
            {
                "kind": "task",
                "key": t["key"],
                "label": t["label"],
                "reason": "Completed before first scan",
                "date": today,
            }
            for t in scan["active_context"]["done_tasks"]
        ]
        state = {
            "schema": "masterplan/state@1",
            "run_count": 1,
            "runs": [{"run": 1, "at": now, "head_sha": scan["git"]["head_sha"]}],
            "scan": scan,
            "narrative": _default_narrative(scan),
            "user_answers": [],
            "done_since_last": [],
            "archived": init_archived,
            "delta": {"is_first_run": True},
        }
        return state, state["delta"]

    run_count = int(prev.get("run_count", 1)) + 1
    prev_scan = prev.get("scan", {})
    narrative = prev.get("narrative") or _default_narrative(scan)
    for k, v in _default_narrative(scan).items():
        narrative.setdefault(k, v)

    archived: list[dict] = list(prev.get("archived", []))
    prev_done_since = list(prev.get("done_since_last", []))

    cur_mod_ids = {m["id"] for m in scan["modules"]}
    cur_skill_paths = {s["path"] for s in scan["skills"]}
    cur_doc_paths = {d["path"] for d in scan["docs"]["research"] + scan["docs"]["artifacts"] + scan["docs"]["adrs"]}
    cur_open_map = {t["key"]: t for t in scan["active_context"]["open_tasks"]}
    cur_done_map = {t["key"]: t for t in scan["active_context"]["done_tasks"]}
    cur_lesson_map = {l["key"]: l for l in scan["lessons"]["items"]}

    kept_archived = []
    resurrected = []
    for item in archived:
        kind = item.get("kind")
        key = item.get("key")
        back = (
            (kind == "module" and key in cur_mod_ids)
            or (kind == "skill" and key in cur_skill_paths)
            or (kind in {"research", "artifact"} and key in cur_doc_paths)
            or (kind == "task" and key in cur_open_map)
            or (kind == "lesson" and key in cur_lesson_map)
        )
        if back:
            resurrected.append(item)
        else:
            kept_archived.append(item)
    archived = kept_archived

    def add_archive(kind: str, key: str, label: str, reason: str) -> None:
        if any(a.get("kind") == kind and a.get("key") == key for a in archived):
            return
        archived.append({"kind": kind, "key": key, "label": label, "reason": reason, "date": today})

    prev_mod_ids = {m["id"] for m in prev_scan.get("modules", [])}
    removed_mods = sorted(prev_mod_ids - cur_mod_ids)
    for mid in removed_mods:
        add_archive("module", mid, mid, "Path removed")

    prev_skills = {s["path"]: s["name"] for s in prev_scan.get("skills", [])}
    for sp, sname in sorted(prev_skills.items()):
        if sp not in cur_skill_paths:
            add_archive("skill", sp, f"{sname} ({sp})", "Path removed")

    prev_docs = {
        d["path"]: d
        for d in (
            prev_scan.get("docs", {}).get("research", [])
            + prev_scan.get("docs", {}).get("artifacts", [])
            + prev_scan.get("docs", {}).get("adrs", [])
        )
    }
    for dp, d in sorted(prev_docs.items()):
        if dp not in cur_doc_paths:
            kind = "research" if d.get("kind") in {"research", "context", "adr"} else "artifact"
            add_archive(kind, dp, f"{d.get('title', dp)} ({dp})", "Path removed")

    for t in prev_done_since:
        if t["key"] not in cur_open_map:
            add_archive("task", t["key"], t["label"], "Completed before previous run")

    prev_open_map = {t["key"]: t for t in prev_scan.get("active_context", {}).get("open_tasks", [])}
    prev_done_map = {t["key"]: t for t in prev_scan.get("active_context", {}).get("done_tasks", [])}
    done_since_last = []
    for k, t in cur_done_map.items():
        if k in prev_open_map:
            done_since_last.append(t)

    for k, t in {**prev_open_map, **prev_done_map}.items():
        if k not in cur_open_map and k not in cur_done_map:
            add_archive("task", k, t["label"], "Removed from activeContext.md")

    prev_lesson_map = {l["key"]: l for l in prev_scan.get("lessons", {}).get("items", [])}
    for k, l in prev_lesson_map.items():
        if k not in cur_lesson_map:
            add_archive("lesson", k, l["text"], "Removed from lessons.md")

    prev_v_status = prev_scan.get("vision", {}).get("status", "missing")
    if prev_v_status != "approved" and scan["vision"]["status"] == "approved":
        draft_id = (narrative.get("vision_draft") or {}).get("identity") or "Unapproved draft vision"
        add_archive(
            "vision",
            "draft-vision",
            f"Draft vision: {draft_id}",
            f"Replaced by author-approved {scan['vision']['source_file']}",
        )

    prev_sha = prev_scan.get("git", {}).get("head_sha")
    delta = {
        "is_first_run": False,
        "prev_sha": prev_sha,
        "head_sha": scan["git"]["head_sha"],
        "added_modules": sorted(cur_mod_ids - prev_mod_ids),
        "removed_modules": removed_mods,
        "done_since_last": len(done_since_last),
        "resurrected": len(resurrected),
        "archived_total": len(archived),
    }

    runs = list(prev.get("runs", []))
    runs.append({"run": run_count, "at": now, "head_sha": scan["git"]["head_sha"]})
    state = {
        "schema": "masterplan/state@1",
        "run_count": run_count,
        "runs": runs[-20:],
        "scan": scan,
        "narrative": narrative,
        "user_answers": list(prev.get("user_answers") or []),
        "done_since_last": done_since_last,
        "archived": archived,
        "delta": delta,
    }
    return state, delta


def validate_narrative(state: dict) -> list[str]:
    warnings: list[str] = []
    nar = state.get("narrative")
    if not isinstance(nar, dict):
        return ["narrative is not a JSON object; using defaults."]
    if len(str(nar.get("project_summary", "")).split()) > 45:
        warnings.append("project_summary exceeds 45 words; trim for visual balance.")
    ms = nar.get("module_summaries")
    if isinstance(ms, dict):
        for mid, text in ms.items():
            if len(str(text).split()) > 35:
                warnings.append(f"module_summaries[{mid}] exceeds 35 words; shorten.")
    imps = nar.get("improvements")
    if imps is not None and not isinstance(imps, list):
        warnings.append("narrative.improvements must be a list; skipping malformed value.")
    elif isinstance(imps, list):
        for imp in imps:
            if not isinstance(imp, dict):
                warnings.append("Skipping non-object item in narrative.improvements.")
                continue
            for fld in ("problem", "solution"):
                if len(str(imp.get(fld, "")).split()) > 35:
                    warnings.append(f"improvement '{imp.get('title', '?')}' {fld} exceeds 35 words.")
    return warnings
