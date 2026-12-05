"""Scan an HTML, CSS or JSX file for AI-default page design.

Usage: python -X utf8 design_scan.py FILE [--json]
       python -X utf8 design_scan.py --rules

Prints one line per rule that fires, sorted by line: line, FAIL or WARN, rule id and the fix.
Each rule reports once, at its first match. Rules about repetition fire only past a count, so
one stray hit stays quiet. Content inside <pre>, <code> and comments is not scanned.
Waive a rule for the file with <!-- unslop-disable RULE: reason --> or /* unslop-disable RULE: reason */.
Exits 1 when a FAIL rule fires, else 0. The design skill's gates.py imports scan() from here.
"""
import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

PURPLE = r"(#6366f1|#4f46e5|#8b5cf6|#7c3aed|#a855f7|#9333ea|#c084fc|indigo|violet|purple)"
# Template-default faces flagged when they are the first family named (after impeccable's overused-font list).
OVERUSED_FONTS = ("inter", "roboto", "open sans", "lato", "montserrat", "poppins", "dm sans", "fraunces",
                  "instrument sans", "instrument serif", "geist", "geist mono", "mona sans", "plus jakarta sans",
                  "space grotesk", "recoleta")


@dataclass(frozen=True)
class Hit:
    rule: str
    level: str  # "fail" or "warn"
    line: int
    fix: str


# --- parsing helpers -------------------------------------------------------------------------

# A selector starts only after a brace, semicolon or the region start; without that anchor the
# scan is quadratic on long brace-free HTML (30 s on an 84 KB page in the 2026-12-05 pilot).
BLOCK = re.compile(r"(?:(?<=[{};])|^)([^{};]*)\{([^{}]*)\}")
STYLE_EL = re.compile(r"(<style\b[^>]*>)(.*?)</style>", re.S | re.I)
INLINE_STYLE = re.compile(r"\bstyle\s*=\s*\"([^\"]*)\"", re.I)
DECL = re.compile(r"(-{0,2}[\w-]+)\s*:\s*([^;]+)")
CLASS_ATTR = re.compile(r"\bclass(?:Name)?\s*=\s*[\"']([^\"']*)[\"']", re.I)
HEX = re.compile(r"#([0-9a-f]{6}|[0-9a-f]{3})\b", re.I)
RGB = re.compile(r"rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)", re.I)
LENGTH = re.compile(r"(-?\d*\.?\d+)(px|rem|em)\b", re.I)
SHADOW_LENGTHS = re.compile(r"(-?\d*\.?\d+)(?:px)?\s+(-?\d*\.?\d+)(?:px)?\s+(\d*\.?\d+)(px)?")
WAIVER = re.compile(r"unslop-disable\s+([\w-]+)\s*:\s*(.+?)\s*(?:-->|\*/)")
CODE_SPAN = re.compile(r"<(pre|code)\b[^>]*>.*?</\1>|<!--.*?-->|/\*.*?\*/", re.S | re.I)


class Doc:
    """The scanned text with code and comments blanked (offsets kept), and its CSS rule blocks."""

    def __init__(self, raw):
        self.text = CODE_SPAN.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw)
        # (selector, [(prop, value, offset)]) for every innermost {...} block and every inline style.
        self.blocks = []
        # CSS lives in <style> elements; a file with none and no tags is a stylesheet.
        regions = [(m.start(2), m.group(2)) for m in STYLE_EL.finditer(self.text)]
        if not regions and not re.search(r"<[a-z]", self.text, re.I):
            regions = [(0, self.text)]
        for base, css in regions:
            for m in BLOCK.finditer(css):
                self.blocks.append((m.group(1).strip().lower(), self._decls(m.group(2), base + m.start(2))))
        for m in INLINE_STYLE.finditer(self.text):
            self.blocks.append(("[style]", self._decls(m.group(1), m.start(1))))

    @staticmethod
    def _decls(body, base):
        return [(d.group(1).lower(), d.group(2).strip().lower(), base + d.start()) for d in DECL.finditer(body)]

    def decls(self, prop_rx):
        rx = re.compile(prop_rx)
        return [(sel, v, off) for sel, ds in self.blocks for p, v, off in ds if rx.fullmatch(p)]

    def classes_used(self):
        """{class name: [offset of each element carrying it]}"""
        used = {}
        for m in CLASS_ATTR.finditer(self.text):
            for c in m.group(1).split():
                used.setdefault(c, []).append(m.start())
        return used


def px(value, unit):
    return float(value) * (16 if unit.lower() in ("rem", "em") else 1)


