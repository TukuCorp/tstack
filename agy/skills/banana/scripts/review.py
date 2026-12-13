"""Phone review: put assets in a private Google Photos album, numbered so the user can answer "2 and 5 again"."""
import hashlib
import json
import math
import os
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import flow
from flow import Stop

PHOTOS = "https://photos.google.com/u/{}/"
IMAGES, VIDEOS, AUDIO = {".png", ".jpg", ".jpeg", ".webp", ".gif"}, {".mp4", ".mov", ".webm"}, {".wav", ".mp3", ".m4a", ".flac", ".ogg"}
MAX = 50 * 1024 * 1024  # browse refuses larger uploads
CELL, BAR = (640, 480), 56


def log_file():
    return flow.HOME / "reviews.jsonl"


def past(album):
    p = log_file()
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []
    return [r for r in rows if r["album"] == album]


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Stop("ffmpeg: " + r.stderr[-400:])


def picture(src, tmp):
    """A still that stands for the file: the image, a frame of the clip, or the waveform."""
    kind, still = src.suffix.lower(), tmp / f"still_{src.stem}.png"
    if kind in VIDEOS:
        ffmpeg("-i", src, "-vf", "thumbnail=48", "-frames:v", 1, still)
    elif kind in AUDIO:
        ffmpeg("-i", src, "-filter_complex", "showwavespic=s=1280x720:colors=#ffb000", "-frames:v", 1, still)
    else:
        still = src
    im = Image.open(still).convert("RGBA")
    back = Image.new("RGBA", im.size, (58, 62, 70, 255))  # grey shows holes and halos that white or black hides
    back.alpha_composite(im)
    return back.convert("RGB")


def label(im, text, size):
    """Fit the picture in a cell with its number and name above it, never over it."""
    w, h = size
    out = Image.new("RGB", (w, h + BAR), (20, 22, 26))
    im = im.copy()
    im.thumbnail((w, h))
    out.paste(im, ((w - im.width) // 2, BAR + (h - im.height) // 2))
    font, d = ImageFont.load_default(30), ImageDraw.Draw(out)
    while d.textlength(text, font=font) > w - 24:
        text = text[:-2].rstrip("…") + "…"
    d.text((12, 10), text, fill="white", font=font)
    return out


def prepare(files, first, tmp):
    """Upload copies: images and clips untouched, audio as a video (Photos takes no audio), plus one numbered sheet."""
    items, cells = [], []
    for n, f in enumerate(files, first):
        f = Path(f)
        kind = f.suffix.lower()
        if not f.is_file():
            raise Stop(f"no such file: {f}")
        if kind not in IMAGES | VIDEOS | AUDIO:
            raise Stop(f"Google Photos cannot show {f.name}")
        d = tmp / str(n)
        d.mkdir()
        tag, pic = f"{n}  {f.name}", picture(f, d)
        cells.append(label(pic, tag, CELL))
        if kind in AUDIO:
            card, up = d / "card.png", tmp / f"{n:03d}_{f.stem}.mp4"
            label(pic, tag, (1280, 720 - BAR)).save(card)
            ffmpeg("-loop", 1, "-framerate", 10, "-i", card, "-i", f, "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-shortest", up)
        else:
            up = tmp / f"{n:03d}_{f.name}"
            up.write_bytes(f.read_bytes())
        if up.stat().st_size > MAX:
            raise Stop(f"{f.name} is over the 50 MB upload limit; make a smaller review copy with ffmpeg")
        items.append({"n": n, "file": str(f.resolve()), "sha": hashlib.sha256(f.read_bytes()).hexdigest(), "up": up})
    ups = [i["up"] for i in items]
    if len(items) > 1:
        cols = math.ceil(math.sqrt(len(cells)))
        w, h = cells[0].size
        sheet = Image.new("RGB", (cols * w, math.ceil(len(cells) / cols) * h), (20, 22, 26))
        for k, c in enumerate(cells):
            sheet.paste(c, (k % cols * w, k // cols * h))
        sheet.save(tmp / f"{first:03d}_sheet.jpg", quality=90)
        ups.insert(0, tmp / f"{first:03d}_sheet.jpg")
    now = time.time() - len(ups)
    for k, u in enumerate(ups):  # Photos orders an album by date: sheet first, then 1, 2, 3
        os.utime(u, (now + k, now + k))
    return items, ups


def review(a):
    cfg = flow.config()
    if not cfg.get("review_email"):
        raise Stop(f"ask the user which Google account to review in, then set review_email and review_account (its /u/<n>/ slot) in {flow.HOME / 'config.json'}")
    album = a.album or f"{a.project} review"
    old = past(album)
    known = {i["sha"]: i["n"] for r in old for i in r["items"]}
    shas = {f: hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in a.files if Path(f).is_file()}
    skipped = [{"n": known[shas[f]], "file": f} for f in a.files if shas.get(f) in known]
    files = [f for f in a.files if shas.get(f) not in known]
    if not files:
        return {"album": album, "url": old[-1]["url"], "added": 0, "already_there": skipped}
    with tempfile.TemporaryDirectory(prefix="banana-review-") as d:
        items, ups = prepare(files, max(known.values(), default=0) + 1, Path(d))
        home = PHOTOS.format(cfg.get("review_account", cfg["image_account"]))
        with flow.one_tab(home) as tab:
            r = flow.step(tab, "photos_upload", 900, home=home, email=cfg["review_email"], album=album, url=old[-1]["url"] if old else None, files=[u.as_posix() for u in ups])
    if r["added"] < len(ups):
        raise Stop(f"only {r['added']} of {len(ups)} uploads show in the album; check {r['url']} before trying again (Photos said: {r['said']})")
    rows = [{k: i[k] for k in ("n", "file", "sha")} for i in items]
    flow.HOME.mkdir(parents=True, exist_ok=True)
    with log_file().open("a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "album": album, "url": r["url"], "items": rows}, ensure_ascii=False) + "\n")
    return {"album": album, "url": r["url"], "added": len(items), "items": [{"n": i["n"], "file": i["file"]} for i in items], "already_there": skipped}
