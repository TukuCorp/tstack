"""Golden tests for the horde scripts: real files in, exact files out (no mocks).

Run: python -X utf8 test_horde.py   (from this folder, or by path)
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]
ITEMS = "id\tname\n" + "".join(f"i{n:02d}\tCo {n}\n" for n in range(1, 13))
TEMPLATE = (
    "# Brief {{LANE}}\nInput {{SHARD_FILE}} ({{N_ITEMS}} items). Output {{OUT_FILE}}.\n"
    "Caller {{CALLER}}.\n{{REPORT_BACK}}\n"
)


def run(script, *args, cwd):
    p = subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPTS / script), *map(str, args)],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8",
    )
    return p.returncode, p.stdout, p.stderr


class ShardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.tmp.name)
        (self.d / "items.tsv").write_text(ITEMS, encoding="utf-8", newline="")
        (self.d / "tpl.md").write_text(TEMPLATE, encoding="utf-8", newline="")

    def tearDown(self):
        self.tmp.cleanup()

    def shard(self, *extra):
        return run("shard.py", "items.tsv", "--prefix", "px", "--out-dir", "_px",
                   "--caller", "t5", *extra, cwd=self.d)

    def test_balanced_contiguous_shards_keep_header(self):
        code, out, err = self.shard("--lanes", 5)
        self.assertEqual(code, 0, err)
        info = json.loads(out)
        self.assertEqual([l["items"] for l in info["lanes"]], [3, 3, 2, 2, 2])
        self.assertEqual(info["lanes"][0]["lane"], "px-s01")
        s1 = (self.d / "_px/shard-01.tsv").read_text(encoding="utf-8")
        self.assertEqual(s1, "id\tname\ni01\tCo 1\ni02\tCo 2\ni03\tCo 3\n")
        s5 = (self.d / "_px/shard-05.tsv").read_text(encoding="utf-8")
        self.assertEqual(s5, "id\tname\ni11\tCo 11\ni12\tCo 12\n")

    def test_default_lane_count_has_a_floor_of_five(self):
        code, out, err = self.shard()
        self.assertEqual(code, 0, err)
        self.assertEqual(len(json.loads(out)["lanes"]), 5)

    def test_refuses_fewer_than_five_or_more_than_ten_lanes(self):
        self.assertEqual(self.shard("--lanes", 4)[0], 2)
        self.assertEqual(self.shard("--lanes", 11)[0], 2)

    def test_refuses_more_lanes_than_items(self):
        (self.d / "items.tsv").write_text("id\n" + "a\nb\nc\n", encoding="utf-8", newline="")
        self.assertEqual(self.shard("--lanes", 5)[0], 2)

    def test_briefs_get_placeholders_filled(self):
        code, out, err = self.shard("--lanes", 5, "--brief", "tpl.md")
        self.assertEqual(code, 0, err)
        b = (self.d / "px-brief-s02.md").read_text(encoding="utf-8")
        self.assertIn("# Brief px-s02", b)
        self.assertIn("Input _px/shard-02.tsv (3 items). Output px-s02.tsv.", b)
        self.assertIn('hc send t5 "px-s02 finished: N rows, file px-s02.tsv"', b)
        self.assertNotIn("{{", b)

    def test_no_report_keeps_the_send_command_out_of_the_brief(self):
        self.shard("--lanes", 5, "--brief", "tpl.md", "--no-report")
        b = (self.d / "px-brief-s01.md").read_text(encoding="utf-8")
        self.assertNotIn("hc send", b)
        self.assertIn("Finish the output file, then stop.", b)


def shard_out(rows):
    head = "id\tlabel\turl\tdate\tname\n"
    return head + "".join("\t".join(r) + "\n" for r in rows)


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.tmp.name)
        (self.d / "items.tsv").write_text(ITEMS, encoding="utf-8", newline="")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, rows):
        (self.d / name).write_text(shard_out(rows), encoding="utf-8", newline="")

    def merge(self, *extra):
        return run("merge_shards.py", "--items", "items.tsv", "--prefix", "px", "--dir", ".",
                   "--out", "px-merged.tsv", "--report", "px-report.md", *extra, cwd=self.d)

    def test_clean_run_exits_zero_and_merges_in_item_order(self):
        self.write("px-s01.tsv", [(f"i{n:02d}", "VERIFIED", "http://a", "2026-12-01", f"Co {n}")
                                  for n in range(1, 7)])
        self.write("px-s02.tsv", [(f"i{n:02d}", "NOT FOUND", "", "", f"Co {n}")
                                  for n in range(7, 13)])
        code, out, err = self.merge()
        self.assertEqual(code, 0, out + err)
        lines = (self.d / "px-merged.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 13)
        self.assertTrue(lines[1].startswith("i01\tVERIFIED"))
        self.assertTrue(lines[12].startswith("i12\tNOT FOUND"))

    def test_flags_missing_unknown_duplicate_bad_label_and_no_evidence(self):
        self.write("px-s01.tsv", [
            ("i01", "VERIFIED", "http://a", "2026-12-01", "Co 1"),
            ("i02", "VERIFIED", "", "2026-12-01", "Co 2"),       # no url
            ("i03", "GREAT", "http://a", "2026-12-01", "Co 3"),  # bad label
            ("zzz", "CLAIMED", "http://a", "2026-12-01", "?"),   # unknown id
        ])
        self.write("px-s02.tsv", [
            ("i01", "PARTIAL", "http://b", "2026-12-01", "Co 1"),  # duplicate of i01
            ("i04", "CLAIMED", "http://c", "2026-12-01", "Co 4"),
        ])
        code, out, err = self.merge()
        self.assertEqual(code, 1)
        rep = (self.d / "px-report.md").read_text(encoding="utf-8")
        self.assertIn("missing (8): i05, i06, i07, i08, i09, i10, i11, i12", rep)
        self.assertIn("unknown (1): zzz", rep)
        self.assertIn("duplicate (1): i01", rep)
        self.assertIn("bad label (1): i03", rep)
        self.assertIn("no evidence (1): i02", rep)
        merged = (self.d / "px-merged.tsv").read_text(encoding="utf-8")
        self.assertIn("i01\tVERIFIED", merged)       # first occurrence kept
        self.assertNotIn("zzz", merged)

    def test_missing_required_column_is_reported(self):
        (self.d / "px-s01.tsv").write_text("id\tname\ni01\tCo 1\n", encoding="utf-8", newline="")
        code, out, err = self.merge()
        self.assertEqual(code, 1)
        self.assertIn("px-s01.tsv", (self.d / "px-report.md").read_text(encoding="utf-8"))

    def test_sample_is_seeded_and_per_shard(self):
        self.write("px-s01.tsv", [(f"i{n:02d}", "VERIFIED", "http://a", "2026-12-01", f"Co {n}")
                                  for n in range(1, 7)])
        self.write("px-s02.tsv", [(f"i{n:02d}", "PARTIAL", "http://a", "2026-12-01", f"Co {n}")
                                  for n in range(7, 13)])
        args = ("--sample", 2, "--seed", 7, "--sample-out", "px-sample.tsv")
        self.merge(*args)
        first = (self.d / "px-sample.tsv").read_text(encoding="utf-8")
        self.merge(*args)
        self.assertEqual(first, (self.d / "px-sample.tsv").read_text(encoding="utf-8"))
        rows = first.splitlines()[1:]
        self.assertEqual(len(rows), 4)
        self.assertEqual(sorted({r.split("\t")[-1] for r in rows}), ["px-s01", "px-s02"])


if __name__ == "__main__":
    unittest.main()