def rgb_of(color):
    m = HEX.fullmatch(color.strip()) if color.strip().startswith("#") else None
    if m:
        h = m.group(1)
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = RGB.match(color.strip())
    return tuple(int(x) for x in m.groups()) if m else None


def colors_in(value):
    found = [rgb_of(m.group(0)) for m in HEX.finditer(value)]
    found += [tuple(int(x) for x in m.groups()) for m in RGB.finditer(value)]
    return [c for c in found if c]


def chromatic(rgb):
    return max(rgb) - min(rgb) >= 90


def cream(rgb):
    r, g, b = rgb
    return min(rgb) >= 209 and r >= g >= b and 6 <= r - b <= 48


def first(rx, text, flags=re.I):
    m = re.search(rx, text, flags)
    return m.start() if m else None


# --- rules: each takes a Doc and returns the offset of its first match, or None ---------------

def regex_rule(rx, flags=re.I):
    return lambda d: first(rx, d.text, flags)


def big_radius(d):
    big = [off for _, v, off in d.decls(r"border-radius")
           for m in [LENGTH.match(v)] if m and 16 <= px(m.group(1), m.group(2)) < 999]
    tw = [m.start() for m in re.finditer(r"\brounded-(2xl|3xl)\b", d.text)]
    return big[0] if len(big) >= 4 else tw[0] if len(tw) >= 3 else None


def left_border(d):
    hits = [off for _, v, off in d.decls(r"border-left(-width)?") if re.match(r"[3-6]px", v)]
    return hits[0] if len(hits) >= 3 else None


def left_corners_round(props):
    """True if the top-left or bottom-left corner is rounded (border-radius shorthand: TL TR BR BL)."""
    def size(v):
        m = LENGTH.match(v)
        return float(m.group(1)) if m else 0.0
    corners = []
    if "border-radius" in props:
        vals = props["border-radius"].split("/")[0].split()
        tl_bl = {1: (0, 0), 2: (0, 1), 3: (0, 1), 4: (0, 3)}.get(len(vals))
        corners += [vals[i] for i in tl_bl] if tl_bl else []
    corners += [props[p] for p in ("border-top-left-radius", "border-bottom-left-radius") if p in props]
    return any(size(c) > 0 for c in corners)


def curved_stripe(d):
    """One coloured left stripe on a box with rounded left corners: the radius bends the stripe."""
    for _, ds in d.blocks:
        props = {p: v for p, v, _ in ds}
        offs = {p: off for p, _, off in ds}
        key = "border-left" if "border-left" in props else "border-left-width"
        if re.match(r"[2-8]px\b", props.get(key, "")) and left_corners_round(props):
            return offs[key]
    for cls, offs in d.classes_used().items():
        if re.fullmatch(r"border-l-(2|4|8)", cls):
            for m in CLASS_ATTR.finditer(d.text):
                if cls in m.group(1).split() and re.search(r"\brounded(-(?!none)\w+)?\b", m.group(1)):
                    return m.start()
    return None


def font_trio(d):
    rxs = (r"\bInter\b", r"JetBrains[+ ]Mono", r"(Instrument|Playfair|DM)[+ ]Serif")
    return first(rxs[0], d.text) if all(re.search(r, d.text, re.I) for r in rxs) else None


def conic_beam(d):
    if re.search(r"rotate\(\s*360deg|rotate\(\s*1turn", d.text, re.I):
        return first(r"conic-gradient", d.text)
    return None


def fake_terminal(d):
    dots = (r"#ff5f5[67]", r"#ffbd2e|#febc2e", r"#27c93f|#28c840")
    return first(dots[0], d.text) if all(re.search(c, d.text, re.I) for c in dots) else None


def shadow_everything(d):
    shadows = {}
    for _, v, off in d.decls(r"box-shadow"):
        if v != "none":
            shadows.setdefault(v, off)
    return min(shadows.values()) if len(shadows) >= 5 else None


def overused_font(d):
    names = "|".join(re.escape(f) for f in OVERUSED_FONTS)
    found = [off for _, v, off in d.decls(r"font-family")
             if re.fullmatch(rf"[\"']?({names})[\"']?", v.split(",")[0].strip())]
    for _, v, off in d.decls(r"font"):
        m = re.search(r"\d(?:px|rem|em|%)(?:/[\d.]+\w*)?\s+([^,]+)", v)
        if m and re.fullmatch(rf"[\"']?({names})[\"']?", m.group(1).strip()):
            found.append(off)
    for m in re.finditer(r"fonts\.googleapis\.com/css2?\?[^\"'\s>]*", d.text, re.I):
        if any(f.replace("+", " ").lower() in OVERUSED_FONTS for f in re.findall(r"family=([^:&]+)", m.group(0))):
            found.append(m.start())
    return min(found, default=None)


