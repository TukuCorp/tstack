"""Browser checks for the photo, chart, video and slide reels, plus what may be published (needs playwright + pillow).

    python -X utf8 tests/check_media.py [base-url]

Defaults to the local index.html. Exit 1 on any failure.
"""
import os
import re
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from serve import base_url, site_dir

ROOT = Path(__file__).resolve().parent.parent
SITE = site_dir()
BASE, _SERVER = base_url()
PHONE, DESKTOP = {"width": 393, "height": 852}, {"width": 1440, "height": 900}
REELS = ["proc", "bess", "banks", "ceba", "vn", "slides"]
# Names the owner keeps off the site: one case-sensitive regex in a private file, never in this public repo.
BANNED_FILE = Path(os.environ.get("SITE_BANNED_FILE") or ROOT.parent / "remote/.coop/personal-site/banned-names.txt")
if not BANNED_FILE.is_file():
    BANNED_FILE = ROOT.parent.parent / "remote/.coop/personal-site/banned-names.txt"
BANNED = BANNED_FILE.read_text(encoding="utf-8").strip() if BANNED_FILE.is_file() else None

failures = []


def check(ok, msg):
    if not ok:
        failures.append(msg)


def published_files():
    out = [SITE / "index.html"]
    for folder in ("assets", "media"):
        if (SITE / folder).is_dir():
            out.extend((SITE / folder).glob("*"))
    return [f for f in out if f.is_file()]


def static_checks():
    check(BANNED, f"no name list at {BANNED_FILE}, so the name sweep did not run")
    for f in published_files() + sorted((ROOT / "tests").glob("*.py")) if BANNED else []:
        check(not re.search(BANNED, f.name), f"kept-off name in file name {f.name}")
        if f.suffix in {".html", ".js", ".css", ".py"}:
            found = sorted(set(re.findall(BANNED, f.read_text(encoding="utf-8"))))
            check(not found, f"{f.name}: kept-off names {found}")
    for f in published_files():
        if f.suffix in {".webp", ".jpg", ".jpeg", ".png"}:
            with Image.open(f) as im:
                check(not im.getexif() and "exif" not in im.info and "xmp" not in im.info, f"{f.name}: carries metadata")
    media = list((SITE / "media").glob("*"))
    total = sum(f.stat().st_size for f in media)
    check(total < 12e6, f"media folder is {total / 1e6:.1f} MB (want under 12)")
    used = (SITE / "index.html").read_text(encoding="utf-8")
    if (SITE / "assets").is_dir():
        used += "".join(f.read_text(encoding="utf-8") for f in (SITE / "assets").glob("*.js"))
    for f in media:
        if not f.is_file():
            continue
        name = f.stem.removesuffix("-poster")
        if name.endswith("-640"):
            base = name[:-4].removesuffix("-poster")
            numbered = base.startswith(("so-", "slide-")) and base.split("-")[0] + "-" in used
            check(base in used or f"'{base}'" in used or numbered, f"media/{f.name} phone copy has no source reference")
            continue
        numbered = name.startswith(("so-", "slide-")) and name.split("-")[0] + "-" in used
        check(f"'{name}'" in used or f'"{name}"' in used or f"media/{f.name}" in used
              or f"'{f.name}'" in used or f'"{f.name}"' in used or numbered,
              f"media/{f.name} is published but nothing shows it")


VISIBLE_ITEM = """(id) => {
  const pane = document.getElementById('pane-' + id), body = pane.querySelector('.pane-body');
  const item = pane.querySelector('.reel-item:not([hidden])'), out = { problems: [] };
  if (!item) return { problems: ['no visible item'] };
  out.kind = item.dataset.kind;
  out.cap = (pane.querySelector('.reel-cap') || {}).textContent || '';
  const img = item.querySelector('img'), video = item.querySelector('video'), a = item.querySelector('a[href]');
  if (img) { out.src = img.getAttribute('src'); if (!img.naturalWidth) out.problems.push('image did not load ' + img.dataset.src); }
  if (video) {
    out.src = video.getAttribute('src');
    if (video.closest('.reel-item')) {
      if (video.getAttribute('preload') !== 'none') out.problems.push('reel video is not preload=none');
      if (!video.getAttribute('poster')) out.problems.push('reel video has no poster');
    } else if (video.readyState < 1) out.problems.push('video did not load');
  }
  if (a) { out.href = a.href; out.rel = a.rel; out.target = a.target; }
  if (!img && !video && !item.querySelector('svg')) out.problems.push('nothing to see');
  if (body.scrollHeight > body.clientHeight + 2) out.problems.push('scrolls by ' + (body.scrollHeight - body.clientHeight) + 'px');
  const box = item.getBoundingClientRect();
  if (box.height < 90 || box.width < 180) out.problems.push('too small ' + Math.round(box.width) + 'x' + Math.round(box.height));
  return out;
}"""


