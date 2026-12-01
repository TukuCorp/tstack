"""Merge horde shard outputs, flag what needs a person, and draw a verifier sample.

Usage: python -X utf8 merge_shards.py --items ITEMS.tsv --prefix px --dir . \
           --out px-merged.tsv --report px-report.md [--sample 5 --seed 1 --sample-out px-sample.tsv]

Reads <dir>/<prefix>-sNN.tsv (NN = two digits). Each must have columns id, label, url, date (plus any
others). Keeps the first row per id, writes the merged file in item order, and a
Markdown report: label counts per shard and the flagged ids. Exit 1 if anything
is flagged, else 0.
"""
import argparse
import pathlib
import random
import sys
from collections import Counter

LABELS = ["VERIFIED", "PARTIAL", "CLAIMED", "NOT FOUND", "UNVERIFIED"]
REQUIRED = ["id", "label", "url", "date"]


def read_tsv(path):
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    cols = lines[0].split("\t")
    return cols, [dict(zip(cols, l.split("\t"))) for l in lines[1:] if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--dir", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--sample-out")
    a = ap.parse_args()

    _, items = read_tsv(pathlib.Path(a.items))
    order = [r["id"] for r in items]
    known = set(order)
    flags = {"bad header": [], "unknown": [], "duplicate": [], "bad label": [], "no evidence": []}
    kept, per_shard, columns = {}, {}, list(REQUIRED)
    for f in sorted(pathlib.Path(a.dir).glob(f"{a.prefix}-s[0-9][0-9].tsv")):
        cols, rows = read_tsv(f)
        shard = f.stem
        missing_cols = [c for c in REQUIRED if c not in cols]
        if missing_cols:
            flags["bad header"].append(f"{f.name} lacks {', '.join(missing_cols)}")
            continue
        columns += [c for c in cols if c not in columns]
        counts = per_shard.setdefault(shard, Counter())
        for r in rows:
            i, label = r["id"], r["label"]
            if i not in known:
                flags["unknown"].append(i)
            elif i in kept:
                flags["duplicate"].append(i)
            else:
                r["shard"] = shard
                kept[i] = r
                counts[label] += 1
                if label not in LABELS:
                    flags["bad label"].append(i)
                elif label == "VERIFIED" and not (r["url"].strip() and r["date"].strip()):
                    flags["no evidence"].append(i)
    missing = [i for i in order if i not in kept]

    out_cols = [*columns, "shard"]
    merged = ["\t".join(out_cols)]
    merged += ["\t".join(kept[i].get(c, "") for c in out_cols) for i in order if i in kept]
    pathlib.Path(a.out).write_text("\n".join(merged) + "\n", encoding="utf-8", newline="")

    rep = [f"# Merge report: {a.prefix}", "",
           f"Items {len(order)}; merged {len(kept)}.", "",
           "| shard | " + " | ".join(LABELS) + " | other |", "|---|" + "---|" * (len(LABELS) + 1)]
    for shard, c in per_shard.items():
        other = sum(v for k, v in c.items() if k not in LABELS)
        rep.append(f"| {shard} | " + " | ".join(str(c[l]) for l in LABELS) + f" | {other} |")
    rep += ["", "## Flags", ""]
    flagged = False
    for name, ids in [("missing", missing), *flags.items()]:
        if ids:
            flagged = True
            rep.append(f"- {name} ({len(ids)}): {', '.join(ids)}")
    if not flagged:
        rep.append("- none")
    pathlib.Path(a.report).write_text("\n".join(rep) + "\n", encoding="utf-8", newline="")

    if a.sample and a.sample_out:
        rng = random.Random(a.seed)
        out = ["\t".join(out_cols)]
        for shard in per_shard:
            pool = [i for i in order if i in kept and kept[i]["shard"] == shard
                    and kept[i]["label"] in ("VERIFIED", "PARTIAL")]
            for i in sorted(rng.sample(pool, min(a.sample, len(pool))), key=order.index):
                out.append("\t".join(kept[i].get(c, "") for c in out_cols))
        pathlib.Path(a.sample_out).write_text("\n".join(out) + "\n", encoding="utf-8", newline="")

    print(f"merged {len(kept)}/{len(order)}; flagged: {'yes' if flagged else 'no'}")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()
