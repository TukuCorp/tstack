"""Browser checks for the Sidequest space: six panes, a real contribution calendar, five repo visuals.

    python -X utf8 tests/check_sidequest.py [base-url]

Defaults to the local index.html. Exit 1 on any failure.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

from serve import base_url, site_dir

ROOT = Path(__file__).resolve().parent.parent
SITE = site_dir()
BASE, _SERVER = base_url()
PHONE, DESKTOP = {"width": 393, "height": 852}, {"width": 1440, "height": 900}
PANES = ["sq-dss-grid", "sq-tah-allotrope", "sq-tstack", "sq-grid-breaker", "sq-reopt-pysam", "sq-gta-2050"]

failures = []


def check(ok, msg):
    if not ok:
        failures.append(msg)


def day(d):
    return f"{d.day} {d:%b %Y}"


def main():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="chrome")

        def run(label, viewport):
            ctx = browser.new_context(viewport=viewport, reduced_motion="reduce")
            page = ctx.new_page()
            page.set_default_timeout(5000)
            page.on("pageerror", lambda e: failures.append(f"{label}: JS error: {e}"))
            broken = []
            page.on("response", lambda r: broken.append(r.url) if r.status >= 400 else None)
            page.goto(BASE + "?space=sidequest")
            page.wait_for_timeout(500)

            visible = page.evaluate("[...document.querySelectorAll('.pane:not([hidden])')].map(e => e.id.slice(5))")
            check(sorted(visible) == sorted(PANES), f"{label}: panes are {sorted(visible)}")

            for pid in PANES:
                pane = page.locator(f"#pane-{pid}")
                check(pane.is_visible(), f"{label}: {pid} is not tiled")
                check(page.evaluate(f"!!document.querySelector('#pane-{pid} .pane-body :is(svg, img, video, canvas)')"), f"{label}: {pid} has no visual")
                over = page.evaluate(f"(() => {{ const b = document.querySelector('#pane-{pid} .pane-body'); return b.scrollHeight - b.clientHeight }})()")
                check(over <= 2, f"{label}: {pid} body scrolls by {over}px")

            # The calendar: what is drawn has to match the data file, and the file has to match itself
            tah = page.evaluate("window.TAH")
            start, end = date.fromisoformat(tah["start"]), date.fromisoformat(tah["end"])
            span = (end - start).days + 1
            in_span = [c for w, days in tah["weeks"] for i, c in enumerate(days)
                       if start <= date.fromisoformat(w) + timedelta(days=i) <= end]
            check(len(in_span) == span == tah["spanDays"] <= 366, f"{label}: {len(in_span)} days of data for a {span}-day range")
            check(sum(in_span) == tah["total"] > 0, f"{label}: daily counts sum to {sum(in_span)}, total says {tah['total']}")
            cal = page.evaluate("""(() => {
                const grid = [...document.querySelectorAll('#pane-sq-tah-allotrope .sq-heat rect.sq-cell')].filter(r => !r.classList.contains('sq-leg'));
                const titles = grid.filter(r => r.querySelector('title')).map(r => r.querySelector('title').textContent);
                const vals = titles.map(s => Number((s.match(/: (\\d+) /) || [])[1] || 0));
                const bbox = grid.map(r => [+r.getAttribute('x'), +r.getAttribute('y'), +r.getAttribute('width'), +r.getAttribute('height')]);
                return { cells: grid.length, titled: titles.length, sum: vals.reduce((a, b) => a + b, 0), bbox };
            })()""")
            check(cal["cells"] == span, f"{label}: {cal['cells']} calendar days, want {span}")
            check(cal["titled"] == tah["activeDays"], f"{label}: {cal['titled']} active-day titles, want {tah['activeDays']}")
            check(cal["sum"] == tah["total"], f"{label}: calendar counts sum to {cal['sum']}, want {tah['total']}")
            check(all(x >= 0 and y >= 0 and x + w <= 302.01 and y + h <= 74.01 for x, y, w, h in cal["bbox"]), f"{label}: calendar cell outside the viewBox")
            months = page.locator("#pane-sq-tah-allotrope .sq-month").count()
            check(10 <= months <= 14, f"{label}: {months} month labels")
            clash = page.evaluate("""(() => { const b = [...document.querySelectorAll('#pane-sq-tah-allotrope .sq-month')].map(t => [t.textContent, t.getBBox()]);
                return b.slice(1).filter((m, i) => m[1].x < b[i][1].x + b[i][1].width + 1).map(m => m[0]) })()""")
            check(not clash, f"{label}: month labels overlap at {clash}")
            bars = page.locator("#pane-sq-tah-allotrope .sq-months rect.sq-bar").count()
            want_bars = (end.year - start.year) * 12 + end.month - start.month + 1
            check(bars == want_bars, f"{label}: {bars} monthly bars, want {want_bars}")
            text = page.locator("#pane-sq-tah-allotrope .pane-body").inner_text()
            for word in (f"{tah['total']:,}", str(tah["activeDays"]), str(tah["streak"]), day(start), day(end), "github.com/tah-allotrope"):
                check(word in text, f"{label}: tah heatmap text is missing {word!r}")
            link = page.locator('#pane-sq-tah-allotrope a[href="https://github.com/tah-allotrope"]')
            check(link.count() == 1 and link.get_attribute("target") == "_blank", f"{label}: tah profile link")

            # Default layout: pokedev on phone, logging-glass on desktop
            expected_layout = "pokedev" if label == "phone" else "logging-glass"
            actual_layout = page.evaluate("document.documentElement.getAttribute('data-layout')")
            check(actual_layout == expected_layout, f"{label}: default layout is {actual_layout!r}, want {expected_layout!r}")

            # The five repo panes: the real link, real numbers and real labels, one caption each
            repos = {
                "sq-dss-grid": ("https://github.com/TukuCorp/dss-grid", ["22 kV FEEDER", "0.95 p.u.", "OpenDSS", "20", "15"]),
                "sq-tstack": ("https://github.com/TukuCorp/tstack", ["24", "1,365", "112", "sync.py", "secret scan", "agy"]),
                "sq-grid-breaker": ("https://github.com/TukuCorp/grid-breaker", ["NY", "NI", "DK", "EU", "VN", "AS", "1976 Breakout", "Play"]),
                "sq-reopt-pysam": ("https://github.com/TukuCorp/reopt-pysam", ["DealConfig", "ONSITE · BTM", "OFFSITE · DPPA", "244", "VIETNAM LAYER"]),
                "sq-gta-2050": ("https://github.com/TukuCorp/gta-2050", ["gta serve", "7 MCP TOOLS", "pysam", "reopt-api", "opendss-hca", "6.9%", "8.0%", "RO-Crate"]),
            }
            for pid, (url, words) in repos.items():
                href = page.locator(f'#pane-{pid} a[href="{url}"]')
                check(href.count() >= 1 and href.first.get_attribute("target") == "_blank", f"{label}: {pid} repo link")
                body = page.locator(f"#pane-{pid} .pane-body").inner_text()
                for word in words:
                    check(word in body, f"{label}: {pid} is missing {word!r}")
                caps = page.locator(f"#pane-{pid} .viz-cap")
                check(caps.count() == 1, f"{label}: {pid} has {caps.count()} captions")
                check(len(caps.inner_text()) < 190, f"{label}: {pid} caption is too long")
            check(page.locator('#pane-sq-dss-grid svg image').count() == 1, f"{label}: dss-grid chart image missing")
            check(page.locator('#pane-sq-grid-breaker img').count() == 1 and page.locator('#pane-sq-grid-breaker video').count() == 1, f"{label}: grid-breaker art or clip missing")
            check(page.locator('#pane-sq-reopt-pysam svg image').count() == 1, f"{label}: reopt chart image missing")
            check(page.locator('#pane-sq-gta-2050 svg image').count() == 0, f"{label}: gta-2050 is drawn natively, no raster")
            page.locator('[data-gb-era="5"]').click()
            page.wait_for_timeout(1200)
            era = page.locator('.gb-era[aria-pressed="true"]')
            check(era.count() == 1 and era.get_attribute("data-gb-era") == "5", f"{label}: picking the last era does not move the clip there")
            outside = page.evaluate("""[...document.querySelectorAll('#pane-sq-tah-allotrope svg, #pane-sq-tstack svg, #pane-sq-dss-grid svg, #pane-sq-grid-breaker svg, #pane-sq-reopt-pysam svg, #pane-sq-gta-2050 svg')]
                .flatMap(svg => { const vb = svg.viewBox.baseVal; return [...svg.querySelectorAll('text')].flatMap(t => {
                    const b = t.getBBox(); return (b.x < -0.5 || b.y < -0.5 || b.x + b.width > vb.width + 0.5 || b.y + b.height > vb.height + 0.5) ? [t.textContent.trim()] : []; }) })""")
            check(not outside, f"{label}: text outside its diagram {outside[:3]}")
            check(not broken, f"{label}: broken requests {sorted(set(broken))[:3]}")
            check(page.evaluate("document.documentElement.scrollWidth") <= viewport["width"], f"{label}: sideways scroll")
            ctx.close()

        run("desktop", DESKTOP)
        run("phone", PHONE)
        browser.close()

    for f in failures:
        print("FAIL", f)
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
