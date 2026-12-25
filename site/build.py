"""Build the static site into dist/: one HTML file with CSS and JS inlined and minified,
local subset fonts, referenced media plus 640px phone copies, and .nojekyll.

    python -X utf8 site/build.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
MEDIA = ROOT / "media"
FONTS = ROOT / "fonts"
ESBUILD = ["npx", "--yes", "esbuild@0.25.12"]
DESKTOP_MAX = 800
DESKTOP_Q = 68
PHONE_WIDTH = 640
PHONE_Q = 70

FONT_FILES = {
    "inter-var.woff2": ("Inter", "ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf", {"opsz": 14, "wght": (400, 700)}),
    "jetbrains-mono-var.woff2": ("JetBrains Mono", "ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf", {"wght": (400, 700)}),
    "alegreya-var.woff2": ("Alegreya", "ofl/alegreya/Alegreya%5Bwght%5D.ttf", {"wght": (400, 700)}),
    "cinzel-var.woff2": ("Cinzel", "ofl/cinzel/Cinzel%5Bwght%5D.ttf", {"wght": (400, 700)}),
}


def run_esbuild(data, loader):
    cmd = ESBUILD + [f"--loader={loader}", "--minify", "--log-level=error"]
    payload = data.encode("utf-8") if isinstance(data, str) else data
    try:
        p = subprocess.run(cmd, input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    except FileNotFoundError:
        p = subprocess.run(["cmd", "/c"] + cmd, input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return p.stdout.decode("utf-8")


def source_texts():
    texts = [(ROOT / "index.html").read_text(encoding="utf-8")]
    texts += [p.read_text(encoding="utf-8") for p in sorted((ROOT / "assets").glob("*")) if p.suffix in {".js", ".css"}]
    return texts


def used_codepoints():
    chars = {chr(c) for c in range(32, 127)}
    for text in source_texts():
        chars |= {c for c in text + text.upper() if ord(c) >= 128}  # CSS sets some titles in capitals
    return sorted(ord(c) for c in chars)


def ensure_fonts():
    """Subset the Google open-source fonts into site/fonts/ (checked in). Missing files are rebuilt."""
    from fontTools.ttLib import TTFont
    wanted = FONTS / "characters.txt"  # what the checked-in subsets were made for
    text = "".join(map(chr, used_codepoints()))
    covered = wanted.is_file() and set(text) <= set(wanted.read_text(encoding="utf-8"))
    missing = [name for name in FONT_FILES if not covered or not (FONTS / name).is_file()]
    if not missing:
        return
    from fontTools import subset
    from fontTools.varLib.instancer import instantiateVariableFont
    FONTS.mkdir(exist_ok=True)
    cache = Path(tempfile.gettempdir()) / "tukucorp-font-cache"
    cache.mkdir(exist_ok=True)
    cps = used_codepoints()
    for name in missing:
        family, rel, loc = FONT_FILES[name]
        src = cache / rel.split("/")[-1].replace("%5B", "[").replace("%2C", ",").replace("%5D", "]")
        if not src.is_file():
            url = "https://raw.githubusercontent.com/google/fonts/main/" + rel
            src.write_bytes(urllib.request.urlopen(url, timeout=120).read())
        font = TTFont(src)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga"]
        opts.hinting = False
        opts.desubroutinize = True
        sub = subset.Subsetter(options=opts)
        sub.populate(unicodes=cps)
        sub.subset(font)
        instantiateVariableFont(font, loc, inplace=True)
        font.flavor = "woff2"
        font.save(FONTS / name)
    wanted.write_text(text, encoding="utf-8", newline="\n")


def referenced_media():
    texts = source_texts()
    used = "\n".join(texts)
    out = []
    for f in sorted(MEDIA.glob("*")):
        if not f.is_file():
            continue
        name = f.stem.removesuffix("-poster")
        numbered = name.startswith(("so-", "slide-")) and name.split("-")[0] + "-" in used
        if (f"'{name}'" in used or f'"{name}"' in used or f"media/{f.name}" in used
                or f"'{f.name}'" in used or f'"{f.name}"' in used or numbered):
            out.append(f)
    return out


def rewrite_css_urls(css, css_path):
    base = css_path.parent.relative_to(ROOT).as_posix()

    def fix(m):
        raw = m.group(1).strip().strip("\"'")
        if raw.startswith(("data:", "http:", "https:", "#")):
            return m.group(0)
        target = Path(base, raw).as_posix()
        parts = []
        for part in target.split("/"):
            if part == "..":
                if parts:
                    parts.pop()
            elif part != ".":
                parts.append(part)
        target = "/".join(parts)
        if target == "media/dex-sprites.webp":
            target = "media/dex-party.webp"
        return f"url('{target}')"

    return re.sub(r"url\(([^)]+)\)", fix, css)


def build_html():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n  <meta name="site-build" content="dist">', 1)
    # the opening photo starts with the page instead of waiting for the script
    html = html.replace("</title>", '</title>\n  <link rel="preload" as="image" href="media/al-bank-launch-2023-640.webp" media="(max-width: 640px)" fetchpriority="high">'
                        '\n  <link rel="preload" as="image" href="media/al-bank-launch-2023.webp" media="(min-width: 641px)" fetchpriority="high">', 1)
    css = []
    for m in re.finditer(r'<link rel="stylesheet" href="([^"]+)"\s*/?>', html):
        href = m.group(1)
        if href.startswith(("http:", "https:")):
            continue
        path = ROOT / href
        css.append(rewrite_css_urls(path.read_text(encoding="utf-8"), path))
    html = re.sub(r'<link rel="stylesheet" href="[^"]+"\s*/?>\n?', "", html)
    style = "<style>" + run_esbuild("\n".join(css), "css") + "</style>\n"
    html = html.replace("</head>", style + "</head>")

    scripts = []
    for m in re.finditer(r'<script src="([^"]+)"></script>\s*\n?', html):
        scripts.append((ROOT / m.group(1)).read_text(encoding="utf-8"))
    html = re.sub(r'<script src="[^"]+"></script>\s*\n?', "", html)
    script = "<script>" + run_esbuild("\n;\n".join(scripts), "js") + "</script>\n"
    html = html.replace("</body>", script + "</body>")
    return html


def save_webp(im, path, max_width, quality):
    if im.width > max_width:
        im = im.resize((max_width, max(1, round(im.height * max_width / im.width))), Image.LANCZOS)
    im.convert("RGB").save(path, "WEBP", quality=quality, method=4)


def save_phone(im, path):
    w = min(PHONE_WIDTH, im.width)
    im = im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)
    im.convert("RGB").save(path, "WEBP", quality=PHONE_Q, method=4)


def copy_media():
    (DIST / "media").mkdir(parents=True, exist_ok=True)
    files = referenced_media()
    for src in files:
        dst = DIST / "media" / src.name
        suffix = src.suffix.lower()
        if suffix in {".webp", ".jpg", ".jpeg", ".png"}:
            im = Image.open(src)
            im.load()
            if src.name not in {"dex-sprites.webp", "dex-party.webp"}:
                if suffix == ".webp":
                    save_webp(im, dst, DESKTOP_MAX, DESKTOP_Q)
                elif suffix in {".jpg", ".jpeg"}:
                    im.convert("RGB").save(dst, "JPEG", quality=DESKTOP_Q + 10, optimize=True)
                else:
                    save_webp(im, dst, DESKTOP_MAX, DESKTOP_Q)
                save_phone(im, DIST / "media" / (src.stem + "-640.webp"))
            else:
                shutil.copy2(src, dst)
        else:
            shutil.copy2(src, dst)
    return files


def copy_fonts():
    (DIST / "fonts").mkdir(parents=True, exist_ok=True)
    for name in FONT_FILES:
        shutil.copy2(FONTS / name, DIST / "fonts" / name)


def main():
    ensure_fonts()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    (DIST / ".nojekyll").write_bytes(b"")
    copy_fonts()
    files = copy_media()
    html = build_html()
    (DIST / "index.html").write_text(html, encoding="utf-8", newline="\n")
    print(f"built {DIST}: {len(files)} media, {sum(1 for p in (DIST / 'media').glob('*'))} media files, index {len(html)} bytes")


if __name__ == "__main__":
    main()
