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
PURPLE = r"(#6366f1|#4f46e5|#8b5cf6|#7c3aed|#a855f7|#9333ea|#c084fc|indigo|violet|purple)"
# (name, regex, level, fix). Count-based rules are in slop() below.
SLOP = [
    ("purple-gradient", re.compile(r"gradient\([^;{}]*" + PURPLE + r"|\b(from|via|to)-(indigo|violet|purple)-\d", re.I),
     "fail", "one brand hue from the contract, flat fill"),
    ("filler-content", re.compile(r"lorem ipsum|\bAcme\b|John Doe|Jane Doe|placeholder\.com|via\.placeholder|picsum\.photos", re.I),
     "fail", "real content from the brief"),
    ("emoji-icons", re.compile(r"<(h[1-6]|button|li)\b[^>]*>\s*[\U0001F300-\U0001FAFF☀-➿]"),
     "fail", "inline SVG icons or plain text"),
    ("glass-panels", re.compile(r"backdrop-filter\s*:\s*blur", re.I), "warn", "solid surfaces; blur only for overlays"),
    # "Vibecoded" tells catalogued by slopstrap.mikelacher.com (read 2026-11-28).
    ("gradient-text", re.compile(r"background-clip\s*:\s*text", re.I), "warn", "solid text colour; one accent hue"),
    ("serif-accent-word", re.compile(r"Instrument[+ ]Serif|<h[1-3]\b[^>]*>[^<]*<(em|i|span)\b[^>]*serif", re.I),
     "warn", "one type family for headings; emphasis by weight or size, not a lone italic serif word"),
    ("ambient-orbs", re.compile(r"filter\s*:\s*blur\(\s*(?:[4-9]\d|\d{3,})px", re.I),
     "warn", "no blurred colour blobs; a flat background"),
    ("grid-bg", re.compile(r"linear-gradient\([^;{}]*1px[^;{}]*\)\s*,\s*linear-gradient\(\s*90deg[^;{}]*1px", re.I),
     "warn", "plain background; grids only where the content is a grid"),
    ("logo-marquee", re.compile(r"@keyframes\s+[\w-]+\s*\{[^@]*?translateX\(\s*-\d", re.I),
     "warn", "a static, sourced list of real customers, or nothing"),
    ("pulse-dot", re.compile(r"@keyframes\s+(pulse|ping|blink)\b", re.I),
     "warn", "show live status only when it reads a real source"),
    ("count-up", re.compile(r"IntersectionObserver[\s\S]{0,400}count|count\w*[\s\S]{0,400}IntersectionObserver", re.I),
     "warn", "print the number; cite where it comes from"),
    ("hype-badge", re.compile(r">\s*(AI[- ]POWERED|10X FASTER|MOST POPULAR|EARLY ACCESS|SOC ?2 TYPE|All Systems Operational"
                              r"|AI Engine Active|Now Live)\b", re.I),
     "warn", "cut the badge, or state the sourced fact it stands for"),
    ("external-assets", re.compile(r"<(script|link|img)\b[^>]*(src|href)=[\"']https?://(?!fonts\.(googleapis|gstatic)\.com)", re.I),
     "fail", "inline it; options must be self-contained"),
]
BIG_RADIUS = re.compile(r"border-radius\s*:\s*(\d+(?:\.\d+)?)(px|rem)", re.I)
TW_RADIUS = re.compile(r"\brounded-(2xl|3xl)\b")
SHADOW = re.compile(r"box-shadow\s*:\s*([^;}\"]+)", re.I)
DEV_TOGGLE = re.compile(r"data-design-dev")
LEFT_BORDER = re.compile(r"border-left(-width)?\s*:\s*[3-6]px", re.I)
FONT_TRIO = [re.compile(f, re.I) for f in (r"\bInter\b", r"JetBrains[+ ]Mono", r"(Instrument|Playfair|DM)[+ ]Serif")]
CONIC = re.compile(r"conic-gradient", re.I)
SPIN = re.compile(r"rotate\(\s*360deg|rotate\(\s*1turn", re.I)
TRAFFIC_LIGHTS = [re.compile(c, re.I) for c in (r"#ff5f5[67]", r"#ffbd2e|#febc2e", r"#27c93f|#28c840")]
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
    hits = []
    for name, rx, level, fix in SLOP:
        if rx.search(text):
            hits.append((level, f"{name} -> {fix}"))
    big = [m for m in BIG_RADIUS.finditer(text)
           if 16 <= float(m.group(1)) * (16 if m.group(2).lower() == "rem" else 1) < 999]
    if len(big) >= 4 or len(TW_RADIUS.findall(text)) >= 3:
        hits.append(("fail", "big-radius-everywhere -> one radius scale applied by role"))
    if len(LEFT_BORDER.findall(text)) >= 3:
        hits.append(("warn", "accent-left-border -> a heading or a full hairline border, not a coloured stripe on every card"))
    if all(f.search(text) for f in FONT_TRIO):
        hits.append(("warn", "font-trio -> fonts from the contract, not the Inter + display serif + JetBrains Mono default"))
    if CONIC.search(text) and SPIN.search(text):
        hits.append(("fail", "conic-beam -> a plain 1px border; no rotating gradient frames"))
    if all(c.search(text) for c in TRAFFIC_LIGHTS):
        hits.append(("warn", "fake-terminal -> a plain code block; no macOS window dots"))
    shadows = {s.strip().lower() for s in SHADOW.findall(text) if s.strip().lower() != "none"}
    if len(shadows) >= 5:
        hits.append(("warn", f"shadow-everything ({len(shadows)} distinct) -> elevation only where layering is real"))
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
