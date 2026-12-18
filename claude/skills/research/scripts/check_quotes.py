#!/usr/bin/env python3
"""Check that each source row's verbatim quote is on its page.

Lane rows and deep research reports are leads: before the brief cites a row, its "quote" has to be
on the page at its "url". This fetches every row of a ledger (or lane JSONL), strips the markup and
looks for the normalized quote. Statuses per row id:
  found        the whole quote is on the page
  partial      a run of at least half the quote's words is there; read the page before citing
  missing      not on the page (often a paywall or a JavaScript page); open it by hand or drop it
  pdf          the URL serves a PDF; check it by hand
  no-quote     the row has no quote to check
  not-fetched  the fetch failed (the error name follows)

Usage: python check_quotes.py --ledger <sources.jsonl> --out <quotes.json> [--workers 12] [--timeout 25]
Stdlib only. Run it with -I -X utf8, since it reads untrusted pages.
"""
import argparse
import collections
import concurrent.futures as cf
import html
import json
import re
import sys
import unicodedata
import urllib.request

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
_MAX_BYTES = 6_000_000


def norm(s):
    s = unicodedata.normalize("NFKD", html.unescape(s)).lower()
    return re.sub(r"[^a-z0-9.%]+", " ", s).strip()


def page_text(raw):
    t = raw.decode("utf-8", "replace")
    t = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", t)
    return norm(re.sub(r"<[^>]+>", " ", t))


def check(row, timeout):
    quote = (row.get("quote") or "").strip()
    if not quote:
        return "no-quote"
    try:
        req = urllib.request.Request(row["url"], headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(_MAX_BYTES)
    except Exception as e:  # any network or HTTP failure is a status, not a crash
        return "not-fetched " + type(e).__name__
    if raw[:5] == b"%PDF-":
        return "pdf"
    page, nq = page_text(raw), norm(quote)
    if nq in page:
        return "found"
    words = nq.split()
    k = max(6, len(words) // 2)
    if len(words) >= k and any(" ".join(words[i:i + k]) in page for i in range(0, len(words) - k + 1)):
        return "partial"
    return "missing"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True, help="sources.jsonl or a lane .jsonl")
    ap.add_argument("--out", required=True, help="JSON file: {row id: status}")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--timeout", type=float, default=25)
    a = ap.parse_args(argv)
    with open(a.ledger, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    rows = [r for r in rows if r.get("url")]
    with cf.ThreadPoolExecutor(max(1, a.workers)) as ex:
        res = dict(zip((r.get("id") or r["url"] for r in rows), ex.map(lambda r: check(r, a.timeout), rows)))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    counts = collections.Counter(v.split()[0] for v in res.values())
    print(" ".join(f"{k}={counts[k]}" for k in ("found", "partial", "missing", "pdf", "no-quote", "not-fetched")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
