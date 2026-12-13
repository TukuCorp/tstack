"""End-to-end tests for scripts/shot.py with browse and a real browser (nothing mocked).

Run: python -X utf8 tests/test_shot.py   (from the skill directory; needs browse on PATH, connected
to a browser). Skips when browse is not installed or not connected.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SHOT = Path(__file__).resolve().parent.parent / "scripts" / "shot.py"

# The 2026-11 deck bug: a 900px-wide row pushes the language toggle off a phone screen,
# while a narrow desktop window still shows it.
BAD = ('<!doctype html><meta name="viewport" content="width=device-width">'
       '<body style="margin:0"><div style="width:900px">'
       '<button style="margin-left:700px">EN|VI</button></div>'
       '<button style="display:none">hidden</button></body>')
GOOD = ('<!doctype html><meta name="viewport" content="width=device-width">'
        '<body style="margin:0"><button>EN|VI</button><p>Fits on every screen.</p></body>')


def browse_ready():
    if not shutil.which("browse"):
        return False
    r = subprocess.run(["browse", "status", "--json"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=(os.name == "nt"))
    try:
        return json.loads(r.stdout or "{}").get("connected") is True
    except ValueError:
        return False


def run(target, out):
    return subprocess.run([sys.executable, "-X", "utf8", str(SHOT), str(target), "--out", str(out)],
                          capture_output=True, text=True, timeout=180)


@unittest.skipUnless(browse_ready(), "browse not installed or not connected")
class ShotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def page(self, name, html):
        p = self.tmp / name
        p.write_text(html, encoding="utf-8")
        return p

    def test_offscreen_toggle_on_phone_fails(self):
        r = run(self.page("bad.html", BAD), self.tmp / "out")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        phone = next(line for line in r.stdout.splitlines() if line.startswith("phone "))
        self.assertIn("EN|VI", phone)
        self.assertIn("overflow", phone)
        desktop = next(line for line in r.stdout.splitlines() if line.startswith("desktop "))
        self.assertIn("OK", desktop)
        self.assertNotIn("hidden", r.stdout)  # display:none controls are not reported

    def test_artifact_source_gets_publisher_skeleton(self):
        # Artifact sources have no viewport meta (the publisher adds it), so a phone lays them out
        # at 980px. --artifact wraps the file first and removes the wrapper afterwards.
        src = self.page("art.html", '<style>p{font-size:18px}</style><button>EN|VI</button><p>Fits.</p>')
        self.assertEqual(run(src, self.tmp / "raw").returncode, 1)
        r = subprocess.run([sys.executable, "-X", "utf8", str(SHOT), str(src), "--artifact",
                            "--out", str(self.tmp / "wrapped")], capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(p.name for p in self.tmp.glob("*.html")), ["art.html"])

    def test_fitting_page_passes_with_screenshots(self):
        out = self.tmp / "out"
        r = run(self.page("good.html", GOOD), out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pngs = sorted(p.name for p in out.glob("*.png"))
        self.assertEqual(pngs, ["desktop.png", "phone-landscape.png", "phone.png"])
        self.assertTrue(all((out / n).stat().st_size > 1000 for n in pngs))


class FallbackTest(unittest.TestCase):
    """browse is down: a stub that exits 1 stands in for it; the headless Chrome that takes over is real."""

    def test_browse_failure_still_gives_the_shots_and_the_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "browse.cmd").write_text("@echo The browser isn't answering 1>&2\n@exit /b 1\n", encoding="utf-8")
            stub = tmp / "browse"
            stub.write_text("#!/bin/sh\necho \"The browser isn't answering\" >&2\nexit 1\n", encoding="utf-8")
            stub.chmod(0o755)
            env = {**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ['PATH']}"}
            for name, html, code in (("good.html", GOOD, 0), ("bad.html", BAD, 1)):
                (tmp / name).write_text(html, encoding="utf-8")
                out = tmp / name[:-5]
                r = subprocess.run([sys.executable, "-X", "utf8", str(SHOT), str(tmp / name), "--full", "--out", str(out)],
                                   capture_output=True, text=True, timeout=180, env=env)
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn("headless Chrome", r.stderr)
                self.assertEqual(len(list(out.glob("*.png"))), 3)


if __name__ == "__main__":
    unittest.main()
