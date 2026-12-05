"""Golden and CLI tests for render_plan.py. Run: python -X utf8 -m unittest discover -s <skill>/scripts/tests
Regenerate the golden file after an intended change: set UPDATE_GOLDEN=1 and rerun."""
import os
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "render_plan.py"
FIX = HERE / "fixtures"
SKILL = HERE.parents[1]
TEMPLATE = next(p for p in (SKILL / "assets/plan-template.md", SKILL / "templates/plan-template.md") if p.exists())
SOURCE_RE = re.compile(r'<script type="text/markdown" id="plan-source">\n(.*?)</script>', re.S)


def render(md_text, *extra):
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d, "p.md"), Path(d, "p.html")
        src.write_text(md_text, encoding="utf-8", newline="\n")
        r = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), str(src), "-o", str(out), *extra],
                           capture_output=True, text=True, encoding="utf-8")
        html = out.read_text(encoding="utf-8") if out.exists() else ""
        return r, html


class ScriptCollector(HTMLParser):
    """Tokenizes like a browser: script content ends at the first </script."""
    @classmethod
    def collect(cls, html):
        p = cls()
        p.scripts, p.cur = [], None
        p.feed(html)
        return p.scripts

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.cur = [dict(attrs).get("type"), ""]
            self.scripts.append(self.cur)

    def handle_data(self, data):
        if self.cur is not None:
            self.cur[1] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.cur = None


def embedded(html):
    m = SOURCE_RE.search(html)
    return m.group(1).replace("<\\/script", "</script").replace("<\\!--", "<!--") if m else None


class RenderPlanTests(unittest.TestCase):
    sample = (FIX / "sample-plan.md").read_text(encoding="utf-8")

    def test_golden_sample(self):
        r, html = render(self.sample)
        self.assertEqual(r.returncode, 0, r.stderr)
        golden = FIX / "sample-plan.expected.html"
        if os.environ.get("UPDATE_GOLDEN"):
            golden.write_text(html, encoding="utf-8", newline="\n")
        self.assertEqual(html, golden.read_text(encoding="utf-8"))

    def test_markdown_embedded_verbatim(self):
        _, html = render(self.sample)
        self.assertEqual(embedded(html), self.sample)

    def test_stats_and_graph(self):
        _, html = render(self.sample)
        for stat, value in (("phases", "3"), ("tasks", "6"), ("files", "9"), ("assumptions", "2")):
            self.assertRegex(html, rf'data-stat="{stat}"[^>]*>\s*<b>{value}</b>', stat)
        # PHASE-03 depends on both earlier phases: two edges end at it
        self.assertEqual(len(re.findall(r'<path class="edge" data-to="PHASE-03"', html)), 2)
        self.assertIn('data-level="e2e"', html)

    def test_script_close_tag_in_markdown_survives(self):
        md = self.sample.replace("Stream rows as CSV text", "Stream rows (not </script> tags) as CSV text")
        _, html = render(md)
        scripts = ScriptCollector.collect(html)
        # source, page JS, Mermaid loader: a stray close tag would split one and add a fourth
        self.assertEqual([s[0] for s in scripts], ["text/markdown", None, "module"])
        self.assertEqual(scripts[0][1][1:].replace("<\\/script", "</script").replace("<\\!--", "<!--"), md)

    def test_no_mermaid_no_cdn(self):
        md = re.sub(r"```mermaid.*?```\n", "", self.sample, flags=re.S)
        r, html = render(md)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("cdn.jsdelivr.net", html)
        _, with_mermaid = render(self.sample)
        self.assertIn("cdn.jsdelivr.net/npm/mermaid@11", with_mermaid)

    def test_unfilled_template_fails(self):
        r, _ = render(TEMPLATE.read_text(encoding="utf-8"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("{{", r.stderr)

    def test_placeholder_in_mermaid_fails_but_not_in_code(self):
        jinja = self.sample.replace("## Gotchas\n", "## Gotchas\n```html\n<p>{{ user.name }}</p>\n```\n")
        self.assertEqual(render(jinja)[0].returncode, 0)
        sketch = self.sample.replace("Q[queries.report_rows]", "{{A[existing part]}}")
        self.assertEqual(render(sketch)[0].returncode, 1)

    def test_free_form_plan_keeps_content_without_overview(self):
        md = "# Notes\n\n## Steps\n- first step\n\n## Detailed Phases\n### Milestone A\n- ship it\n"
        r, html = render(md)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('id="overview"', html)
        self.assertIn("ship it", SOURCE_RE.sub("", html))
        mixed = self.sample.replace("## Gotchas\n", "### Rollout notes\n- flip the flag on Monday\n\n## Gotchas\n")
        page = SOURCE_RE.sub("", render(mixed)[1])
        self.assertIn("flip the flag on Monday", page)
        self.assertEqual(page.count('<details class="phase"'), 3)

    def test_html_comments_stripped_from_page_not_source(self):
        md = self.sample.replace("## Gotchas\n", "## Gotchas\n<!-- author note -->\n")
        _, html = render(md)
        page = SOURCE_RE.sub("", html)
        self.assertNotIn("author note", page)
        self.assertEqual(embedded(html), md)


if __name__ == "__main__":
    unittest.main()
