"""Local side of banana: resize, transparency, sprite sheets and file checks. No browser, no credits."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image


def has_alpha(im):
    return im.mode in ("RGBA", "LA", "PA") and im.convert("RGBA").getchannel("A").getextrema()[0] < 250


def save_image(raw, dest, size=None):
    im = Image.open(raw)
    im.load()
    if has_alpha(im):
        # Nano Banana leaves noise under the clear area, which bleeds into edges when an engine scales the sprite.
        a = np.array(im.convert("RGBA"))
        a[a[..., 3] == 0] = 0
        im = Image.fromarray(a, "RGBA")
    else:
        im = im.convert("RGB")
    if size:
        # Crop to the target shape first: resizing straight to it stretches the picture.
        w, h = size
        k = max(w / im.width, h / im.height)
        cw, ch = w / k, h / k
        box = ((im.width - cw) / 2, (im.height - ch) / 2, (im.width + cw) / 2, (im.height + ch) / 2)
        im = im.resize((w, h), Image.Resampling.LANCZOS, box=box)
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    im.save(dest)
    return im


def key_out(im, color=None, low=40, high=110):
    """Make a flat background transparent. Colour defaults to the corners' median."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    if color is None:
        c = max(2, min(a.shape[:2]) // 50)
        color = np.median(np.concatenate([a[:c, :c], a[:c, -c:], a[-c:, :c], a[-c:, -c:]]).reshape(-1, 3), axis=0)
    color = np.asarray(color, np.float32)
    alpha = np.clip((np.linalg.norm(a - color, axis=2) - low) / (high - low), 0, 1)
    # Take the key colour back out of the soft edge, or sprites get a coloured rim.
    k = np.maximum(alpha, 1e-3)[..., None]
    rgb = np.where(alpha[..., None] > 0, np.clip((a - (1 - k) * color) / k, 0, 255), 0)
    return Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8), "RGBA")


def slice_sheet(src, cols, rows, out_dir, name=None, fps=10, count=None):
    """Cut a grid into equal frames that share one foot line, then pack a sheet and a Phaser/Pixi JSON atlas."""
    src, out_dir = Path(src), Path(out_dir)
    name = name or src.stem
    im = Image.open(src).convert("RGBA")
    if not has_alpha(im):
        raise ValueError(f"{src.name} has no transparency; run 'cutout' on it first")
    cw, ch = im.width / cols, im.height / rows
    cells = [im.crop((round(c * cw), round(r * ch), round((c + 1) * cw), round((r + 1) * ch))) for r in range(rows) for c in range(cols)][:count]
    boxes = [c.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox() for c in cells]
    empty = [i for i, b in enumerate(boxes) if not b]
    if empty:
        raise ValueError(f"empty cells {empty}: the sheet is not a {cols}x{rows} grid")
    w, h = max(b[2] - b[0] for b in boxes) + 4, max(b[3] - b[1] for b in boxes) + 4
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet, frames = Image.new("RGBA", (w * cols, h * rows)), {}
    for i, (c, b) in enumerate(zip(cells, boxes)):
        f = Image.new("RGBA", (w, h))
        part = c.crop(b)
        f.paste(part, ((w - part.width) // 2, h - 2 - part.height))
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(f, (x, y))
        frames[f"{name}_{i:02d}"] = {"frame": {"x": x, "y": y, "w": w, "h": h}, "rotated": False, "trimmed": False,
                                     "spriteSourceSize": {"x": 0, "y": 0, "w": w, "h": h}, "sourceSize": {"w": w, "h": h}}
    sheet.save(out_dir / f"{name}.png")
    atlas = {"frames": frames, "animations": {name: list(frames)},
             "meta": {"image": f"{name}.png", "format": "RGBA8888", "size": {"w": sheet.width, "h": sheet.height}, "scale": "1", "fps": fps}}
    (out_dir / f"{name}.json").write_text(json.dumps(atlas, indent=1), encoding="utf-8")
    # A cell whose art touches its edge was probably cut through the neighbour.
    touching = [i for i, (c, b) in enumerate(zip(cells, boxes)) if b[0] == 0 or b[1] == 0 or b[2] == c.width or b[3] == c.height]
    return {"sheet": str(out_dir / f"{name}.png"), "atlas": str(out_dir / f"{name}.json"), "frames": len(cells), "frame_size": [w, h], "cut_edges": touching}


def run(*cmd):
    return subprocess.run([shutil.which(cmd[0]) or cmd[0], *map(str, cmd[1:])], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)


def probe(path):
    r = run("ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,sample_rate,channels", "-of", "json", path)
    if r.returncode:
        raise ValueError("ffprobe: " + r.stderr[-300:])
    d = json.loads(r.stdout)
    return float(d["format"]["duration"]), d["streams"]


def strip(video, dest):
    """Three frames a second on one picture: the quickest way to see a clip fail."""
    dur, _ = probe(video)
    cols = 6
    tiles = max(1, int(dur * 3 + 0.5))
    r = run("ffmpeg", "-y", "-v", "error", "-i", video, "-vf", f"fps=3,scale=320:-2,tile={cols}x{-(-tiles // cols)}", "-frames:v", "1", dest)
    if r.returncode:
        raise ValueError("ffmpeg: " + r.stderr[-300:])
    return str(dest)


def audio_hash(path):
    return run("ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-f", "md5", "-").stdout.strip()


def loudness(path):
    r = run("ffmpeg", "-nostats", "-i", path, "-vn", "-filter_complex", "ebur128=peak=true", "-f", "null", "-")
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    g = lambda k: float(re.search(k + r":\s+(-?[\d.]+|-inf)", tail).group(1))
    return {"lufs": g("I"), "range_lu": g("LRA"), "peak_dbtp": g("Peak")}


def trim_audio(src, dest, start, length, lufs=-14.0, peak=-2.0, fade=(0.02, 0.3)):
    """Cut to exact length, then two-pass loudness. One pass misses the target on tracks that build."""
    cut = f"atrim={start}:{start + length},asetpts=PTS-STARTPTS,apad=whole_dur={length},afade=t=in:d={fade[0]},afade=t=out:st={length - fade[1]}:d={fade[1]}"
    target = f"loudnorm=I={lufs}:TP={peak}:LRA=11"
    r = run("ffmpeg", "-nostats", "-i", src, "-vn", "-af", f"{cut},{target}:print_format=json", "-f", "null", "-")
    m = json.loads(r.stderr[r.stderr.rfind("{"): r.stderr.rfind("}") + 1])
    second = f"{target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    r = run("ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-af", f"{cut},{second}", "-t", length, "-ar", "48000", dest)
    if r.returncode:
        raise ValueError("ffmpeg: " + r.stderr[-300:])
    return check(dest)


def check(path):
    path = Path(path)
    if path.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg"):
        im = Image.open(path)
        im.load()
        a = np.asarray(im.convert("RGBA"))[..., 3]
        return {"file": str(path), "size": list(im.size), "transparent": round(float((a < 10).mean()), 3), "corners_clear": bool(max(a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]) < 10)}
    dur, streams = probe(path)
    out = {"file": str(path), "seconds": round(dur, 3)}
    v = next((s for s in streams if s["codec_type"] == "video" and "width" in s), None)
    if v and path.suffix.lower() not in (".wav", ".mp3", ".flac"):  # Flow Music WAVs carry cover art
        out.update(size=[v["width"], v["height"]], strip=strip(path, path.with_suffix(".strip.png")))
    if any(s["codec_type"] == "audio" for s in streams):
        out.update(loudness(path))
    return out
