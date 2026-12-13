"""Screenshot a page on phone, phone-landscape and desktop, and flag layout that falls off-screen.

    python -X utf8 shot.py <url-or-html-file> [--out DIR] [--presets phone,phone-landscape,desktop] [--full]

Drives browse (anomalyco) in the user's real browser with device emulation (phone viewport, DPR,
touch and user agent), not a narrow desktop window: a narrow window reflows, a phone zooms out, so
off-screen controls only show up here. Local files are served over HTTP first, because browse refuses
file:// URLs.
Per preset it saves <out>/<preset>.png and prints one line: OK, or the problems found
(horizontal overflow, visible controls outside the screen). Exit 1 if any preset has problems.
Look at the PNGs too: the report catches overflow, not ugliness.
Uses browse's connected browser, one tab per preset, closed after. If browse fails (disconnected, busy, or a
full-page capture it can't stitch), the shot is retaken in headless Chrome, which has no logins.
For a claude.ai artifact, pass the local source file with --artifact (the live URL needs a login,
and the source lacks the doctype/viewport skeleton the publisher adds).
"""
import argparse
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/17.0 Mobile/15E148 Safari/604.1")
PIXEL = ("Mozilla/5.0 (Linux; Android 14; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 "
         "Mobile Safari/537.36")
# name -> screen width, height, device pixel ratio, mobile layout, user agent, touch
PRESETS = {
    "phone": (393, 852, 3, True, IPHONE, True),
    "phone-landscape": (852, 393, 3, True, IPHONE, True),
    "android": (412, 915, 2.625, True, PIXEL, True),
    "desktop": (1440, 900, 1, False, None, False),
}
DEFAULT = "phone,phone-landscape,desktop"
SKELETON = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'

# __W__ is the preset's screen width. A phone widens innerWidth to fit overflowing content,
# so measuring against innerWidth alone would hide the bug.
PROBE = r"""JSON.stringify((() => {
  const vw = Math.min(innerWidth, __W__);
  const sw = document.documentElement.scrollWidth;
  const sel = 'a[href],button,input,select,textarea,[role=button],[role=tab],[onclick]';
  const off = [];
  for (const el of document.querySelectorAll(sel)) {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) continue;
    if (r.right > vw + 1 || r.left < -1 || r.bottom < 0) {
      const label = (el.innerText || el.value || el.getAttribute('aria-label') || el.tagName).trim().slice(0, 30);
      off.push(`${el.tagName.toLowerCase()} "${label}" (${Math.round(r.left)}..${Math.round(r.right)}px)`);
    }
  }
  return {vw, sw, off};
})())"""

# Runs inside browse's execute: emulate the device, reload so the page lays out for it, screenshot,
# probe, then close the tab. __PROBE__ already carries the preset's width.
SCRIPT = """const emu = { viewport: { width: __W__, height: __H__, deviceScaleFactor: __DPR__, mobile: __MOBILE__ }, touch: __TOUCH__ };
if (__UA__) emu.userAgent = __UA__;
await page.goto(__URL__, { waitUntil: "load" });
try {
  await browse.emulate(emu);
  await page.reload({ waitUntil: "load" });
  await page.waitForTimeout(500);
  const png = files.path(__NAME__);
  await page.screenshot({ path: png, fullPage: __FULL__ });
  return { dir: files.dir, file: png, probe: JSON.parse(await page.evaluate(__PROBE__)) };
} finally {
  await page.close().catch(() => {});  // a tab that won't close must not lose the shot
}
"""


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # a screenshot run should not print HTTP noise
        pass


