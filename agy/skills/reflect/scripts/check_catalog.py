#!/usr/bin/env python3
"""Deterministic Tier-1 (structural) + Tier-2 (description routing) catalog check for reflect.

Runs locally with stdlib only (Python 3.9+, safe under `python -I`).

Checks every installed SKILL.md from an audit `inventory.json` or one or more `--skills-dir`
directories for:
  - Tier 1 (structural): valid YAML frontmatter, `name` matching directory slug, and broken
    local `references/`, `scripts/`, or `scorers/` paths referenced in SKILL.md.
  - Tier 2 (routing): stemmed TF-IDF cosine collisions between skill descriptions and
    under-specified descriptions that lack trigger vocabulary.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

STOPWORDS = {
    "a", "an", "and", "any", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "has", "have", "how", "if", "in", "into", "is", "it", "its",
    "may", "more", "not", "of", "on", "only", "or", "other", "should", "skill",
    "such", "that", "the", "their", "them", "then", "this", "to", "use", "used",
    "user", "uses", "using", "want", "wants", "when", "where", "which", "who",
    "with", "work", "you", "your",
}

LOCAL_LINK_RE = re.compile(
    r"(?<![A-Za-z0-9_./:-])((?:references|scripts|scorers)/[A-Za-z0-9_./<>*{}$-]+)"
)
PLACEHOLDER_RE = re.compile(r"[<>*{}$]|\.\.")


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    """Extract top-level scalar/folded frontmatter keys and body without PyYAML."""
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return None, normalized
    end = normalized.find("\n---", 4)
    if end == -1:
        return None, normalized
    block = normalized[4:end]
    body = normalized[end + 4:].lstrip("\n")

    data: dict[str, str] = {}
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">", ">-", "|", "|-", ""):
            parts: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith(" ") or lines[i].startswith("\t") or lines[i] == ""):
                if lines[i].strip():
                    parts.append(lines[i].strip())
                i += 1
            data[key] = " ".join(parts).strip()
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        data[key] = val
        i += 1
    return data, body


def stem(token: str) -> str:
    """Lightweight suffix stripper so plural/gerund forms match without external deps."""
    if len(token) <= 3:
        return token
    for suffix in ("ation", "ment", "ness", "ing", "ies", "ied", "ed", "es", "ly", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix in ("ies", "ied"):
                return token[: -len(suffix)] + "y"
            return token[: -len(suffix)]
    return token


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [stem(w) for w in words if len(w) >= 2 and w not in STOPWORDS]


def find_local_links(body: str) -> list[str]:
    found: set[str] = set()
    for match in LOCAL_LINK_RE.finditer(body):
        rel = match.group(1).rstrip(".,;:)`'\"")
        if not rel or PLACEHOLDER_RE.search(rel):
            continue
        # Skip bare directory mentions like references/ or scripts/
        if rel.endswith("/"):
            continue
        found.add(rel)
    return sorted(found)


def check_skill_entries(
    entries: list[tuple[str, Path]],
    collision_threshold: float = 0.35,
    min_desc_chars: int = 40,
    min_desc_tokens: int = 6,
) -> dict:
    structural_issues: list[dict] = []
    weak_descriptions: list[dict] = []
    docs: dict[str, list[str]] = {}

    for slug, skill_md in sorted(entries, key=lambda item: item[0]):
        try:
            text = skill_md.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            structural_issues.append({
                "skill": slug,
                "path": str(skill_md),
                "kind": "unreadable",
                "detail": str(exc),
            })
            continue

        fm, body = parse_frontmatter(text)
        if fm is None:
            structural_issues.append({
                "skill": slug,
                "path": str(skill_md),
                "kind": "missing_frontmatter",
                "detail": "SKILL.md has no YAML frontmatter block",
            })
            continue

        fm_name = fm.get("name", "").strip()
        if not fm_name:
            structural_issues.append({
                "skill": slug,
                "path": str(skill_md),
                "kind": "missing_name",
                "detail": "frontmatter missing `name`",
            })
        elif fm_name != slug:
            structural_issues.append({
                "skill": slug,
                "path": str(skill_md),
                "kind": "name_mismatch",
                "detail": f"frontmatter name `{fm_name}` != directory `{slug}`",
            })

        desc = fm.get("description", "").strip()
        if not desc:
            structural_issues.append({
                "skill": slug,
                "path": str(skill_md),
                "kind": "missing_description",
                "detail": "frontmatter missing `description`",
            })
        else:
            tokens = tokenize(desc)
            docs[slug] = tokens
            if len(desc) < min_desc_chars or len(set(tokens)) < min_desc_tokens:
                weak_descriptions.append({
                    "skill": slug,
                    "path": str(skill_md),
                    "chars": len(desc),
                    "unique_tokens": len(set(tokens)),
                    "detail": "description is short or lacks distinct trigger vocabulary",
                })

        skill_dir = skill_md.parent
        for rel in find_local_links(body):
            if not (skill_dir / rel).exists():
                structural_issues.append({
                    "skill": slug,
                    "path": str(skill_md),
                    "kind": "broken_link",
                    "detail": rel,
                })

    # Tier 2: TF-IDF cosine similarity across skill descriptions.
    n_docs = len(docs)
    df: Counter[str] = Counter()
    for tokens in docs.values():
        df.update(set(tokens))

    vectors: dict[str, dict[str, float]] = {}
    norms: dict[str, float] = {}
    for slug, tokens in docs.items():
        if not tokens:
            vectors[slug] = {}
            norms[slug] = 0.0
            continue
        tf = Counter(tokens)
        vec = {
            tok: (count / len(tokens)) * (math.log((n_docs + 1) / (df[tok] + 1)) + 1.0)
            for tok, count in tf.items()
        }
        vectors[slug] = vec
        norms[slug] = math.sqrt(sum(v * v for v in vec.values()))

    collisions: list[dict] = []
    slugs = sorted(docs)
    for i, a in enumerate(slugs):
        na = norms[a]
        if na == 0.0:
            continue
        va = vectors[a]
        for b in slugs[i + 1:]:
            nb = norms[b]
            if nb == 0.0:
                continue
            vb = vectors[b]
            shared = set(va) & set(vb)
            if not shared:
                continue
            dot = sum(va[t] * vb[t] for t in shared)
            sim = dot / (na * nb)
            if sim >= collision_threshold:
                top_shared = sorted(shared, key=lambda t: va[t] * vb[t], reverse=True)[:5]
                collisions.append({
                    "skill_a": a,
                    "skill_b": b,
                    "similarity": round(sim, 3),
                    "shared_terms": top_shared,
                })

    collisions.sort(key=lambda c: c["similarity"], reverse=True)
    return {
        "skills_checked": len(entries),
        "collision_threshold": collision_threshold,
        "structural_issues": structural_issues,
        "description_collisions": collisions,
        "weak_descriptions": weak_descriptions,
    }


def check_skills_dir(root: Path, collision_threshold: float = 0.35) -> dict:
    entries: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for skill_md in sorted(root.rglob("SKILL.md")):
        if "__pycache__" in skill_md.parts or ".git" in skill_md.parts:
            continue
        slug = skill_md.parent.name
        if slug in seen:
            continue
        seen.add(slug)
        entries.append((slug, skill_md))
    return check_skill_entries(entries, collision_threshold=collision_threshold)


def load_entries_from_inventory(inventory_path: Path) -> list[tuple[str, Path]]:
    data = json.loads(inventory_path.read_text(encoding="utf-8"))
    entries: list[tuple[str, Path]] = []
    for item in data.get("skills", []):
        name = item.get("name")
        path = item.get("path")
        if name and path:
            entries.append((name, Path(path)))
    return entries


def format_text(report: dict) -> str:
    lines = [
        f"skills checked:         {report['skills_checked']}",
        f"structural issues:      {len(report['structural_issues'])}",
        f"description collisions: {len(report['description_collisions'])} (threshold >= {report['collision_threshold']})",
        f"weak descriptions:      {len(report['weak_descriptions'])}",
    ]
    if report["structural_issues"]:
        lines.append("\nStructural issues:")
        for i in report["structural_issues"]:
            lines.append(f"  - [{i['kind']}] {i['skill']}: {i['detail']}")
    if report["description_collisions"]:
        lines.append("\nDescription collisions:")
        for c in report["description_collisions"]:
            terms = ", ".join(c["shared_terms"])
            lines.append(f"  - {c['skill_a']} <-> {c['skill_b']} ({c['similarity']:.2f}): {terms}")
    if report["weak_descriptions"]:
        lines.append("\nWeak descriptions:")
        for w in report["weak_descriptions"]:
            lines.append(f"  - {w['skill']} ({w['chars']} chars, {w['unique_tokens']} tokens)")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, help="Path to collect_sessions.py inventory.json")
    parser.add_argument("--skills-dir", type=Path, action="append", default=[], help="Skills directory to scan")
    parser.add_argument("--threshold", type=float, default=0.35, help="TF-IDF cosine collision threshold (default 0.35)")
    parser.add_argument("--text", action="store_true", help="Print human-readable summary instead of JSON")
    args = parser.parse_args()

    entries: list[tuple[str, Path]] = []
    seen: set[str] = set()
    if args.inventory:
        for slug, path in load_entries_from_inventory(args.inventory):
            if slug not in seen:
                seen.add(slug)
                entries.append((slug, path))
    for d in args.skills_dir:
        if not d.is_dir():
            continue
        for skill_md in sorted(d.rglob("SKILL.md")):
            if "__pycache__" in skill_md.parts or ".git" in skill_md.parts:
                continue
            slug = skill_md.parent.name
            if slug not in seen:
                seen.add(slug)
                entries.append((slug, skill_md))

    if not entries and not args.inventory and not args.skills_dir:
        parser.error("provide --inventory or at least one --skills-dir")

    report = check_skill_entries(entries, collision_threshold=args.threshold)
    if args.text:
        print(format_text(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
