"""Split an item list into horde shards and write one brief per lane.

Usage: python -X utf8 shard.py ITEMS.tsv --prefix px --out-dir _px --caller t5
           [--lanes N] [--brief TEMPLATE.md] [--no-report]

ITEMS.tsv is tab-separated with a header row; the first column is the item id.
Writes <out-dir>/shard-NN.tsv (header kept, contiguous balanced chunks). With
--brief, also writes <prefix>-brief-sNN.md next to the template's cwd, filling
{{LANE}} {{SHARD_FILE}} {{OUT_FILE}} {{CALLER}} {{N_ITEMS}} {{REPORT_BACK}}.
Prints JSON describing the lanes. Exit 2 on a refused plan.
"""
import argparse
import json
import math
import pathlib
import re
import sys

MIN_LANES, MAX_LANES, PER_LANE = 5, 10, 25


def refuse(msg):
    print(f"shard.py: {msg}", file=sys.stderr)
    sys.exit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items")
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--caller", required=True)
    ap.add_argument("--lanes", type=int)
    ap.add_argument("--brief")
    ap.add_argument("--no-report", action="store_true")
    a = ap.parse_args()

    if not re.fullmatch(r"[a-z0-9_]{1,20}", a.prefix):
        refuse("prefix must match [a-z0-9_]{1,20} so lane names stay within 32 chars")
    lines = pathlib.Path(a.items).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    header, rows = lines[0], [l for l in lines[1:] if l.strip()]
    n = a.lanes or min(MAX_LANES, max(MIN_LANES, math.ceil(len(rows) / PER_LANE)))
    if not MIN_LANES <= n <= MAX_LANES:
        refuse(f"horde needs {MIN_LANES}-{MAX_LANES} lanes, got {n}; use normal mode below {MIN_LANES}")
    if len(rows) < n:
        refuse(f"{len(rows)} items cannot fill {n} lanes")

    out = pathlib.Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    template = pathlib.Path(a.brief).read_text(encoding="utf-8") if a.brief else None
    base, extra = divmod(len(rows), n)
    start, lanes = 0, []
    for i in range(n):
        size = base + (1 if i < extra else 0)
        chunk = rows[start:start + size]
        start += size
        tag = f"s{i + 1:02d}"
        lane, shard, outfile = f"{a.prefix}-{tag}", out / f"shard-{i + 1:02d}.tsv", f"{a.prefix}-{tag}.tsv"
        shard.write_text("\n".join([header, *chunk]) + "\n", encoding="utf-8", newline="")
        info = {"lane": lane, "shard": shard.as_posix(), "out": outfile, "items": size}
        if template is not None:
            report = ("No report-back: the caller waits on your exit. Finish the output file, then stop."
                      if a.no_report else
                      f'hc send {a.caller} "{lane} finished: N rows, file {outfile}"')
            brief = f"{a.prefix}-brief-{tag}.md"
            text = template
            for k, v in {"LANE": lane, "SHARD_FILE": shard.as_posix(), "OUT_FILE": outfile,
                         "CALLER": a.caller, "N_ITEMS": str(size), "REPORT_BACK": report}.items():
                text = text.replace("{{" + k + "}}", v)
            pathlib.Path(brief).write_text(text, encoding="utf-8", newline="")
            info["brief"] = brief
        lanes.append(info)
    print(json.dumps({"items": len(rows), "lanes": lanes}, indent=1))


if __name__ == "__main__":
    main()
