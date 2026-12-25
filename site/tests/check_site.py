"""Browser checks for the site (needs playwright + pillow).

    python -X utf8 tests/check_site.py [base-url]

Defaults to the local index.html. Exit 1 on any failure.
"""
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from serve import base_url, site_dir

ROOT = Path(__file__).resolve().parent.parent
SITE = site_dir()
BASE, _SERVER = base_url()
DEFAULT_MODE = {"logging-glass": "dark", "tuitrix": "dark", "pokedev": "light",
                "vim98": "light", "diffablo": "dark"}
PHONE, DESKTOP = {"width": 393, "height": 852}, {"width": 1440, "height": 900}
# Text that must stay readable on every layout and mode.
TEXT = [".title-txt", "#configRow .chip[aria-pressed=false]", "#configRow .chip[aria-pressed=true]",
        ".nav-btn[aria-current=false] span", ".nav-btn[aria-current=true] span", ".side-sec-h", ".sub-btn[aria-current=false]",
        ".title-name", ".title-role", "#pane-proc .pane-title", "#pane-proc .viz-cap", "#pane-proc .pane-tag",
        "#pane-bess .viz-cap", "#reshapeBtn", "#stageStatus", ".status-foot > span", ".status-foot a"]
MIN_CONTRAST = 4.3  # AA is 4.5; small allowance for sampling over gradients

failures = []


def check(ok, msg):
    if not ok:
        failures.append(msg)


def lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def rgba(css):
    parts = [float(x) for x in css[css.index("(") + 1:css.index(")")].split(",")]
    return parts[:3], parts[3] if len(parts) > 3 else 1.0


