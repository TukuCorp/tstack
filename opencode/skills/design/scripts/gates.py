"""Gate every option of a /design run: slop lint, layout (overflow on phone + desktop), a11y (axe-core).

    python -X utf8 gates.py <run> [--only NAME] [--skip layout,a11y] [--surface web|slides|doc]

Writes <run>/gates.json ({option: {status, checks: {slop|layout|a11y: {status, detail}}}}) and
<run>/shots/<option>/*.png. Exit 1 if any option fails. Statuses: pass, warn, fail, skipped.
A check that cannot run (browse offline, no network for axe) is "skipped", never "pass".
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import shot

HERE = Path(__file__).resolve().parent
AXE = "https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js"


def _load_design_scan():
    """unslop owns the slop rules. It sits beside this skill (one folder higher in Hermes's category layout)."""
    for up in HERE.parents[1:4]:
        scripts = up / "unslop" / "scripts"
        if (scripts / "design_scan.py").is_file():
            sys.path.insert(0, str(scripts))
            import design_scan
            return design_scan
    sys.exit("gates: unslop/scripts/design_scan.py not found; install the unslop skill next to design")


design_scan = _load_design_scan()
# Mockup-only checks; the page-design rules live in unslop's design_scan.py.
EXTERNAL = re.compile(r"<(script|link|img)\b[^>]*(src|href)=[\"']https?://(?!fonts\.(googleapis|gstatic)\.com)", re.I)
DEV_TOGGLE = re.compile(r"data-design-dev")
BOX_PROBE = r"""JSON.stringify([...document.querySelectorAll('.slide,.page')].map((s,i)=>{
  const r=s.getBoundingClientRect(); let bad=0;
  for (const el of s.querySelectorAll('*')) { const e=el.getBoundingClientRect();
    if (e.width && (e.right>r.right+1 || e.bottom>r.bottom+1)) bad++; }
  return bad ? `${s.className} ${i+1}: ${bad} elements overflow` : '';
}).filter(Boolean))"""
AXE_PROBE = """(async()=>{await new Promise((res,rej)=>{const s=document.createElement('script');s.src='%s';
s.onload=res;s.onerror=()=>rej(new Error('axe load failed'));document.head.appendChild(s)});
const r=await axe.run(document,{resultTypes:['violations']});
return JSON.stringify(r.violations.filter(v=>['serious','critical'].includes(v.impact))
  .map(v=>v.id+' ('+v.impact+', '+v.nodes.length+')'))})()""" % AXE

# Runs inside browse's execute: set the viewport, reload so the page lays out for it, optionally
# screenshot, then evaluate __JS__ (a JSON-string expression) and close the tab.
PAGE_SCRIPT = """await page.goto(__URL__, { waitUntil: "load" });
try {
  await page.setViewportSize({ width: __W__, height: __H__ });
  await page.reload({ waitUntil: "load" });
  await page.waitForTimeout(__WAIT__);
  const png = __PNG__ ? files.path(__PNG__) : null;
  if (png) await page.screenshot({ path: png, fullPage: __FULL__ });
  return { result: await page.evaluate(__JS__), dir: files.dir, png };
} finally {
  await page.close();
}
"""


def slop(text):
    hits = [(h.level, f"{h.rule} -> {h.fix}") for h in design_scan.scan(text)]
    if EXTERNAL.search(text):
        hits.append(("fail", "external-assets -> inline it; options must be self-contained"))
    if not DEV_TOGGLE.search(text):
        hits.append(("warn", "no data-design-dev state toggle (Demo/Empty/One/Many/Long text)"))
    status = "fail" if any(l == "fail" for l, _ in hits) else "warn" if hits else "pass"
    return {"status": status, "detail": "; ".join(h for _, h in hits)}


def page_probe(html_file, js, *, width, height, out_png=None, full=False, wait=400):
    """Open the file in browse at a set viewport, optionally screenshot it, and return __JS__'s JSON."""
    with shot.serve(html_file.parent) as base:
        url = f"{base}/{quote(html_file.name)}"
        code = (PAGE_SCRIPT.replace("__URL__", json.dumps(url)).replace("__W__", str(width))
                .replace("__H__", str(height)).replace("__WAIT__", str(wait))
                .replace("__PNG__", json.dumps(out_png.name) if out_png else "null")
                .replace("__FULL__", "true" if full else "false").replace("__JS__", json.dumps(js)))
        res = shot.run_browse(code)
    if out_png and res.get("png"):
        shutil.copyfile(res["png"], out_png)
    result = res["result"]
    return json.loads(result) if isinstance(result, str) else result


def layout(html_file, out, surface, retried=False):
    if surface != "web":
        try:
            bad = page_probe(html_file, BOX_PROBE, width=2000, height=1200, out_png=out / "box.png", full=True)
        except Exception as e:  # noqa: BLE001 - report, never pass silently
            if retried:  # one retry: a cold relay or first-tab attach can time out
                return {"status": "skipped", "detail": f"browse: {str(e)[:300]}"}
            return layout(html_file, out, surface, retried=True)
        return {"status": "fail" if bad else "pass", "detail": "; ".join(bad[:6])}
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "shot.py"), str(html_file), "--out", str(out),
                        "--presets", "phone,desktop"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [ln for ln in r.stdout.splitlines() if "->" in ln]
    if (r.returncode not in (0, 1) or not lines) and not retried:  # first-tab attach can time out: retry once
        return layout(html_file, out, surface, retried=True)
    if r.returncode not in (0, 1) or not lines:
        return {"status": "skipped", "detail": (r.stderr or r.stdout).strip()[-300:]}
    bad = [ln.split(" -> ")[0] for ln in lines if not ln.split(" -> ")[0].endswith(": OK")]
    return {"status": "fail" if bad else "pass", "detail": "; ".join(bad)}


