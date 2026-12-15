"""nlm_report.py: the citation check, waiting on a run, and bad arguments (no network, no nlm login).

Run from anywhere:  python -m unittest discover -s <skill>/scripts/tests -v
"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

_SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "nlm_report.py"
_spec = importlib.util.spec_from_file_location("nlm_report", _SCRIPT)
nlm_report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nlm_report)

SOURCES = "1. One, [https://a.example](https://a.example)\n2. Two, [https://b.example](https://b.example)\n"


class Run:
    """A research run that reports the given statuses in order, then repeats the last one."""

    def __init__(self, *statuses):
        self.statuses = list(statuses)

    def poll_research(self, notebook):
        return {"status": self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]}


class Check(unittest.TestCase):
    def test_every_citation_has_a_source(self):
        self.assertIn("cited_sources=2", nlm_report.check("A [cite: 1]. B [cite: 1, 2].\n\n" + SOURCES))

    def test_numbered_link_in_the_body_is_not_a_source(self):
        with self.assertRaisesRegex(ValueError, r"\[3\]"):
            nlm_report.check("3. Step, see https://c.example [cite: 3]\n\nEnd.\n\n" + SOURCES)

    def test_no_citations(self):
        with self.assertRaisesRegex(ValueError, "no citations"):
            nlm_report.check("Text.\n\n" + SOURCES)


class Wait(unittest.TestCase):
    def wait(self, run, **kw):
        return nlm_report.wait(run, "nb", **{"max_seconds": 5, "start_seconds": 0, "poll_seconds": 0, **kw})["status"]

    def test_unfinished_run_is_waited_for(self):
        self.assertEqual(self.wait(Run("in_progress", "in_progress", "completed")), "completed")

    def test_missing_run_stops_at_once(self):
        self.assertEqual(self.wait(Run("no_research"), max_seconds=10**6), "no_research")

    def test_new_run_gets_time_to_appear(self):
        self.assertEqual(self.wait(Run("no_research", "in_progress", "completed"), start_seconds=5), "completed")

    def test_time_limit(self):
        self.assertEqual(self.wait(Run("in_progress"), max_seconds=0), "in_progress")


class Arguments(unittest.TestCase):
    def test_missing_prompt_file_stops_before_anything_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(_SCRIPT), "--profile", "no-such-profile", "--out", tmp + "/r.md",
                                "--prompt", tmp + "/missing.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("can't read --prompt", r.stderr)


if __name__ == "__main__":
    unittest.main()
