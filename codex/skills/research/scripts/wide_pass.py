#!/usr/bin/env python3
"""wide_pass.py - deterministic quota-free wide pass for `/research --depth exhaustive`.

Executes the two keyless bucket backends without depending on the host environment's own
search/browse tools:
  - academia : OpenAlex (keyless HTTP; up to 200 works per call)
  - github   : `gh search repos` / `gh search code`

industry and web are not searched here: the host environment fills them with its own search tool
within its budget, appending to the SAME ledger.

It appends candidate rows to a JSONL ledger, deduping against whatever is already there, and prints a
JSON summary on stdout.

`--merge FILE` (repeatable) folds rows written by lane_rows.py into the ledger with the same
dedupe and id sequence, as `pass: "agentic"` candidates.

Stdlib only (urllib + subprocess). Safe to call repeatedly on the same ledger.

Example:
  python wide_pass.py \
    --ledger research/sources/2026-06-20_vietnam-power-market.sources.jsonl \
    --academia-target 62 \
    --academia-query "vietnam electricity tariff renewable" \
    --academia-query "vietnam direct power purchase agreement" \
    --github-target 62 \
    --github-repo-query "vietnam electricity tariff" \
    --github-code-query "EVN tariff"
"""
import argparse, json, os, re, subprocess, time, urllib.parse, urllib.request, urllib.error

# OpenAlex "polite pool" contact: sent only when the user sets OPENALEX_MAILTO (never a built-in address).
DEF_MAILTO = os.environ.get("OPENALEX_MAILTO", "")


_ARXIV_RE = re.compile(r"^(?:export\.)?arxiv\.org/(?:abs|pdf)/(.+?)(?:v\d+)?(?:\.pdf)?$")


def norm_url(u):
    """Dedup key: lowercase host+path without scheme, www, query, fragment, or trailing slash.
    DOIs (doi.org, dx.doi.org, `doi:` or bare `10.x/...`) become `doi.org/<doi>`; arXiv abs/pdf/
    version variants and arXiv DOIs (10.48550/arxiv.<id>) become `arxiv.org/abs/<id>`."""
    if not u:
        return ""
    u = u.strip().lower()
    u = re.sub(r"^doi:\s*", "", u)
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    u = re.sub(r"[?#].*$", "", u)
    u = re.sub(r"/+$", "", u)
    u = re.sub(r"^(?:dx\.)?doi\.org/", "", u)
    if re.match(r"^10\.\d{4,9}/", u):
        m = re.match(r"^10\.48550/arxiv\.(.+)$", u)
        return f"arxiv.org/abs/{m.group(1)}" if m else f"doi.org/{u}"
    m = _ARXIV_RE.match(u)
    if m:
        return f"arxiv.org/abs/{m.group(1)}"
    return u


