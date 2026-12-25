"""First-load weight, cross-host request, console error and lazy-picture checks (needs playwright + pillow).

    python -X utf8 site/tests/check_weight.py [base-url]

Serves SITE_DIR (default site/dist) with gzip on, as GitHub Pages does. Exit 1 on any failure.
"""
import gzip
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = Path(os.environ.get("SITE_DIR") or (ROOT / "dist")).resolve()
PHONE = {"width": 390, "height": 844}
DESKTOP = {"width": 1440, "height": 900}
PHONE_BUDGET = 190 * 1024
PHONE_REQUESTS = 10
DESKTOP_BUDGET = 285 * 1024
GZIP_TYPES = {".html", ".css", ".js", ".json", ".svg", ".txt", ".xml"}
SPACES = ["allotrope", "shireoak", "erm", "thesis", "sidequest"]

log = []
log_lock = threading.Lock()


class GzipHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def do_GET(self):
        path = urlparse(self.path).path
        rel = path.lstrip("/") or "index.html"
        if rel.endswith("/"):
            rel += "index.html"
        file = (SITE / rel).resolve()
        if not file.is_file() or SITE not in file.parents:
            self.send_error(404)
            record(path, 0, "404")
            return
        body = file.read_bytes()
        ctype = self.guess_type(str(file))
        headers = [("Content-Type", ctype)]
        raw = file.suffix.lower() not in GZIP_TYPES
        if not raw and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            body = gzip.compress(body, 9)
            headers.append(("Content-Encoding", "gzip"))
        headers.append(("Content-Length", str(len(body))))
        headers.append(("Cache-Control", "no-store"))
        self.send_response(200)
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        record(path, len(body), "gzip" if len(headers) > 2 else "raw")

    def log_message(self, *args):
        pass


def record(path, size, how):
    with log_lock:
        log.append({"path": path, "bytes": size, "how": how})


def served():
    server = ThreadingHTTPServer(("127.0.0.1", 0), GzipHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


failures = []


def check(ok, msg):
    if not ok:
        failures.append(msg)


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    server = None
    if not base:
        if not (SITE / "index.html").is_file():
            print(f"FAIL no site at {SITE} (run site/build.py)")
            sys.exit(1)
        server, base = served()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")

        def first_load(label, viewport, dpr, budget, max_requests=None):
            with log_lock:
                log.clear()
            ctx = browser.new_context(viewport=viewport, device_scale_factor=dpr)
            page = ctx.new_page()
            page.set_default_timeout(30000)
            errors = []
            other = []
            host = urlparse(base).netloc
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: other.append(r.url)
                    if r.url.startswith(("http://", "https://")) and urlparse(r.url).netloc != host else None)
            page.goto(base + "/index.html", wait_until="load", timeout=30000)
            page.wait_for_timeout(4000)
            with log_lock:
                got = list(log)
            total = sum(x["bytes"] for x in got)
            print(f"{label}: {total / 1024:.1f} KB in {len(got)} requests")
            check(total <= budget, f"{label}: {total / 1024:.1f} KB over {budget / 1024:.0f} KB")
            if max_requests is not None:
                check(len(got) <= max_requests, f"{label}: {len(got)} requests over {max_requests}")
            check(not other, f"{label}: requests to another host {sorted(set(other))[:3]}")
            check(not errors, f"{label}: console error {errors[:2]}")

            for sid in SPACES:
                nav = page.locator(f'.nav-btn[data-space="{sid}"]')
                if nav.count() and nav.is_visible():
                    nav.click()
                else:
                    page.locator("#spaceSelect").select_option(sid)
                page.wait_for_timeout(900)
                missing = page.evaluate("""() => {
                    const vw = innerWidth, vh = innerHeight, out = [];
                    for (const pane of document.querySelectorAll('.pane:not([hidden])')) {
                        for (const el of pane.querySelectorAll('.pane-body img, .pane-body svg image')) {
                            if (el.closest('[hidden]')) continue;
                            const r = el.getBoundingClientRect();
                            if (!r.width || !r.height || r.bottom <= 0 || r.top >= vh || r.right <= 0 || r.left >= vw) continue;
                            if (el.tagName === 'IMG') {
                                if (!el.naturalWidth) out.push(pane.id + ' img ' + (el.dataset.src || el.getAttribute('src')));
                            } else if (el.hasAttribute('data-href') || !el.getAttribute('href')) {
                                out.push(pane.id + ' svg image ' + (el.dataset.href || 'no href'));
                            }
                        }
                    }
                    return out;
                }""")
                check(not missing, f"{label} {sid}: unloaded picture in view {missing[:3]}")
            ctx.close()

        first_load("phone 390x844@2", PHONE, 2, PHONE_BUDGET, PHONE_REQUESTS)
        first_load("desktop 1440x900", DESKTOP, 1, DESKTOP_BUDGET)
        browser.close()
    if server:
        server.shutdown()
    for f in failures:
        print("FAIL", f)
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
