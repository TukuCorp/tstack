#!/usr/bin/env python3
"""Collect new X bookmarks and GitHub stars for reflect --social.

Inputs: X bookmark exports from scripts/x_bookmarks.js (--x-json, repeatable) and/or a
GitHub user's public star lists and recent stars, read through `gh api` (--gh-user).
Items already in the seen-state file are skipped, so each run handles only what is new.

Writes to --out:
  social-new.jsonl   one item per line: id, source, url, author, date, text, links, card, article (X only)
  social-digest.txt  one compact line per item, for triage
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_STATE = Path.home() / ".reflect-social" / "seen.json"

LIST_QUERY = """query($login:String!,$after:String){user(login:$login){lists(first:50){nodes{name slug
items(first:100,after:$after){pageInfo{hasNextPage endCursor}nodes{... on Repository{
nameWithOwner description url stargazerCount pushedAt}}}}}}}"""


def fail(msg):
    print(f"social_collect: {msg}", file=sys.stderr)
    sys.exit(2)


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def from_x(path):
    try:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        fail(f"cannot read X export {path}: {e}")
    if not isinstance(rows, list):
        fail(f"X export {path} is not a JSON list")
    items = []
    for r in rows:
        url = (r.get("url") or "").rstrip("/")
        m = re.search(r"/status/(\d+)", url)
        if not m:
            continue
        author = next((w for w in (r.get("user") or "").split() if w.startswith("@")), "")
        links = [link.split("?")[0] for link in r.get("links") or [] if "t.co/" not in link]
        items.append({"id": f"x:{m.group(1)}", "source": "x", "url": url, "author": author,
                      "date": (r.get("time") or "")[:10], "text": clean(r.get("text")),
                      "links": list(dict.fromkeys(links)), "card": clean(r.get("card")),
                      "article": bool(r.get("article"))})
    return items


def gh(args):
    try:
        p = subprocess.run(["gh", "api", *args], capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        fail("gh CLI not found; install it or pass only --x-json")
    if p.returncode != 0:
        fail(f"gh api {args[0]} failed: {p.stderr.strip()[:300]}")
    return p.stdout


def repo_item(repo, source, date=""):
    return {"id": f"gh:{repo['nameWithOwner']}", "source": source, "url": repo["url"], "author": "",
            "date": (date or repo.get("pushedAt") or "")[:10], "text": clean(repo.get("description")),
            "links": [], "card": f"{repo.get('stargazerCount', 0)} stars"}


def from_gh_lists(login, slugs):
    items, after, wanted = [], None, set(slugs)
    # Lists with more than 100 repos page through the items connection, one list at a time.
    while True:
        data = json.loads(gh(["graphql", "-f", f"query={LIST_QUERY}", "-F", f"login={login}"]
                             + (["-F", f"after={after}"] if after else [])))
        user = (data.get("data") or {}).get("user")
        if user is None:
            fail(f"GitHub user {login} not found")
        after = None
        for lst in user["lists"]["nodes"]:
            if wanted and lst["slug"] not in wanted:
                continue
            for repo in lst["items"]["nodes"]:
                if repo:
                    items.append(repo_item(repo, f"gh-list:{lst['slug']}"))
            page = lst["items"]["pageInfo"]
            if page["hasNextPage"] and len(wanted) == 1:
                after = page["endCursor"]
        if not after:
            return items


def from_gh_stars(login, limit):
    out = gh([f"users/{login}/starred?per_page={min(limit, 100)}", "-H", "Accept: application/vnd.github.star+json"])
    items = []
    for row in json.loads(out)[:limit]:
        r = row["repo"]
        repo = {"nameWithOwner": r["full_name"], "url": r["html_url"], "description": r.get("description"),
                "stargazerCount": r.get("stargazers_count", 0)}
        items.append(repo_item(repo, "gh-star", row.get("starred_at", "")))
    return items


def digest_line(i):
    line = f"{i['id']} {i['author'] or i['source']} {i['date']} | {i['text'][:700]}"
    if i["links"]:
        line += " | L: " + " ".join(i["links"])
    if i["card"]:
        line += f" | C: {i['card'][:120]}"
    if i.get("article"):
        line += " | X-ARTICLE: body not captured, open the post"
    return line


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--x-json", action="append", default=[], help="X bookmark export (repeatable)")
    ap.add_argument("--gh-user", help="GitHub login whose public star lists to read")
    ap.add_argument("--gh-list", action="append", default=[], help="star list slug (repeatable; default all lists)")
    ap.add_argument("--gh-stars", type=int, default=0, help="also read this many most recent stars")
    ap.add_argument("--state", type=Path, default=DEFAULT_STATE, help="seen-ids file")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--all", action="store_true", help="ignore the seen state (still records new ids)")
    ap.add_argument("--no-save", action="store_true", help="do not update the seen state")
    a = ap.parse_args()
    if not a.x_json and not a.gh_user:
        fail("give --x-json and/or --gh-user")

    items = [i for p in a.x_json for i in from_x(p)]
    if a.gh_user:
        items += from_gh_lists(a.gh_user, a.gh_list)
        if a.gh_stars:
            items += from_gh_stars(a.gh_user, a.gh_stars)

    seen = set()
    if a.state.exists():
        seen = set(json.loads(a.state.read_text(encoding="utf-8")).get("seen", []))
    new, ids = [], set()
    for i in items:
        if i["id"] in ids or (i["id"] in seen and not a.all):
            continue
        ids.add(i["id"])
        new.append(i)

    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "social-new.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in new), encoding="utf-8")
    (a.out / "social-digest.txt").write_text("".join(digest_line(i) + "\n" for i in new), encoding="utf-8")
    if not a.no_save:
        a.state.parent.mkdir(parents=True, exist_ok=True)
        a.state.write_text(json.dumps({"seen": sorted(seen | ids)}, indent=0), encoding="utf-8")
    print(f"collected={len(items)} new={len(new)} out={a.out}")


if __name__ == "__main__":
    main()