def a11y(html_file):
    # One retry: the first eval after a cold browser start sometimes drops the connection (eval run 2026-11-25).
    res = _a11y(html_file)
    return _a11y(html_file) if res["status"] == "skipped" else res


def _a11y(html_file):
    try:
        bad = page_probe(html_file, AXE_PROBE, width=1280, height=900, wait=300)
    except Exception as e:  # noqa: BLE001
        return {"status": "skipped", "detail": f"axe: {str(e)[:300]}"}
    return {"status": "fail" if bad else "pass", "detail": "; ".join(bad[:8])}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run")
    ap.add_argument("--only")
    ap.add_argument("--skip", default="", help="comma list of layout,a11y")
    ap.add_argument("--surface", choices=["web", "slides", "doc"], default="web")
    a = ap.parse_args(argv)
    run = Path(a.run)
    if not (run / "options").is_dir():
        sys.exit(f"gates: {run} has no options/ folder")
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    gates_file = run / "gates.json"
    try:
        results = json.loads(gates_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        results = {}
    files = sorted((run / "options").glob("*/index.html"))
    if a.only:
        files = [f for f in files if f.parent.name == a.only]
    if not files:
        sys.exit("gates: no options to check")
    failed = False
    for f in files:
        name, out = f.parent.name, run / "shots" / f.parent.name
        out.mkdir(parents=True, exist_ok=True)
        checks = {"slop": slop(f.read_text(encoding="utf-8", errors="replace"))}
        checks["layout"] = {"status": "skipped", "detail": "--skip"} if "layout" in skip else layout(f, out, a.surface)
        checks["a11y"] = {"status": "skipped", "detail": "--skip"} if "a11y" in skip else a11y(f)
        st = [c["status"] for c in checks.values()]
        status = "fail" if "fail" in st else "warn" if ("warn" in st or "skipped" in st) else "pass"
        failed |= status == "fail"
        results[name] = {"status": status, "checks": checks}
        print(f"{name}: {status}  " + "  ".join(f"{k}={v['status']}" + (f" ({v['detail']})" if v["detail"] else "")
                                               for k, v in checks.items()))
    gates_file.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
