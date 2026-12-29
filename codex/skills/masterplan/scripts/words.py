"""Project glossary parsing, word-source hashing, and narrative validation for /masterplan."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

TERM_RE = re.compile(r"^\*\*([^*\n]+)\*\*:\s*(.*)$")
AVOID_RE = re.compile(r"^(?:_Avoid_|\*Avoid\*|Avoid)\s*:\s*(.+)$", re.I)
VALID_SKILL_KINDS = {"repo", "global", "gap"}
FORBIDDEN_PATH_BITS = ("~", ":\\", ":/", ".claude", ".codex", ".gemini", ".config", ".hermes")


def _read_text(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw[:2048]:
        return None
    return raw.decode("utf-8", errors="replace")


def parse_context_terms(repo: Path) -> list[dict]:
    """Parse **Term**: entries (with definition and optional _Avoid_: line) from CONTEXT.md."""
    p = repo / "CONTEXT.md"
    if not p.is_file():
        return []
    text = (_read_text(p) or "").replace("\r\n", "\n")
    terms: list[dict] = []
    group = "Project"
    current: dict | None = None
    def_lines: list[str] = []

    def flush() -> None:
        nonlocal current, def_lines
        if current is None:
            return
        current["definition"] = " ".join(s for s in def_lines if s).strip()
        terms.append(current)
        current = None
        def_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.startswith("#"):
            flush()
            if line.startswith("###"):
                group = line.lstrip("#").strip() or "Project"
            continue
        m_term = TERM_RE.match(line)
        if m_term:
            flush()
            current = {"term": m_term.group(1).strip(), "group": group, "definition": "", "avoid": ""}
            rest = m_term.group(2).strip()
            if rest:
                def_lines.append(rest)
            continue
        if current is not None:
            m_avoid = AVOID_RE.match(line)
            if m_avoid:
                current["avoid"] = m_avoid.group(1).strip()
            else:
                def_lines.append(line)

    flush()
    return terms


def hash_word_sources(repo: Path, research_docs: list[dict]) -> dict[str, str]:
    """Return {rel_posix: sha1_12} for CONTEXT.md and research/*.md files."""
    paths: set[str] = set()
    if (repo / "CONTEXT.md").is_file():
        paths.add("CONTEXT.md")
    for d in research_docs:
        rel = str(d.get("path") or "")
        if rel.lower().startswith("research/") and rel.lower().endswith(".md"):
            paths.add(rel)
    out: dict[str, str] = {}
    for rel in sorted(paths):
        txt = _read_text(repo / rel)
        if txt is not None:
            out[rel] = hashlib.sha1(txt.encode("utf-8", errors="replace")).hexdigest()[:12]
    return out


def words_needed(state: dict) -> bool:
    """Return True when narrative.vocabulary is empty or word_sources changed since last scan."""
    nar = state.get("narrative") if isinstance(state.get("narrative"), dict) else {}
    vocab = nar.get("vocabulary")
    if not isinstance(vocab, list) or len(vocab) == 0:
        return True
    delta = state.get("delta") if isinstance(state.get("delta"), dict) else {}
    return bool(delta.get("words_changed"))


def _strip_loc(ref: str) -> str:
    s = ref.strip().strip("`")
    s = s.split("#", 1)[0]
    if ":" in s and not re.match(r"^[A-Za-z]:[/\\]", s):
        s = s.split(":", 1)[0]
    return s.strip()


def _where_exists(where: str, repo: Path, scan: dict) -> bool:
    w = where.strip()
    if not w:
        return False
    mod_ids = {str(m.get("id", "")) for m in (scan.get("modules") or []) if isinstance(m, dict)}
    if w in mod_ids:
        return True
    ac = scan.get("active_context") if isinstance(scan.get("active_context"), dict) else {}
    task_texts = {str(t.get("label", "")) for t in (ac.get("open_tasks") or []) + (ac.get("done_tasks") or []) if isinstance(t, dict)}
    task_texts.update(str(s) for s in (ac.get("sections") or []))
    if w in task_texts:
        return True
    base = _strip_loc(w)
    if base and (repo / base).exists():
        return True
    return False


def validate_words_and_skills(state: dict, repo: Path | None = None) -> list[str]:
    """Validate narrative.vocabulary and narrative.skill_matches against plan caps and repo paths."""
    warnings: list[str] = []
    nar = state.get("narrative")
    if not isinstance(nar, dict):
        return warnings
    scan = state.get("scan") if isinstance(state.get("scan"), dict) else {}

    vocab = nar.get("vocabulary")
    if vocab is not None and not isinstance(vocab, list):
        warnings.append("narrative.vocabulary must be a list; skipping malformed value.")
    elif isinstance(vocab, list):
        if len(vocab) > 16:
            warnings.append(f"narrative.vocabulary has {len(vocab)} terms (max 16); trim to the sharpest terms.")
        for item in vocab:
            if not isinstance(item, dict):
                warnings.append("Skipping non-object item in narrative.vocabulary.")
                continue
            term = str(item.get("term") or "?").strip()
            for fld in ("meaning", "say"):
                if len(str(item.get(fld, "")).split()) > 20:
                    warnings.append(f"vocabulary '{term}' {fld} exceeds 20 words.")
            where = str(item.get("where") or "").strip()
            source = str(item.get("source") or "").strip()
            if not where:
                warnings.append(f"vocabulary '{term}' is missing 'where'.")
            elif repo is not None and not _where_exists(where, repo, scan):
                warnings.append(f"vocabulary '{term}' where path '{where}' does not exist in repo.")
            if not source:
                warnings.append(f"vocabulary '{term}' is missing 'source'.")
            elif repo is not None and not source.lower().startswith(("http://", "https://")):
                base = _strip_loc(source)
                if not base or not (repo / base).exists():
                    warnings.append(f"vocabulary '{term}' relative source '{source}' does not exist in repo.")

    matches = nar.get("skill_matches")
    if matches is not None and not isinstance(matches, list):
        warnings.append("narrative.skill_matches must be a list; skipping malformed value.")
    elif isinstance(matches, list):
        if len(matches) > 8:
            warnings.append(f"narrative.skill_matches has {len(matches)} items (max 8); keep only direct fits.")
        for item in matches:
            if not isinstance(item, dict):
                warnings.append("Skipping non-object item in narrative.skill_matches.")
                continue
            name = str(item.get("name") or "?").strip()
            kind = str(item.get("kind") or "").strip().lower()
            if kind not in VALID_SKILL_KINDS:
                warnings.append(f"skill_matches '{name}' has unknown kind '{kind}' (use repo, global, or gap).")
            if len(str(item.get("use_when", "")).split()) > 20:
                warnings.append(f"skill_matches '{name}' use_when exceeds 20 words.")
            if any(bit in name for bit in FORBIDDEN_PATH_BITS) or "/" in name or "\\" in name:
                warnings.append(f"skill_matches '{name}' must be a skill name only, not a path.")

    return warnings
