"""Browser checks for the pane multiplexer across spaces (needs playwright).

    python -X utf8 tests/check_panes.py [base-url]

Defaults to the local index.html. Exit 1 on any failure.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from serve import base_url, site_dir

ROOT = Path(__file__).resolve().parent.parent
SITE = site_dir()
BASE, _SERVER = base_url()
LAYOUTS = ["logging-glass", "tuitrix", "pokedev", "vim98", "diffablo"]
PHONE, DESKTOP = {"width": 393, "height": 852}, {"width": 1440, "height": 900}
SPACES = {
    "allotrope": ["proc", "bess", "banks", "heat", "haiphong", "ceba", "vn", "slides"],
    "shireoak": ["so-portfolio", "so-delivery", "so-projects", "so-clients"],
    "erm": ["erm-video", "erm-field", "erm-dd", "erm-maps", "erm-scope"],
    "thesis": ["th-question", "th-screen", "th-topics", "th-figures", "th-corpus", "th-themes", "th-codes", "th-replication"],
    "sidequest": ["sq-dss-grid", "sq-tah-allotrope", "sq-tstack", "sq-grid-breaker", "sq-reopt-pysam", "sq-gta-2050"],
}
OPTIONAL = {"so-photos", "so-return"}  # appear once photos are supplied

failures = []


def check(ok, msg):
    if not ok:
        failures.append(msg)


def panes(page):
    """Visible panes as {id: (left, top, right, bottom)}."""
    return {k: tuple(v) for k, v in page.evaluate("""Object.fromEntries([...document.querySelectorAll('.pane')]
        .filter(e => !e.hidden).map(e => { const r = e.getBoundingClientRect();
        return [e.id.slice(5), [r.left, r.top + scrollY, r.right, r.bottom + scrollY]] }))""").items()}


def open_ids(page):
    return sorted(set(panes(page)) - OPTIONAL)


def focused(page):
    return page.evaluate("[...document.querySelectorAll('.pane.focused:not([hidden])')].map(e => e.id.slice(5)).join()")


def tool(page, name, action):
    page.locator(f'#pane-{name} [data-pane-act="{action}"]').click(timeout=3000)


def space(page, name):
    page.locator(f'.nav-btn[data-space="{name}"]').click(timeout=3000)
    page.wait_for_timeout(150)


def tiled(page, label):
    stage = page.locator("#stageGrid").evaluate("e => { const r = e.getBoundingClientRect(); return [r.left, r.top + scrollY, r.right, r.bottom + scrollY] }")
    boxes = panes(page)
    for k, (l, t, r, b) in boxes.items():
        check(l >= stage[0] - 1 and r <= stage[2] + 1 and t >= stage[1] - 1 and b <= stage[3] + 1,
              f"{label}: pane {k} outside the stage")
    names = list(boxes)
    for i, a in enumerate(names):
        for c in names[i + 1:]:
            x, y = boxes[a], boxes[c]
            check(min(x[2], y[2]) - max(x[0], y[0]) <= 0.5 or min(x[3], y[3]) - max(x[1], y[1]) <= 0.5,
                  f"{label}: panes {a} and {c} overlap")


def spaces_flow(page):
    for name, ids in SPACES.items():
        space(page, name)
        check(open_ids(page) == sorted(ids), f"{name}: want every project tiled, got {open_ids(page)}")
        tiled(page, name)
        boxes = panes(page)
        check(len({round(b[0]) for b in boxes.values()}) > 1 and len({round(b[1]) for b in boxes.values()}) > 1,
              f"{name}: panes should split both right and down")
        off = page.evaluate("""[...document.querySelectorAll('.pane:not([hidden]) :is([data-pane-act=right],[data-pane-act=down])')]
            .filter(b => !b.disabled).length""")
        check(off == 0, f"{name}: split should be off while every pane is open ({off} on)")


def pane_flow(page):
    space(page, "allotrope")
    tool(page, "bess", "close")
    tool(page, "banks", "close")
    check("bess" not in panes(page), "close did not remove the pane")
    tiled(page, "after close")
    tool(page, "proc", "down")  # one of two closed panes comes back, stacked under proc
    p = panes(page)
    back = focused(page)
    check(back in ("bess", "banks") and back in p, "split should reopen a closed pane and focus it")
    check(back in p and p[back][1] > p["proc"][3] - 1 and abs(p[back][0] - p["proc"][0]) < 2, "split down did not stack the panes")
    tool(page, "proc", "right")  # the last one back: the clean arrangement returns (check_shell.py compares it)

    saved = panes(page)
    tool(page, "banks", "zoom")
    check(list(panes(page)) == ["banks"], "zoom should show one pane")
    tool(page, "banks", "zoom")
    check(sorted(panes(page)) == sorted(saved), "unzoom did not restore the tiles")

    div = page.locator('.pane-divider[aria-orientation="horizontal"]').first
    div.focus()
    h = panes(page)["banks"][3]
    page.keyboard.press("ArrowDown")
    check(panes(page)["banks"][3] > h + 3, "arrow key does not move a focused border")

    space(page, "erm")
    tool(page, "erm-maps", "close")
    space(page, "allotrope")
    check(sorted(panes(page)) == sorted(saved), "switching spaces changed the Allotrope layout")
    page.reload()
    page.wait_for_timeout(300)
    check(sorted(panes(page)) == sorted(saved), "layout lost on reload")
    space(page, "erm")
    check("erm-maps" not in panes(page), "each space should remember its own closed panes")


def keys_flow(page):
    page.keyboard.press("Alt+3")
    check("erm-video" in panes(page), "Alt+3 did not open the third space")
    page.keyboard.press("Alt+1")
    page.locator("#pane-proc .pane-head").click()
    page.keyboard.press("Control+Shift+X")
    check("proc" not in panes(page), "Ctrl+Shift+X did not close")
    page.keyboard.press("Control+Shift+E")
    check("proc" in panes(page), "Ctrl+Shift+E did not split")
    start = focused(page)
    page.keyboard.press("Alt+L")
    check(focused(page) != start, "Alt+L did not move focus")
    page.keyboard.press("Control+Shift+Z")
    check(len(panes(page)) == 1, "Ctrl+Shift+Z did not zoom")


def main():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:  # no bundled Chromium: use the installed Chrome
            browser = p.chromium.launch(channel="chrome")

        def run(label, viewport, query, fn, init=None):
            ctx = browser.new_context(viewport=viewport, reduced_motion="reduce")
            if init:
                ctx.add_init_script(init)
            page = ctx.new_page()
            page.set_default_timeout(4000)
            page.on("pageerror", lambda e: failures.append(f"{label}: JS error: {e}"))
            page.goto(BASE + query)
            page.wait_for_timeout(300)
            try:
                fn(page)
            except Exception as e:  # a missing control should fail one flow, not hide the rest
                failures.append(f"{label}: {str(e).splitlines()[0]}")
            ctx.close()

        run("spaces", DESKTOP, "", spaces_flow)
        run("panes", DESKTOP, "", pane_flow)
        run("keys", DESKTOP, "", keys_flow)

        def old_state(page):
            check(open_ids(page) == sorted(SPACES["allotrope"]), f"old saved layout should fall back cleanly: {open_ids(page)}")

        run("old state", DESKTOP, "", old_state,
            "localStorage.setItem('tukucorp-site-v1', JSON.stringify({tree:{p:'work'}, focus:'work', zoom:true}))")
        # A tiling saved before panes were added must not hide the new ones
        run("older panes", DESKTOP, "", old_state,
            "localStorage.setItem('tukucorp-site-v1', JSON.stringify({spaces:{allotrope:{tree:{p:'proc'}, focus:'proc', zoom:false}}}))")

        for layout in LAYOUTS:
            def wide(page, layout=layout):
                for name in SPACES:
                    space(page, name)
                    tiled(page, f"{layout} desktop {name}")
                    for k, b in panes(page).items():
                        check(b[3] - b[1] >= 170 and b[2] - b[0] >= 220,
                              f"{layout} {name}: pane {k} is {b[2] - b[0]:.0f}x{b[3] - b[1]:.0f}")

            def phone(page, layout=layout):
                for name, ids in SPACES.items():
                    page.locator("#spaceSelect").select_option(name)
                    page.wait_for_timeout(150)
                    boxes = panes(page)
                    check(open_ids(page) == sorted(ids), f"{layout} phone {name}: panes {open_ids(page)}")
                    first = next(iter(boxes.values()))
                    check(all(abs(b[0] - first[0]) < 2 and abs(b[2] - first[2]) < 2 for b in boxes.values()),
                          f"{layout} phone {name}: panes are not stacked full width")
                    check(all(b[3] - b[1] >= 240 for k, b in boxes.items()),
                          f"{layout} phone {name}: a pane is too short")
                    tiled(page, f"{layout} phone {name}")
                    check(page.evaluate("document.documentElement.scrollWidth") <= 393, f"{layout} phone {name}: sideways scroll")

            run(f"{layout} desktop", DESKTOP, f"?layout={layout}", wide)
            run(f"{layout} phone", PHONE, f"?layout={layout}", phone)
        browser.close()

    for f in failures:
        print("FAIL", f)
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
