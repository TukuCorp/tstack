"""wide_pass.py run as a process: --merge of lane rows from lane_rows.py, and the removal of paid
web-search engines (no network).

Run from anywhere:  python -m unittest discover -s <skill>/scripts/tests -v
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

_SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "wide_pass.py"


def run(args, env=None):
    p = subprocess.run([sys.executable, "-I", str(_SCRIPT), *args], capture_output=True,
                       text=True, encoding="utf-8", env=env, timeout=600)
    if p.returncode != 0:
        raise AssertionError(p.stdout + p.stderr)
    return json.loads(p.stdout)


def rows(path):
    return [json.loads(line) for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()]


class Merge(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self._tmp.name)
        self.ledger = d / "ledger.jsonl"
        self.ledger.write_text(json.dumps({
            "id": "we-004", "bucket": "web", "url": "https://example.com/already", "title": "x",
            "tier": 4, "status": "candidate", "pass": "wide"}) + "\n", encoding="utf-8")
        self.worker = d / "w.rs1.jsonl"
        worker_rows = [
            {"bucket": "web", "url": "https://www.example.com/already/?utm_source=a", "title": "dup",
             "discovered_via": "rs1: q1", "hint": "h"},
            {"bucket": "web", "url": "https://example.com/new", "title": "New page",
             "discovered_via": "rs1: q2", "hint": "supports the latency claim",
             "quote": "Median latency fell from 410 ms to 180 ms."},
            {"bucket": "academia", "url": "https://arxiv.org/abs/2101.00001v2", "title": "Paper",
             "discovered_via": "rs1: q3", "hint": "original method"},
            {"bucket": "blogs", "url": "https://example.com/bad-bucket", "title": "b",
             "discovered_via": "rs1: q4", "hint": ""},
            {"bucket": "web", "url": "not a url", "title": "bad", "discovered_via": "rs1: q5"},
        ]
        self.worker.write_text("\n".join(json.dumps(r) for r in worker_rows) + "\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_merge_dedupes_validates_and_continues_ids(self):
        summary = run(["--ledger", str(self.ledger), "--merge", str(self.worker)])
        self.assertEqual(summary["merged"], {str(self.worker): {"added": 2, "duplicate": 1, "invalid": 2}})
        added = rows(self.ledger)[1:]
        self.assertEqual([r["id"] for r in added], ["we-005", "ac-001"])
        for r in added:
            self.assertEqual((r["status"], r["pass"]), ("candidate", "agentic"))
        self.assertEqual(added[0]["hint"], "supports the latency claim")
        self.assertEqual(added[0]["quote"], "Median latency fell from 410 ms to 180 ms.")
        self.assertNotIn("quote", added[1])
        self.assertEqual(added[0]["discovered_via"], "rs1: q2")
        self.assertEqual(added[0]["tier"], 4)
        self.assertEqual(added[1]["tier"], 3)

    def test_merge_twice_adds_nothing(self):
        run(["--ledger", str(self.ledger), "--merge", str(self.worker)])
        summary = run(["--ledger", str(self.ledger), "--merge", str(self.worker)])
        self.assertEqual(summary["merged"][str(self.worker)]["added"], 0)


class NoPaidSearchEngines(unittest.TestCase):
    # Paid web-search engines were removed: industry/web are filled by the host's own search tool.
    # Fake keys are set on purpose; the helper must neither accept industry/web queries nor call out.
    def test_industry_web_flags_rejected(self):
        env = dict(os.environ, FIRECRAWL_API_KEY="fc-fake", PERPLEXITY_API_KEY="pplx-fake")
        with tempfile.TemporaryDirectory() as d:
            for flag in ("--web-query", "--industry-query"):
                p = subprocess.run([sys.executable, "-I", str(_SCRIPT), "--ledger",
                                    str(pathlib.Path(d) / "l.jsonl"), flag, "x"],
                                   capture_output=True, text=True, env=env, timeout=60)
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)

    def test_summary_names_no_engine(self):
        with tempfile.TemporaryDirectory() as d:
            summary = run(["--ledger", str(pathlib.Path(d) / "l.jsonl")])
            dumped = json.dumps(summary).lower()
            self.assertNotIn("perplexity", dumped, summary)
            self.assertNotIn("firecrawl", dumped, summary)


if __name__ == "__main__":
    unittest.main()
