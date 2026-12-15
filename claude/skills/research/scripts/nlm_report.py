"""Run one NotebookLM deep research job through the nlm login and save its report, citations included.

`nlm research status` prints the report without its [cite: N] markers, so this reads the report from
nlm's own library. Any Python can start it; it restarts itself in nlm's environment.

    python nlm_report.py --profile work2 --title "..." --prompt <file> --out <file>
    python nlm_report.py --profile work2 --notebook <id> --out <file>    # fetch again, no new run

Exit codes: 0 saved, 1 no usable report, 2 nlm missing, signed out or bad arguments.
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

POLL_SECONDS = 30
START_SECONDS = 180  # a new run can take a moment to show up


def nlm_python() -> Path:
    root = Path(subprocess.run(["uv", "tool", "dir"], capture_output=True, text=True, check=True).stdout.strip())
    env = root / "notebooklm-mcp-cli"
    return next((p for p in (env / "Scripts/python.exe", env / "bin/python") if p.exists()), env)


def check(report: str) -> str:
    """Return a summary line; raise ValueError if a citation has no numbered source with a URL."""
    cited = {int(n) for group in re.findall(r"\[cite: ([\d, ]+)\]", report) for n in re.findall(r"\d+", group)}
    sources = set()
    for line in reversed(report.splitlines()):  # the source list is the last thing in the report
        numbered = re.match(r"(\d+)\. .*https?://", line)
        if numbered:
            sources.add(int(numbered[1]))
        elif line.strip():
            break
    if not cited:
        raise ValueError("the report has no citations")
    if cited - sources:
        raise ValueError(f"citations without a source: {sorted(cited - sources)}")
    return f"words={len(report.split())} cited_sources={len(cited)}"


def wait(client, notebook: str, max_seconds: float, start_seconds: float, poll_seconds: float = POLL_SECONDS) -> dict:
    """Poll until the run is completed, is missing, or the time is up; return the last poll result."""
    began = time.monotonic()
    while True:
        result = client.poll_research(notebook) or {"status": "no_research"}
        waited = time.monotonic() - began
        limit = max_seconds if result["status"] == "in_progress" else start_seconds
        if result["status"] == "completed" or waited >= limit:
            return result
        time.sleep(poll_seconds)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--prompt", type=Path)
    ap.add_argument("--title", default="Deep research")
    ap.add_argument("--notebook", help="fetch the report of an earlier run")
    ap.add_argument("--max-minutes", type=int, default=30)
    args = ap.parse_args()
    if not args.notebook and not args.prompt:
        ap.error("give --prompt, or --notebook to fetch an earlier run")
    if not args.notebook:
        try:
            prompt = args.prompt.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as err:
            ap.error(f"can't read --prompt: {err}")
    args.out.parent.mkdir(parents=True, exist_ok=True)

    try:
        from notebooklm_tools.cli.utils import get_client
    except ImportError:
        python = nlm_python()
        if not python.is_file() or Path(sys.prefix) == python.parent.parent:
            print("FAILED nlm is not installed: uv tool install notebooklm-mcp-cli")
            return 2
        return subprocess.run([str(python), "-X", "utf8", __file__, *sys.argv[1:]]).returncode

    login = subprocess.run(["nlm", "login", "--check", "--profile", args.profile], capture_output=True)
    if login.returncode:
        print(f"FAILED signed out: the user must run nlm login --profile {args.profile}")
        return 2

    with get_client(args.profile) as client:
        notebook = args.notebook
        if not notebook:
            created = client.create_notebook(args.title)
            if not created:
                print("FAILED NotebookLM did not create a notebook")
                return 1
            notebook = created.id
            print(f"notebook={notebook}", flush=True)
            if not client.start_research(notebook, prompt, mode="deep"):
                print("FAILED NotebookLM did not start the research")
                return 1
        result = wait(client, notebook, args.max_minutes * 60, 0 if args.notebook else START_SECONDS)
    if result["status"] != "completed":
        print(f"FAILED notebook={notebook} status={result['status']}")
        return 1

    report = result["report"]
    args.out.write_text(report, encoding="utf-8", newline="\n")
    try:
        print(f"SAVED {args.out} notebook={notebook} found={result['source_count']} {check(report)}")
    except ValueError as err:
        print(f"FAILED {args.out} notebook={notebook}: {err}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