@contextlib.contextmanager
def serve(root):
    """Serve a folder over loopback HTTP; browse cannot open file:// URLs."""
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(root)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def run_browse(code, timeout=180):
    """Run one browse execute script and return its JSON result."""
    cli = shutil.which("browse")
    if not cli:
        raise RuntimeError("browse is not installed (npm install -g @opencode/browse)")
    fd, path = tempfile.mkstemp(suffix=".js", prefix="shot-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(code)
        r = subprocess.run([cli, "execute", "--file", path], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, shell=(os.name == "nt"))
    finally:
        os.unlink(path)
    text = f"{r.stdout or ''}\n{r.stderr or ''}"
    if r.returncode != 0:
        raise RuntimeError(f"browse execute failed: {text.strip()[:400]}")
    start = text.find("{")
    if start < 0:
        raise RuntimeError(f"browse execute returned no result: {text.strip()[:400]}")
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except ValueError as e:
        raise RuntimeError(f"browse execute returned unreadable result: {text.strip()[:400]}") from e


def headless_shot(url, preset, png, full):
    """Same shot and probe in headless Chrome. channel="chrome" because Playwright's own Chromium is often stale."""
    from playwright.sync_api import sync_playwright
    width, height, dpr, mobile, ua, touch = PRESETS[preset]
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        try:
            page = b.new_page(viewport={"width": width, "height": height}, device_scale_factor=dpr, is_mobile=mobile,
                              has_touch=touch, user_agent=ua)
            page.goto(url, wait_until="load")
            page.wait_for_timeout(500)
            page.screenshot(path=str(png), full_page=full)
            return json.loads(page.evaluate(PROBE.replace("__W__", str(width))))
        finally:
            b.close()


def shoot(url, preset, out, full):
    width, height, dpr, mobile, ua, touch = PRESETS[preset]
    code = (SCRIPT.replace("__URL__", json.dumps(url)).replace("__NAME__", json.dumps(f"{preset}.png"))
            .replace("__W__", str(width)).replace("__H__", str(height)).replace("__DPR__", str(dpr))
            .replace("__MOBILE__", "true" if mobile else "false").replace("__UA__", json.dumps(ua))
            .replace("__TOUCH__", "true" if touch else "false").replace("__FULL__", "true" if full else "false")
            .replace("__PROBE__", json.dumps(PROBE.replace("__W__", str(width)))))
    png = out / f"{preset}.png"
    try:
        res = run_browse(code)
        shutil.copyfile(res["file"], png)
        probe = res["probe"]
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"{preset}: browse failed, using headless Chrome (no logins): {str(e)[:160]}", file=sys.stderr)
        probe = headless_shot(url, preset, png, full)
    problems = []
    if probe["sw"] > probe["vw"] + 1:
        problems.append(f"horizontal overflow {probe['sw']}px > {probe['vw']}px screen")
    if probe["off"]:
        problems.append("off-screen: " + "; ".join(probe["off"][:8]))
    return probe["vw"], png, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target", help="URL or local HTML file")
    ap.add_argument("--out", help="output folder (default: a new temp folder)")
    ap.add_argument("--presets", default=DEFAULT, help=f"comma list from {', '.join(PRESETS)}")
    ap.add_argument("--full", action="store_true", help="full-page screenshots")
    ap.add_argument("--artifact", action="store_true",
                    help="local artifact source: wrap it in the publisher's doctype + viewport skeleton")
    a = ap.parse_args(argv)
    out = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="shot-"))
    out.mkdir(parents=True, exist_ok=True)
    wrapped = None
    if a.artifact:  # next to the source, so relative assets still resolve; removed below
        src = Path(a.target)
        wrapped = src.with_name(f".shot-{os.getpid()}.html")
        wrapped.write_text(SKELETON + src.read_text(encoding="utf-8"), encoding="utf-8")
    target = wrapped or Path(a.target)
    failed = False
    ctx = serve(target.parent) if target.exists() else contextlib.nullcontext()
    try:
        with ctx as base:
            url = f"{base}/{quote(target.name)}" if base else str(a.target)
            for preset in a.presets.split(","):
                preset = preset.strip()
                vw, png, problems = shoot(url, preset, out, a.full)
                failed |= bool(problems)
                print(f"{preset} ({vw}px): {'; '.join(problems) if problems else 'OK'} -> {png}")
    finally:
        if wrapped:
            wrapped.unlink(missing_ok=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
