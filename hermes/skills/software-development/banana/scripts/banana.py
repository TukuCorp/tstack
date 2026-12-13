"""banana: make images (Nano Banana 3), clips (Veo in Google Flow) and music (Flow Music) from the command line.

  banana.py balance
  banana.py image  --prompt P --out hero.png [--ref a.png ...] [--size 1920x1080] [--continue URL] [--fallback]
  banana.py video  --prompt P --start a.png [--end b.png] --out clip.mp4 --budget 10 [--dry-run]
  banana.py fetch  --chat URL --out clip.mp4        (a paid clip whose download failed)
  banana.py music  --prompt P --out theme.wav [--bpm 80] [--length 90] [--lyrics L] [--dry-run]
  banana.py cutout in.png out.png [--color 00ff00]
  banana.py sprites sheet.png --grid 4x2 --out-dir dir [--name walk] [--fps 10]
  banana.py trim   in.wav out.wav --start 5 --length 60 [--lufs -14]
  banana.py check  FILE ...
  banana.py review FILE ... [--album NAME]          (to the user's phone, through Google Photos)
  banana.py ledger

P and L are text, or @file. Every command prints one JSON line. Exit 0 done, 2 stopped and needs a decision.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets  # noqa: E402
import flow  # noqa: E402
import review  # noqa: E402
from flow import Stop  # noqa: E402

FLOW = "https://flow.google.com/u/{}/"


def text(v):
    return Path(v[1:]).read_text(encoding="utf-8").strip() if v and v.startswith("@") else v


def pair(v):
    a, b = v.lower().split("x")
    return int(a), int(b)


def image(a):
    acct = flow.config()["image_account"] if a.account is None else a.account
    prompt, refs = text(a.prompt), flow.stage(a.ref)
    with flow.one_tab(FLOW.format(acct)) as tab:
        s = flow.step(tab, "image_start", home=FLOW.format(acct), projectUrl=a.cont, inputs=refs, prompt=prompt)
        if not s["submitted"]:
            raise Stop(f"only {s['attached']} of {s['want']} reference images attached; nothing was generated")
        for attempt in range(2):
            w = flow.step(tab, "image_wait", 700, before=s["before"], textLen=s["textLen"], fallback=a.fallback)
            if not w.get("resend") or attempt:
                break
            s2 = flow.step(tab, "image_start", home=FLOW.format(acct), projectUrl=w["url"], inputs=[], prompt=prompt)
            s = {**s2, "attached": s["attached"]}
        if w.get("quota"):
            raise Stop("today's Nano Banana 3 images are used up. Wait for the reset, or rerun with --fallback for Nano Banana 2.1 (free, weaker at edits)")
        if "cost" in w:
            raise Stop(f"Flow wanted credits for an image ({w['cost']}); rejected, nothing spent")
        if not w.get("ready"):
            raise Stop("Flow made no image: " + str(w.get("failed", w))[:500])
        before = flow.listing(".png", ".jpg", ".jpeg", ".webp")
        g = flow.step(tab, "image_get", 480, labels=["2K Original size", "2K Upscaled", "1K Original size"])
        raw = flow.new_file(before, ".png", ".jpg", ".jpeg", ".webp")
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    if any(r.get("sha") == digest for r in flow.rows()):
        raw.unlink()
        raise Stop(f"Flow handed back an earlier image; open {w['url']} and look")
    im = assets.save_image(raw, a.out, a.size)
    raw.unlink()
    out = {**assets.check(a.out), "source": g["label"], "model": w.get("switched") or "Nano Banana 3", "chat": w["url"], "mode": im.mode}
    flow.log(kind="image", project=a.project, out=str(a.out), credits=0, account=acct, chat=w["url"], model=out["model"], sha=digest)
    return out


def get_clip(tab, out, reopened=False):
    before = flow.listing(".mp4")
    flow.step(tab, "video_get", 900, reopened=reopened, labels=["720p Original size", "720p Upscaled", "360p Original size"])
    raw = flow.new_file(before, ".mp4")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(raw), out)
    return assets.check(out)


def fetch(a):
    with flow.one_tab(a.chat) as tab:
        return get_clip(tab, a.out, reopened=True)


def video(a):
    prompt, frames = text(a.prompt), flow.stage([p for p in (a.start, a.end) if p])
    used = flow.spent(a.project)
    names = [Path(f).name for f in frames]
    how = (f"Frames to Video: first frame {names[0]}, last frame {names[1]}" if a.end
           else f"Image to Video: animate the single start frame {names[0]} only, no end frame")
    # Our wording of the model must differ from Flow's, or the echo of this prompt would pass the model check.
    full = f"Make ONE video with {a.model.replace(' - ', ' ')}, {a.seconds} seconds, {how}. {prompt}"
    tried = []
    for acct in flow.config()["video_accounts"] if a.account is None else [a.account]:
        home = FLOW.format(acct)
        with flow.one_tab(home) as tab:
            bal = flow.step(tab, "balance", 120, home=home)["balance"]
            if bal is None:
                raise Stop(f"could not read the credit balance of account {acct}; nothing spent")
            if bal < a.min_balance:
                tried.append(f"account {acct} has {bal}")
                continue
            s = flow.step(tab, "video_start", 360, home=home, inputs=frames, prompt=full, model=a.model)
            if not s["submitted"]:
                raise Stop(f"only {s['attached']} of {s['want']} frames attached; nothing spent")
            q = flow.step(tab, "video_quote", 300)["question"]
            try:
                price = flow.quote(q, a.model)
                if price > bal:
                    raise Stop(f"costs {price}, account {acct} has {bal}")
                if used + price > a.budget:
                    raise Stop(f"costs {price}; project '{a.project}' has spent {used} of its {a.budget} credits")
            except Stop as e:
                flow.step(tab, "decide", 90, decision="Reject")
                raise Stop(f"{e}. Rejected, nothing spent")
            if a.dry_run:
                flow.step(tab, "decide", 90, decision="Reject")
                return {"dry_run": True, "price": price, "account": acct, "balance": bal, "model": a.model, "spent": 0}
            flow.step(tab, "decide", 90, decision="Approve")
            # Logged before the download: a crash after this point must not hide the spend.
            flow.log(kind="video", project=a.project, out=str(a.out), credits=price, account=acct, chat=s["url"], model=a.model)
            try:
                clip = get_clip(tab, a.out)
            except Stop as e:
                raise Stop(f"{e}. Already paid: do not generate again, run: banana.py fetch --chat {s['url']} --out {a.out}")
        return {**clip, "price": price, "account": acct, "balance_before": bal, "project_spent": used + price, "chat": s["url"]}
    raise Stop("no account has enough credits: " + "; ".join(tried))


def music(a):
    title = f"{Path(a.out).stem} {os.getpid()}"
    with flow.one_tab("https://www.flowmusic.app/") as tab:
        s = flow.step(tab, "music_start", 180, prompt=text(a.prompt), lyrics=text(a.lyrics), bpm=a.bpm, length=a.length and f"{a.length // 60}:{a.length % 60:02d}", title=title, dryRun=a.dry_run)
        if a.dry_run:
            return {"dry_run": True, **s["set"]}
        files, seen, i, n = [], set(), 0, 1
        while i < n:  # one generation can return two takes, and the player bar lists the playing one again
            before = flow.listing(".wav")
            n = min(3, flow.step(tab, "music_get", 780, title=title, index=i)["copies"])
            raw = flow.new_file(before, ".wav")
            i += 1
            digest = assets.audio_hash(raw)  # each download gets its own tags, so file hashes always differ
            if digest in seen:
                raw.unlink()
                continue
            seen.add(digest)
            dest = Path(a.out) if not files else Path(a.out).with_stem(Path(a.out).stem + f"_{len(files) + 1}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(raw), dest)
            files.append(assets.check(dest))
    flow.log(kind="music", project=a.project, out=str(a.out), credits=0, title=title)
    return {"tracks": files, "title": title, "length_set": s["set"]["length"]}


def balance(a):
    out = {}
    for n in sorted({flow.config()["image_account"], *flow.config()["video_accounts"]}):
        with flow.one_tab(FLOW.format(n)) as tab:
            out[f"account_{n}"] = flow.step(tab, "balance", 120, home=FLOW.format(n))["balance"]
    return out


def cutout(a):
    from PIL import Image
    color = [int(a.color[i:i + 2], 16) for i in (0, 2, 4)] if a.color else None
    Path(a.dst).parent.mkdir(parents=True, exist_ok=True)
    assets.key_out(Image.open(a.src), color).save(a.dst)
    return assets.check(a.dst)


def ledger(a):
    by = {}
    for r in flow.rows():
        p = by.setdefault(r["project"], {"credits": 0, "image": 0, "video": 0, "music": 0})
        p["credits"] += r.get("credits", 0)
        p[r["kind"]] += 1
    return {"file": str(flow.LEDGER), "projects": by}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    made = argparse.ArgumentParser(add_help=False)
    made.add_argument("--prompt", required=True)
    made.add_argument("--out", required=True)
    made.add_argument("--project", default=Path.cwd().name, help="name the credits are counted under (default: current folder)")
    p = sub.add_parser("image", parents=[made]); p.set_defaults(fn=image)
    p.add_argument("--ref", nargs="*", default=[])
    p.add_argument("--size", type=pair)
    p.add_argument("--continue", dest="cont", metavar="URL", help="edit in the chat a previous image returned")
    p.add_argument("--fallback", action="store_true", help="use Nano Banana 2.1 when the daily quota is gone")
    p.add_argument("--account", type=int)
    p = sub.add_parser("video", parents=[made]); p.set_defaults(fn=video)
    p.add_argument("--start", required=True)
    p.add_argument("--end")
    p.add_argument("--budget", type=int, required=True, help="most credits this project may spend in total, as agreed with the user")
    p.add_argument("--model", default="Veo 3.1 - Lite")
    p.add_argument("--seconds", type=int, default=8)
    p.add_argument("--min-balance", type=int, default=10)
    p.add_argument("--account", type=int)
    p.add_argument("--dry-run", action="store_true", help="read the price, then reject")
    p = sub.add_parser("music", parents=[made]); p.set_defaults(fn=music)
    p.add_argument("--bpm", type=int)
    p.add_argument("--length", type=int)
    p.add_argument("--lyrics")
    p.add_argument("--dry-run", action="store_true", help="fill the form, do not generate")
    p = sub.add_parser("fetch"); p.set_defaults(fn=fetch)
    p.add_argument("--chat", required=True); p.add_argument("--out", required=True)
    sub.add_parser("balance").set_defaults(fn=balance)
    sub.add_parser("ledger").set_defaults(fn=ledger)
    p = sub.add_parser("cutout"); p.set_defaults(fn=cutout)
    p.add_argument("src"); p.add_argument("dst"); p.add_argument("--color")
    p = sub.add_parser("sprites"); p.add_argument("src")
    p.add_argument("--grid", type=pair, required=True); p.add_argument("--out-dir", required=True)
    p.add_argument("--name"); p.add_argument("--fps", type=int, default=10)
    p.add_argument("--count", type=int, help="frames used, when the last cells are left empty")
    p.set_defaults(fn=lambda a: assets.slice_sheet(a.src, *a.grid, a.out_dir, a.name, a.fps, a.count))
    p = sub.add_parser("trim"); p.add_argument("src"); p.add_argument("dst")
    p.add_argument("--start", type=float, default=0); p.add_argument("--length", type=float, required=True); p.add_argument("--lufs", type=float, default=-14)
    p.set_defaults(fn=lambda a: assets.trim_audio(a.src, a.dst, a.start, a.length, a.lufs))
    p = sub.add_parser("check"); p.add_argument("files", nargs="+")
    p.set_defaults(fn=lambda a: {"files": [assets.check(f) for f in a.files]})
    p = sub.add_parser("review"); p.add_argument("files", nargs="+"); p.set_defaults(fn=review.review)
    p.add_argument("--album", help="default: '<project> review'"); p.add_argument("--project", default=Path.cwd().name)
    a = ap.parse_args(argv)
    try:
        print(json.dumps(a.fn(a), ensure_ascii=False))
        return 0
    except (Stop, ValueError) as e:
        print(json.dumps({"stopped": str(e)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
