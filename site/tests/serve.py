"""Small local HTTP helper for the browser checks: serves SITE_DIR (default site/dist)."""
import functools
import http.server
import io
import os
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def site_dir():
    return Path(os.environ.get("SITE_DIR") or (ROOT / "dist")).resolve()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_head(self):
        """Answer byte ranges as GitHub Pages does: browsers can't seek a clip without them."""
        path, asked = Path(self.translate_path(self.path)), re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if not asked or not path.is_file():
            return super().send_head()
        size, start = path.stat().st_size, int(asked[1])
        end = min(int(asked[2] or size - 1), size - 1)
        if start > end:
            return super().send_head()
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        return io.BytesIO(path.read_bytes()[start:end + 1])


def start_server(directory=None):
    directory = str(directory or site_dir())
    handler = functools.partial(QuietHandler, directory=directory)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def base_url(root=None, argv=None):
    """Base URL from the optional [base-url] argument, otherwise a server on SITE_DIR."""
    if len(sys.argv) > 1:
        return sys.argv[1], None
    server, url = start_server(site_dir())
    return url + "/", server