def cream_background(d):
    for sel, v, off in d.decls(r"background(-color)?|--[\w-]*(bg|background|paper|page|canvas|surface)[\w-]*"):
        if sel == "[style]" or re.search(r"\b(html|body|main)\b|:root", sel):
            if any(cream(c) for c in colors_in(v)):
                return off
    return first(r"<body\b[^>]*class=\"[^\"]*\bbg-(amber|orange|stone|yellow)-50\b", d.text)


def size_px(d, selector):
    for sel, ds in d.blocks:
        if selector in [s.strip() for s in sel.split(",")]:
            for p, v, off in ds:
                m = LENGTH.search(v) if p in ("font-size", "font") else None
                if m:
                    return px(m.group(1), m.group(2)), off
    return None


def oversized_display(d):
    h1 = size_px(d, "h1")
    if h1 and h1[0] >= 96:
        return h1[1]
    return first(r"<h1\b[^>]*class=\"[^\"]*\btext-(8|9)xl\b", d.text)


def tight_tracking(d):
    for _, v, off in d.decls(r"letter-spacing"):
        m = re.match(r"(-\d*\.?\d+)em", v)
        if m and float(m.group(1)) <= -0.06:
            return off
    return None


def flat_type_scale(d):
    body = size_px(d, "body") or (16.0, None)
    h2, h3 = size_px(d, "h2"), size_px(d, "h3")
    if h2 and h3 and max(h2[0], h3[0]) / body[0] < 1.2:
        return h2[1]
    return None


def eyebrow(d):
    classes = set()
    for sel, ds in d.blocks:
        props = {p: v for p, v, _ in ds}
        spacing = LENGTH.match(props.get("letter-spacing", ""))
        size = LENGTH.match(props.get("font-size", ""))
        if (props.get("text-transform") == "uppercase" and spacing and spacing.group(2) == "em"
                and float(spacing.group(1)) >= 0.08 and (not size or px(size.group(1), size.group(2)) <= 14)):
            classes |= set(re.findall(r"\.([\w-]+)", sel))
    for m in re.finditer(r"<(\w+)\b[^>]*class=\"([^\"]*)\"[^>]*>([^<]{1,60})</\1>\s*<h[1-3]\b", d.text):
        cls = set(m.group(2).split())
        tailwind = "uppercase" in cls and any(re.match(r"tracking-(wide|wider|widest|\[)", c) for c in cls)
        if (cls & classes or tailwind) and not re.match(r"\s*\d{4}\b", m.group(3)):
            return m.start()
    return None


def numbered_labels(d):
    found = list(re.finditer(r">\s*(0[1-9])\s*[./]?\s*</(?:span|div|p|small|b|strong|i)>\s*<h[2-4]\b", d.text))
    return found[0].start() if len({m.group(1) for m in found}) >= 2 else None


def neon_glow(d):
    for _, v, off in d.decls(r"(box|text)-shadow"):
        m = re.match(r"0(?:px)?\s+0(?:px)?\s+(\d*\.?\d+)px", v)
        if m and float(m.group(1)) > 4 and any(chromatic(c) for c in colors_in(v)):
            return off
    return None


def radial_halo(d):
    for m in re.finditer(r"radial-gradient\(([^;{}]*)", d.text, re.I):
        if "transparent" in m.group(1).lower() and any(chromatic(c) for c in colors_in(m.group(1))):
            return m.start()
    return None