def load_existing(path):
    """Return (seen_urls, max_counter_per_bucket) from an existing ledger."""
    seen, counters = set(), {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                seen.add(norm_url(row.get("url", "")))
                b = row.get("bucket", "")
                m = re.search(r"-(\d+)$", str(row.get("id", "")))
                if m:
                    counters[b] = max(counters.get(b, 0), int(m.group(1)))
    return seen, counters


def openalex(terms, mailto, per_page=200, timeout=30):
    q = urllib.parse.quote(terms)
    url = f"https://api.openalex.org/works?search={q}&per-page={per_page}"
    if mailto:
        url += "&mailto=" + urllib.parse.quote(mailto)
    req = urllib.request.Request(url, headers={"User-Agent": "research-wide-pass"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r).get("results", [])


def gh_search(kind, terms, limit, fields, timeout=60):
    try:
        out = subprocess.run(
            ["gh", "search", kind, terms, "--limit", str(limit), "--json", fields],
            capture_output=True, text=True, timeout=timeout)
        if out.returncode != 0:
            return [], (out.stderr or "").strip()[:200]
        return json.loads(out.stdout or "[]"), ""
    except FileNotFoundError:
        return [], "gh CLI not found on PATH"
    except Exception as e:  # noqa: BLE001
        return [], f"{type(e).__name__}: {e}"


BUCKETS = ("github", "academia", "industry", "web")
PROVISIONAL_TIER = {"github": 2, "academia": 3, "industry": 4, "web": 4}
_HTTP_URL = re.compile(r"^https?://[^\s/]+\.[^\s]+$")


def main():
    ap = argparse.ArgumentParser(
        description="Deterministic quota-free wide pass (academia, github; merges lane rows for all buckets).")
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--mailto", default=DEF_MAILTO)
    ap.add_argument("--oversample", type=float, default=1.5,
                    help="gather up to oversample*target per bucket (saturation slack)")
    ap.add_argument("--academia-target", type=int, default=0)
    ap.add_argument("--academia-query", action="append", default=[])
    ap.add_argument("--github-target", type=int, default=0)
    ap.add_argument("--github-repo-query", action="append", default=[])
    ap.add_argument("--github-code-query", action="append", default=[])
    ap.add_argument("--merge", action="append", default=[],
                    help="lane_rows.py output file to fold into the ledger (repeatable)")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.ledger)) or ".", exist_ok=True)
    seen, counters = load_existing(args.ledger)
    new_rows, errors = [], []

    def next_id(bucket):
        counters[bucket] = counters.get(bucket, 0) + 1
        return f"{bucket[:2]}-{counters[bucket]:03d}"

    def add(bucket, url, title, tier, signal, via, pass_="wide", hint=None, quote=None):
        k = norm_url(url)
        if not k or k in seen:
            return False
        seen.add(k)
        row = {"id": next_id(bucket), "bucket": bucket, "url": url, "title": (title or "")[:200],
               "tier": tier, "status": "candidate", "pass": pass_,
               "discovered_via": via, "signal": signal}
        if hint:
            row["hint"] = str(hint)[:300]
        if quote:
            row["quote"] = str(quote)[:500]
        new_rows.append(row)
        return True

    # ---- rows from agentic lanes (lane_rows.py), deduped like everything else ----
    merged = {}
    for path in args.merge:
        stats = {"added": 0, "duplicate": 0, "invalid": 0}
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except OSError as e:
            errors.append(f"merge [{path}]: {e}")
            lines = []
        for line in lines:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                stats["invalid"] += 1
                continue
            url, bucket = str(r.get("url", "")), r.get("bucket")
            if bucket not in BUCKETS or not _HTTP_URL.match(url):
                stats["invalid"] += 1
            elif add(bucket, url, r.get("title", ""), PROVISIONAL_TIER[bucket], {},
                     str(r.get("discovered_via", ""))[:200], pass_="agentic", hint=r.get("hint"), quote=r.get("quote")):
                stats["added"] += 1
            else:
                stats["duplicate"] += 1
        merged[path] = stats

    # ---- academia via OpenAlex (quota-free) ----
    a_cap = int(round(args.academia_target * args.oversample))
    a_count, per_query = 0, {}
    for terms in args.academia_query:
        if args.academia_target and a_count >= a_cap:
            break
        try:
            res = openalex(terms, args.mailto)
        except Exception as e:  # noqa: BLE001
            errors.append(f"openalex [{terms}]: {type(e).__name__}: {e}")
            res = []
        added = 0
        for w in res:
            if args.academia_target and a_count >= a_cap:
                break
            url = w.get("doi") or w.get("id") or ""
            oa = (w.get("open_access") or {}).get("is_oa", False)
            if add("academia", url, w.get("display_name"), 3,
                   {"year": w.get("publication_year"), "citations": w.get("cited_by_count", 0),
                    "oa": oa}, f'openalex search="{terms}"'):
                a_count += 1
                added += 1
        per_query[terms] = added
        time.sleep(0.3)

    # ---- github via gh ----
    g_cap = int(round(args.github_target * args.oversample))
    g_count = 0
    for terms in args.github_repo_query:
        if args.github_target and g_count >= g_cap:
            break
        rows, err = gh_search("repos", terms, 60,
                              "fullName,description,stargazersCount,updatedAt,url,license")
        if err:
            errors.append(f'gh repos [{terms}]: {err}')
        for r in rows:
            if args.github_target and g_count >= g_cap:
                break
            if add("github", r.get("url", ""), r.get("fullName", ""), 2,
                   {"stars": r.get("stargazersCount"), "updated": str(r.get("updatedAt"))[:7]},
                   f'gh search repos "{terms}"'):
                g_count += 1
        time.sleep(0.5)
    for terms in args.github_code_query:
        if args.github_target and g_count >= g_cap:
            break
        rows, err = gh_search("code", terms, 30, "repository,path,url")
        if err:
            errors.append(f'gh code [{terms}]: {err}')
        for r in rows:
            if args.github_target and g_count >= g_cap:
                break
            repo = (r.get("repository") or {}).get("fullName", "")
            if add("github", r.get("url", ""), f"{repo}:{r.get('path', '')}", 3, {},
                   f'gh search code "{terms}"'):
                g_count += 1
        time.sleep(0.5)

    with open(args.ledger, "a", encoding="utf-8") as f:
        for row in new_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    by_bucket = {}
    for r in new_rows:
        by_bucket[r["bucket"]] = by_bucket.get(r["bucket"], 0) + 1

    note = ("academia/github done. Fill industry + web with this environment's own search tool "
            "(<=8 queries/fetches each), appending to this same ledger.")

    print(json.dumps({
        "ledger": args.ledger,
        "new_rows": len(new_rows),
        "by_bucket": by_bucket,
        "academia_per_query": per_query,
        "targets": {"academia": args.academia_target, "github": args.github_target},
        "merged": merged,
        "errors": errors,
        "note": note,
    }, indent=2))


if __name__ == "__main__":
    main()
