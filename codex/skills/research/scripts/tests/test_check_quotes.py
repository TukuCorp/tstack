"""check_quotes.py: fetch each ledger row's page and look for its verbatim quote.

Real HTTP against a local server (no mocks): a ledger goes in, a status per row comes out.
Run from anywhere:  python -m unittest discover -s <skill>/scripts/tests -v
"""
import http.server
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest

_SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "check_quotes.py"

PAGES = {
    "/exact": b"<html><body><p>CATL has invested RMB&nbsp;5 billion,<br> adding <b>40 GWh</b> of capacity.</p></body></html>",
    "/partial": b"<html><body><p>Sodium-ion cells cost less than lithium iron phosphate cells at scale today.</p></body></html>",
    "/other": b"<html><body><p>Nothing relevant here.</p><script>var q='adding 40 GWh of capacity';</script></body></html>",
    "/doc.pdf": b"%PDF-1.7 binary",
}


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGES.get(self.path)
        self.send_response(200 if body else 404)
        self.end_headers()
        self.wfile.write(body or b"not found")

    def log_message(self, *a):
        pass


class CheckQuotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_statuses(self):
        b = self.base
        rows = [
            {"id": "a", "url": b + "/exact", "quote": "CATL has invested RMB 5 billion, adding 40 GWh of capacity."},
            {"id": "b", "url": b + "/partial", "quote": "Sodium-ion cells cost less than lithium iron phosphate cells at scale today, analysts at BNEF said in March."},
            {"id": "c", "url": b + "/other", "quote": "adding 40 GWh of capacity"},
            {"id": "d", "url": b + "/doc.pdf", "quote": "anything"},
            {"id": "e", "url": b + "/exact", "quote": ""},
            {"id": "f", "url": b + "/gone", "quote": "anything"},
        ]
        with tempfile.TemporaryDirectory() as d:
            led = pathlib.Path(d) / "x.sources.jsonl"
            out = pathlib.Path(d) / "x.quotes.json"
            led.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            p = subprocess.run([sys.executable, "-I", str(_SCRIPT), "--ledger", str(led), "--out", str(out)],
                               capture_output=True, text=True, encoding="utf-8", timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr)
            res = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(res["a"], "found")
        self.assertEqual(res["b"], "partial")
        self.assertEqual(res["c"], "missing")  # text inside <script> does not count
        self.assertEqual(res["d"], "pdf")
        self.assertEqual(res["e"], "no-quote")
        self.assertTrue(res["f"].startswith("not-fetched"), res["f"])
        self.assertIn("found=1", p.stdout)


if __name__ == "__main__":
    unittest.main()