def shadow_blur(v):
    m = SHADOW_LENGTHS.search(v)
    return (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None


def border_plus_wide_shadow(d):
    for _, ds in d.blocks:
        props = {p: (v, off) for p, v, off in ds}
        border = props.get("border") or props.get("border-width")
        shadow = props.get("box-shadow")
        if border and shadow and re.match(r"1px\b", border[0]):
            s = shadow_blur(shadow[0])
            if s and s[2] >= 32:
                return shadow[1]
    return None


def hard_offset_shadow(d):
    for _, v, off in d.decls(r"box-shadow"):
        s = shadow_blur(v)
        if s and 3 <= abs(s[0]) <= 12 and 3 <= abs(s[1]) <= 12 and s[2] == 0:
            return off
    return None


def bounce_easing(d):
    for m in re.finditer(r"cubic-bezier\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)", d.text):
        if not (0 <= float(m.group(2)) <= 1 and 0 <= float(m.group(4)) <= 1):
            return m.start()
    return first(r"\banimate-bounce\b", d.text)


def transition_all(d):
    found = [m.start() for m in re.finditer(r"transition\s*:\s*all\b|\btransition-all\b", d.text, re.I)]
    return found[0] if len(found) >= 2 else None


def uniform_reveal(d):
    reveal = set()
    for sel, ds in d.blocks:
        props = {p: v for p, v, _ in ds}
        if props.get("opacity") == "0" and re.search(r"translate(y|3d)\(", props.get("transform", "")):
            reveal |= set(re.findall(r"\.([\w-]+)", sel))
    used = d.classes_used()
    for c in reveal:
        if len(used.get(c, [])) >= 4:
            return used[c][0]
    for rx in (r"\bdata-aos\s*=", r"\b(animate-fade-in-up|fade-in-up|fadeInUp)\b"):
        found = [m.start() for m in re.finditer(rx, d.text)]
        if len(found) >= 4:
            return found[0]
    return None


def arrow_chrome(d):
    found = [m.start() for m in re.finditer(r"(→|&rarr;|&#8594;)\s*</(a|button)>", d.text, re.I)]
    return found[0] if len(found) >= 2 else None


def monotonous_spacing(d):
    values = []
    for _, v, off in d.decls(r"padding(-\w+)?|margin(-\w+)?|gap|row-gap|column-gap"):
        for m in LENGTH.finditer(v):
            n = round(px(m.group(1), m.group(2)) / 4) * 4
            if n:
                values.append((n, off))
    if len(values) < 10:
        return None
    counts = {}
    for n, _ in values:
        counts[n] = counts.get(n, 0) + 1
    if len(counts) <= 3 and max(counts.values()) / len(values) > 0.6:
        return values[0][1]
    return None


# (id, level, fix, check). Rows down to hype-badge moved here from the design skill's gates.py.
RULES = [
    ("purple-gradient", "fail", "one brand hue, flat fill",
     regex_rule(r"gradient\([^;{}]*" + PURPLE + r"|\b(from|via|to)-(indigo|violet|purple)-\d")),
    ("filler-content", "fail", "real content from the brief",
     regex_rule(r"lorem ipsum|\bAcme\b|John Doe|Jane Doe|placeholder\.com|via\.placeholder|picsum\.photos")),
    ("emoji-icons", "fail", "inline SVG icons or plain text",
     regex_rule(r"<(h[1-6]|button|li)\b[^>]*>\s*[\U0001F300-\U0001FAFF☀-➿]", 0)),
    ("big-radius-everywhere", "fail", "one radius scale applied by role", big_radius),
    ("conic-beam", "fail", "a plain 1px border; no rotating gradient frames", conic_beam),
    # A user flagged this one from a post by dex (@dexhorthy) on X (2026-12-05): it fires on a single box.
    ("curved-accent-stripe", "fail", "no stripe on a rounded box; use a full hairline border, a heading or nothing",
     curved_stripe),
    ("glass-panels", "warn", "solid surfaces; blur only for overlays", regex_rule(r"backdrop-filter\s*:\s*blur")),
    ("gradient-text", "warn", "solid text colour; one accent hue", regex_rule(r"background-clip\s*:\s*text")),
    ("serif-accent-word", "warn", "one type family for headings; emphasis by weight or size, not a lone italic serif word",
     regex_rule(r"Instrument[+ ]Serif|<h[1-3]\b[^>]*>[^<]*<(em|i|span)\b[^>]*serif")),
    ("ambient-orbs", "warn", "no blurred colour blobs; a flat background",
     regex_rule(r"filter\s*:\s*blur\(\s*(?:[4-9]\d|\d{3,})px")),
    ("grid-bg", "warn", "plain background; grids only where the content is a grid",
     regex_rule(r"linear-gradient\([^;{}]*1px[^;{}]*\)\s*,\s*linear-gradient\(\s*90deg[^;{}]*1px")),
    ("logo-marquee", "warn", "a static, sourced list of real customers, or nothing",
     regex_rule(r"@keyframes\s+[\w-]+\s*\{[^@]*?translateX\(\s*-\d")),
    ("pulse-dot", "warn", "show live status only when it reads a real source",
     regex_rule(r"@keyframes\s+(pulse|ping|blink)\b")),
    ("count-up", "warn", "print the number; cite where it comes from",
     regex_rule(r"IntersectionObserver[\s\S]{0,400}count|count\w*[\s\S]{0,400}IntersectionObserver")),
    ("hype-badge", "warn", "cut the badge, or state the sourced fact it stands for",
     regex_rule(r">\s*(AI[- ]POWERED|10X FASTER|MOST POPULAR|EARLY ACCESS|SOC ?2 TYPE|All Systems Operational"
                r"|AI Engine Active|Now Live)\b")),
    ("accent-left-border", "warn", "a heading or a full hairline border, not a coloured stripe on every card",
     left_border),
    ("font-trio", "warn", "fonts from the brief, not the Inter + display serif + JetBrains Mono default", font_trio),
    ("fake-terminal", "warn", "a plain code block; no macOS window dots", fake_terminal),
    ("shadow-everything", "warn", "elevation only where layering is real", shadow_everything),
    # Rules below draw on pbakaus/impeccable, anthropics frontend-design, emilkowalski and addyosmani skills.
    ("overused-font", "warn", "a face chosen for the subject or the house style, not a template default",
     overused_font),
    ("cream-background", "warn", "the page colour from the brief or house palette, not default cream",
     cream_background),
    ("oversized-display", "warn", "a headline that fits the content; display type under 6rem", oversized_display),
    ("tight-tracking", "warn", "letter-spacing no tighter than -0.04em", tight_tracking),
    ("flat-type-scale", "warn", "headings at least 1.25x the body size, with clear steps", flat_type_scale),
    ("eyebrow", "warn", "delete the small tracked uppercase label above the heading", eyebrow),
    ("numbered-section-labels", "warn", "drop 01/02/03 markers unless the content is a real sequence",
     numbered_labels),
    ("neon-glow", "warn", "neutral elevation shadows; no coloured glow", neon_glow),
    ("radial-halo", "warn", "a solid ground; no coloured radial wash behind content", radial_halo),
    ("border-plus-wide-shadow", "warn", "an edge or a shadow, not a hairline plus a wide diffuse shadow",
     border_plus_wide_shadow),
    ("hard-offset-shadow", "warn", "a soft neutral shadow, unless the brief asks for neobrutalism",
     hard_offset_shadow),
    ("repeating-stripes", "warn", "a plain surface; no decorative stripe gradient", regex_rule(r"repeating-linear-gradient")),
    ("bounce-easing", "warn", "ease-out curves; no overshoot or bounce", bounce_easing),
    ("transition-all", "warn", "transition only the properties that change", transition_all),
    ("scale-from-zero", "warn", "enter from scale(0.95) with opacity, not scale(0)", regex_rule(r"scale\(\s*0\s*(,\s*0\s*)?\)")),
    ("uniform-reveal", "warn", "one load moment; motion only in response to an action, not a fade-up on every section",
     uniform_reveal),
    ("headline-accent-word", "warn", "set the whole headline in one style",
     regex_rule(r"<h[12]\b[^>]*>[^<]{2,}<(span|em|b|strong|i|mark)\b[^>]*>[^<]{1,25}</\1>")),
    ("arrow-chrome", "warn", "plain verb labels; no arrow glyph on every link and button", arrow_chrome),
    ("monotonous-spacing", "warn", "tight spacing inside groups, more between them", monotonous_spacing),
]


def waivers(raw):
    return {m.group(1): m.group(2) for m in WAIVER.finditer(raw)}


def scan(raw):
    """Return the Hits for this text, sorted by line, minus waived rules."""
    d, skip = Doc(raw), waivers(raw)
    hits = []
    for rule, level, fix, check in RULES:
        off = None if rule in skip else check(d)
        if off is not None:
            hits.append(Hit(rule, level, d.text.count("\n", 0, off) + 1, fix))
    return sorted(hits, key=lambda h: (h.line, h.rule))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rules", action="store_true", help="list every rule and exit")
    a = ap.parse_args(argv)
    if a.rules:
        for rule, level, fix, _ in RULES:
            print(f"{rule} {level.upper()} {fix}")
        return 0
    if not a.file:
        ap.error("FILE is required")
    raw = Path(a.file).read_text(encoding="utf-8", errors="replace")
    hits, skip = scan(raw), waivers(raw)
    if a.json:
        print(json.dumps({"hits": [asdict(h) for h in hits], "waived": skip}, indent=2, ensure_ascii=False))
    else:
        for h in hits:
            print(f"{h.line} {h.level.upper()} {h.rule} fix: {h.fix}")
        for rule, reason in skip.items():
            print(f"waived {rule}: {reason}")
        if not hits and not skip:
            print("no design hits")
    return 1 if any(h.level == "fail" for h in hits) else 0


if __name__ == "__main__":
    sys.exit(main())
