"""Golden tests for scripts/design_scan.py: AI-default page design in, checked-in report out."""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
SCRIPT = HERE.parent / "scripts" / "design_scan.py"
FIXTURES = HERE / "fixtures"
sys.path.insert(0, str(SCRIPT.parent))
import design_scan  # noqa: E402

# Every rule the sloppy fixture must trip, so a regex that stops matching fails loudly here.
EXPECTED_IDS = {
    "overused-font", "cream-background", "oversized-display", "tight-tracking", "flat-type-scale",
    "purple-gradient", "monotonous-spacing", "neon-glow", "radial-halo", "border-plus-wide-shadow",
    "hard-offset-shadow", "repeating-stripes", "bounce-easing", "transition-all", "scale-from-zero",
    "glass-panels", "eyebrow", "headline-accent-word", "arrow-chrome", "numbered-section-labels",
    "uniform-reveal", "curved-accent-stripe",
}


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")


def test_sloppy_page_matches_golden_report():
    result = run(FIXTURES / "design.html")
    assert result.stdout == (FIXTURES / "design.expected.txt").read_text(encoding="utf-8")
    assert result.returncode == 1  # purple-gradient is a FAIL rule


def test_sloppy_page_trips_every_new_rule():
    assert {h.rule for h in design_scan.scan((FIXTURES / "design.html").read_text(encoding="utf-8"))} == EXPECTED_IDS


def test_clean_report_page_has_no_hits():
    # A plain report: uppercase table headers, a <time>, styles shown inside <pre><code>.
    result = run(FIXTURES / "clean.html")
    assert (result.returncode, result.stdout) == (0, "no design hits\n")


def test_waiver_silences_one_rule_and_is_reported(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("<!-- unslop-disable repeating-stripes: brand pattern from the client's style guide -->\n"
                    "<style>.s{background:repeating-linear-gradient(45deg,#eee 0 4px,#fff 4px 8px)}"
                    ".h{background-clip:text}</style>", encoding="utf-8")
    result = run(page)
    assert "repeating-stripes" not in result.stdout.split("waived")[0]
    assert "waived repeating-stripes: brand pattern from the client's style guide" in result.stdout
    assert "gradient-text" in result.stdout


def test_json_output_lists_hits():
    result = run(FIXTURES / "design.html", "--json")
    hits = json.loads(result.stdout)["hits"]
    assert {h["rule"] for h in hits} == EXPECTED_IDS
    assert all({"rule", "level", "line", "fix"} <= h.keys() for h in hits)


def test_large_page_scans_fast():
    # The 2026-12-05 pilot hung 30 s on an 84 KB artifact: a CSS regex was quadratic on brace-free HTML.
    page = "<style>p{color:#111}</style>" + "<p>Plain paragraph text with no braces at all.</p>\n" * 6000
    start = time.perf_counter()
    design_scan.scan(page)
    assert time.perf_counter() - start < 2


def test_rule_list_names_every_rule_once():
    result = run("--rules")
    ids = [ln.split()[0] for ln in result.stdout.splitlines()]
    assert len(ids) == len(set(ids)) and EXPECTED_IDS <= set(ids)