def contrast_of(page, selector):
    """Text colour against the pixels actually painted behind it (text hidden, then sampled)."""
    el = page.locator(selector).first
    if el.count() == 0 or not el.is_visible():
        return None
    el.evaluate("e => e.scrollIntoView({block: 'center'})")  # clear of any fixed bottom bar
    color, alpha = rgba(el.evaluate("e => getComputedStyle(e).color"))
    box = el.bounding_box()
    hide = page.add_style_tag(content="*,*::before,*::after{color:transparent!important;text-shadow:none!important;"
                              "caret-color:transparent!important;transition:none!important;animation:none!important}")
    png = page.screenshot(clip=box)
    hide.evaluate("n => n.remove()")
    img = Image.open(io.BytesIO(png)).convert("RGB")
    px = sorted(img.getdata(), key=lum)
    bg = px[len(px) // 2]
    fg = [color[i] * alpha + bg[i] * (1 - alpha) for i in range(3)]
    return ratio(fg, bg)


def attr(page, name):
    return page.evaluate(f"document.documentElement.getAttribute('{name}')")


def main():
    for f in [SITE / "index.html", *((SITE / "assets").glob("*") if (SITE / "assets").is_dir() else [])]:
        text = f.read_text(encoding="utf-8").lower()
        check("omarchy" not in text and "tokyo-night" not in text, f"{f.name} still carries the removed omarchy layout or theme")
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
            page.goto(BASE + query)
            page.wait_for_timeout(150)
            return ctx, page

        # 1. One bar: layouts and dark/light on display inside the header, no tab strip, no agent list
        for name, vp, tallest in (("phone", PHONE, 112), ("desktop", DESKTOP, 66)):
            ctx, page = fresh(vp)
            check(page.locator(".top-chrome #configRow").count() == 1, f"{name}: layout controls are not inside the one bar")
            check(page.locator(".tab-strip, .config-row, .agent-row").count() == 0, f"{name}: a removed bar or list is back")
            h = page.locator(".top-chrome").evaluate("e => e.getBoundingClientRect().height")
            check(h <= tallest, f"{name}: header is {h:.0f}px tall, want one bar of at most {tallest}")
            gap = page.evaluate("""() => { const art = document.querySelector('.art-pokedex-top');
                const bar = art && getComputedStyle(art).display !== 'none' ? art : document.querySelector('.top-chrome');
                return document.getElementById('stageGrid').getBoundingClientRect().top - bar.getBoundingClientRect().bottom }""")
            check(gap <= 20, f"{name}: {gap:.0f}px between the bar and the panes")
            if name == "phone":
                for sel in ("#spaceSelect", "#layoutSelect", '#configRow [data-set-mode="dark"]', '#configRow [data-set-mode="light"]'):
                    check(page.locator(sel).is_visible(), f"phone: {sel} not visible on load")
            else:
                for layout in DEFAULT_MODE:
                    check(page.locator(f'#configRow [data-set-layout="{layout}"]').is_visible(), f"desktop: chip {layout} not visible")
            ctx.close()

        # 1b. Four career spaces; panes are mostly visual, load their media and fit without scrolling
        ctx, page = fresh(DESKTOP)
        names = page.locator(".nav-btn[data-space]").all_inner_texts()
        check([n.split()[1] for n in names] == ["Allotrope", "Shire", "ERM", "Master", "Sidequest"], f"spaces: {names}")
        for sid in ("allotrope", "shireoak", "erm", "thesis", "sidequest"):
            if not page.locator(f'.nav-btn[data-space="{sid}"]').count():
                check(False, f"space {sid} missing")
                continue
            page.locator(f'.nav-btn[data-space="{sid}"]').click()
            page.wait_for_timeout(700)
            bad = page.evaluate("""[...document.querySelectorAll('.pane:not([hidden])')].flatMap(e => {
                const id = e.id.slice(5), body = e.querySelector('.pane-body'), out = [];
                if (!body.querySelector('svg, img, video, canvas')) out.push(id + ': no visual');
                if (body.scrollHeight > body.clientHeight + 2) out.push(id + ': scrolls by ' + (body.scrollHeight - body.clientHeight) + 'px');
                if (body.innerText.length > 520) out.push(id + ': too much text (' + body.innerText.length + ')');
                // hidden reel items load only when shown; check_media.py steps through them
                body.querySelectorAll('img').forEach(i => { if (!i.closest('[hidden]') && !i.naturalWidth) out.push(id + ': image did not load ' + i.dataset.src) });
                body.querySelectorAll('video').forEach(v => {
                  if (v.closest('[hidden]')) return;
                  if (v.closest('.reel-item')) { if (!v.getAttribute('poster')) out.push(id + ': reel video has no poster'); }
                  else if (v.readyState < 1) out.push(id + ': video did not load');
                });
                body.querySelectorAll('canvas').forEach(c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
                  let n = 0; for (let i = 3; i < d.length; i += 40) if (d[i]) n++; if (n < 30) out.push(id + ': blank canvas') });
                return out })""")
            for b in bad:
                check(False, f"{sid} {b}")
        # Borrowed Shire Oak photos are shown with a visible link to where they came from
        page.locator('.nav-btn[data-space="shireoak"]').click()
        page.wait_for_timeout(500)
        shots = page.locator("#pane-so-photos img")
        check(shots.count() >= 4, f"shireoak: {shots.count()} site photos, want at least 4")
        credit = page.locator('#pane-so-photos .viz-cap a[href^="https://shireoakinternational.asia/"]')
        check(credit.count() == 1 and credit.is_visible(), "shireoak: no visible credit link under the photos")
        page.locator('.nav-btn[data-space="allotrope"]').click(timeout=3000) if page.locator(".nav-btn[data-space]").count() else None
        before = page.locator("#tiles").inner_text()
        page.locator("#langBtn").click()
        check(page.locator("#tiles").inner_text() != before, "VI toggle did not change the panes")
        ctx.close()

        ctx, page = fresh(DESKTOP, "?layout=omarchy")
        chips = page.locator("#configRow [data-set-layout]").evaluate_all("els => els.map(e => e.dataset.setLayout)")
        options = page.locator("#layoutSelect option").evaluate_all("els => els.map(e => e.value)")
        check(chips == list(DEFAULT_MODE) and options == list(DEFAULT_MODE), f"layout controls: {chips} / {options}")
        check(attr(page, "data-layout") == "logging-glass", f"an old omarchy link opens {attr(page, 'data-layout')}")
        ctx.close()

        # 2. Each layout opens in its best-fit mode
        for layout, mode in DEFAULT_MODE.items():
            ctx, page = fresh(DESKTOP, f"?layout={layout}")
            check(attr(page, "data-mode") == mode, f"{layout}: default mode {attr(page, 'data-mode')} != {mode}")
            ctx.close()

        # 3. A flipped mode is remembered per layout and survives reload
        ctx, page = fresh(DESKTOP)
        if page.locator('#configRow [data-set-mode="light"]').count():
            click = lambda s: page.locator(f"#configRow {s}").click()
            click('[data-set-mode="light"]')
            check(attr(page, "data-mode") == "light", "glass: light toggle did nothing")
            click('[data-set-layout="vim98"]')
            check(attr(page, "data-mode") == "light", "win98 should open light")
            click('[data-set-mode="dark"]')
            click('[data-set-layout="tuitrix"]')
            check(attr(page, "data-mode") == "dark", "tui should open dark")
            click('[data-set-layout="logging-glass"]')
            check(attr(page, "data-mode") == "light", "glass did not remember light")
            page.reload()
            check(attr(page, "data-mode") == "light", "mode lost on reload")
        else:
            check(False, "no dark/light control")
        ctx.close()

        # 4. Glass really is glass: translucent, blurred surfaces
        for mode in ("dark", "light"):
            ctx, page = fresh(DESKTOP, f"?layout=logging-glass&mode={mode}")
            for sel in (".top-inner", ".sidebar", "#pane-proc", ".status-foot"):
                if not page.locator(sel).count():
                    check(False, f"glass {mode}: {sel} missing")
                    continue
                st = page.locator(sel).first.evaluate(
                    "e => { const s = getComputedStyle(e); return [s.backgroundColor, s.backdropFilter, s.borderTopLeftRadius] }")
                _, a = rgba(st[0])
                check(0 < a <= 0.65, f"glass {mode}: {sel} background alpha {a} (want 0-0.65)")
                check("blur" in st[1], f"glass {mode}: {sel} has no backdrop blur")
                check(float(st[2].replace("px", "")) >= 12, f"glass {mode}: {sel} radius {st[2]}")
            ctx.close()

        # 5. Readable text and no sideways scroll on every layout and mode
        for layout in DEFAULT_MODE:
            for mode in ("dark", "light"):
                ctx, page = fresh(DESKTOP, f"?layout={layout}&mode={mode}")
                for sel in TEXT:
                    r = contrast_of(page, sel)
                    if r is not None:
                        check(r >= MIN_CONTRAST, f"{layout} {mode}: {sel} contrast {r:.1f}")
                ctx.close()
                for lang in ("en", "vi"):
                    ctx, page = fresh({"width": 360, "height": 780}, f"?layout={layout}&mode={mode}&lang={lang}")
                    page.locator("#reshapeBtn").click()
                    page.wait_for_timeout(200)
                    sw = page.evaluate("document.documentElement.scrollWidth")
                    wide = page.evaluate("""[...document.querySelectorAll('button')].filter(b => {
                        const r = b.getBoundingClientRect(); return r.width && (r.right > 361 || r.left < -1) }).length""")
                    check(sw <= 360 and not wide, f"{layout} {mode} {lang} 360px: scrollWidth {sw}, {wide} buttons off-screen")
                    ctx.close()
        browser.close()

    for f in failures:
        print("FAIL", f)
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