def walk_reel(page, pid, label):
    """Every item of one reel, stepping with its own button; returns what each showed."""
    pane = page.locator(f"#pane-{pid}")
    n = pane.locator(".reel-item").count()
    check(n >= 2, f"{label} {pid}: {n} reel items, want at least 2")
    pane.scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    seen = []
    for i in range(n):
        try:
            page.wait_for_function(
                """id => { const it = document.querySelector('#pane-' + id + ' .reel-item:not([hidden])');
                  const im = it && it.querySelector('img'), v = it && it.querySelector('video');
                  return it && (!im || im.complete && im.naturalWidth) && (!v || v.getAttribute('poster') || !v.hasAttribute('data-poster')) }""", arg=pid, timeout=5000)
        except Exception:
            pass
        shown = page.evaluate(VISIBLE_ITEM, pid)
        for p in shown["problems"]:
            check(False, f"{label} {pid} item {i + 1}: {p}")
        check(len(shown.get("cap", "")) > 3, f"{label} {pid} item {i + 1}: no caption")
        check(pane.locator(".reel-count").inner_text() == f"{i + 1}/{n}", f"{label} {pid}: counter wrong at {i + 1}")
        seen.append(shown)
        pane.locator('[data-reel-step="1"]').click()
    check(pane.locator(".reel-count").inner_text() == f"1/{n}", f"{label} {pid}: reel does not wrap around")
    return seen


def main():
    static_checks()
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:  # no bundled Chromium: use the installed Chrome
            browser = p.chromium.launch(channel="chrome")

        def fresh(viewport, query=""):
            ctx = browser.new_context(viewport=viewport, reduced_motion="reduce")
            page = ctx.new_page()
            page.set_default_timeout(4000)
            page.on("pageerror", lambda e: failures.append(f"JS error: {e}"))
            page.goto(BASE + query, timeout=30000)  # a cold browser can take several seconds
            page.wait_for_timeout(400)
            return ctx, page

        for label, vp in (("desktop", DESKTOP), ("phone", PHONE)):
            ctx, page = fresh(vp)
            try:
                first = page.evaluate("""[...document.querySelectorAll('[src^="media/"], [poster^="media/"]')]
                    .flatMap(e => [e.getAttribute('src'), e.getAttribute('poster')]).filter(s => s && s.startsWith('media/'))""")
                weight = sum((SITE / s).stat().st_size for s in set(first))
                check(weight < 3.5e6, f"{label}: first view pulls {weight / 1e6:.1f} MB of media (want under 3.5)")
                items = []
                for pid in REELS:
                    if not page.locator(f"#pane-{pid} .reel").count():
                        check(False, f"{label}: pane {pid} has no reel")
                        continue
                    items += [dict(x, pane=pid) for x in walk_reel(page, pid, label)]
                kinds = {k: [i for i in items if i.get("kind") == k] for k in ("photo", "chart", "video", "youtube", "slide")}
                check(len({i.get("src") for i in kinds["photo"]}) >= 18, f"{label}: {len(kinds['photo'])} photos, want 18+")
                check(len(kinds["chart"]) >= 9, f"{label}: {len(kinds['chart'])} charts and diagrams, want 9+")
                check(any(i["pane"] == "bess" for i in kinds["video"]), f"{label}: no battery pilot video")
                check(len(kinds["youtube"]) >= 4, f"{label}: {len(kinds['youtube'])} video links, want 4+")
                for i in kinds["youtube"]:
                    ok = (i.get("href", "").startswith("https://www.youtube.com/watch?v=") and "noopener" in i.get("rel", "")
                          and i.get("target") == "_blank" and (i.get("src") or "").startswith("media/yt-"))
                    check(ok, f"{label}: video link should open YouTube in a new tab with a local thumbnail: {i.get('href')}")
                check(len(kinds["slide"]) >= 4, f"{label}: {len(kinds['slide'])} slides, want 4+")
                check(page.locator("iframe").count() == 0, f"{label}: third-party frame on the page")

                reel = page.locator("#pane-ceba .reel")
                reel.focus()
                page.keyboard.press("ArrowRight")
                check(page.locator("#pane-ceba .reel-count").inner_text().startswith("2/"), f"{label}: arrow key does not step a reel")
                before = page.locator("#pane-ceba .reel-cap").inner_text()
                page.locator("#langBtn").click()
                check(page.locator("#pane-ceba .reel-count").inner_text().startswith("2/"), f"{label}: language switch lost the reel place")
                check(page.locator("#pane-ceba .reel-cap").inner_text() != before, f"{label}: reel caption did not translate")
                view = page.locator("#pane-proc .reel-view")
                view.scroll_into_view_if_needed()
                box = view.bounding_box()
                page.mouse.move(box["x"] + box["width"] * 0.8, box["y"] + box["height"] / 2)
                page.mouse.down()
                page.mouse.move(box["x"] + box["width"] * 0.2, box["y"] + box["height"] / 2, steps=5)
                page.mouse.up()
                check(page.locator("#pane-proc .reel-count").inner_text().startswith("2/"), f"{label}: swiping left does not step a reel")

                if label == "desktop":
                    page.locator('.nav-btn[data-space="shireoak"]').click()
                else:
                    page.locator("#spaceSelect").select_option("shireoak")
                page.wait_for_timeout(500)
                if page.locator("#pane-so-return .reel").count():
                    back = walk_reel(page, "so-return", label)
                    check(len(back) >= 4, f"{label}: {len(back)} return-visit photos, want 4")
                else:
                    check(False, f"{label}: Shire Oak return-visit pane missing")
            except Exception as e:  # one broken control should not hide the other viewport
                failures.append(f"{label}: {str(e).splitlines()[0]}")
            ctx.close()
        browser.close()

    for f in failures:
        print("FAIL", f)
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
