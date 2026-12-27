"""Browser side of banana: one Helium tab at a time, through the browse CLI, plus the credit ledger."""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

JS = Path(__file__).resolve().parent / "js"
HOME = Path(os.environ.get("BANANA_HOME") or Path.home() / ".banana")  # shared by every harness: one browser, one credit balance
LEDGER = HOME / "ledger.jsonl"
LOCK = HOME / "tab.lock"
DOWNLOADS = Path.home() / "Downloads"
# Google account slots in the browser (flow.google.com/u/<n>/). Override in ~/.banana/config.json.
CONFIG = {"browser": "helium", "image_account": 1, "video_accounts": [0, 1]}


class Stop(Exception):
    """Something only the user, or a changed request, can fix."""


def config():
    p = HOME / "config.json"
    return {**CONFIG, **(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})}


def browse(*args, timeout=120):
    exe = shutil.which("browse") or str(Path.home() / ".local/bin/browse.exe")
    r = subprocess.run([exe, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def first_json(text):
    at = text.find("{")
    if at < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[at:])[0]
    except ValueError:
        return None


@contextlib.contextmanager
def one_tab(url, wait_s=900):
    """Take the machine-wide lock, open our own tab, always close it. Two agents driving Flow at once mix up downloads."""
    HOME.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            with contextlib.suppress(FileNotFoundError):
                if time.time() - LOCK.stat().st_mtime > 2700:  # longer than the longest run
                    LOCK.unlink()
                    continue
            if time.time() - t0 > wait_s:
                raise Stop(f"another banana run holds the browser ({LOCK}); try again when it ends")
            time.sleep(5)
    tab = None
    try:
        _, out = browse("tabs", "--action", "new", "--browser", config()["browser"], "--group", "banana", "--url", url)
        tab = (first_json(out) or {}).get("tab")
        if not tab:
            raise Stop("could not open a browser tab: " + out[-400:])
        yield tab
    finally:
        if tab:
            browse("tabs", "--action", "close", "--tab", tab, timeout=60)
        LOCK.unlink(missing_ok=True)


def step(tab, name, timeout_s=300, **job):
    """Run js/<name>.js in the tab. The job is written into the script, so runs share no state file."""
    code = "const job = " + json.dumps(job) + ";\n" + (JS / "lib.js").read_text(encoding="utf-8") + (JS / f"{name}.js").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="banana-") as d:
        f = Path(d) / f"{name}.js"
        f.write_text(code, encoding="utf-8")
        _, out = browse("execute", "--tab", tab, "--file", f, "--timeoutMs", timeout_s * 1000, timeout=timeout_s + 120)
    body = out.split("\n", 1)[1] if out.startswith("tab:") else out
    res = first_json(body) if body.lstrip().startswith("{") else None
    if res is None:
        raise Stop(f"{name}: {body.strip()[:900]}")
    print(f"[{name}] " + json.dumps({k: v for k, v in res.items() if k != "question"})[:400], file=sys.stderr, flush=True)
    return res


def stage(paths):
    """Uploads must sit in browse's file root with plain, distinct names."""
    d = Path(tempfile.gettempdir()) / "banana-in" / f"{int(time.time())}-{os.getpid()}"
    d.mkdir(parents=True)
    out = []
    for i, p in enumerate(paths, 1):
        p = Path(p)
        if not p.is_file():
            raise Stop(f"no such file: {p}")
        q = d / f"ref{i}_{re.sub(r'[^A-Za-z0-9]+', '-', p.stem)[:30]}_{os.getpid()}{p.suffix.lower()}"
        shutil.copy2(p, q)
        out.append(q.as_posix())
    return out


def listing(*exts):
    return {p: p.stat().st_mtime for e in exts for p in DOWNLOADS.glob("*" + e)}


def new_file(before, *exts, timeout_s=300):
    """The file that appeared since the listing, once its size stops changing."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        # The user's own screenshots land in the same folder; two were once taken for Flow's picture and deleted.
        fresh = [p for p, m in listing(*exts).items() if before.get(p) != m and not p.name.lower().startswith("screenshot")]
        if len(fresh) > 1:
            raise Stop("several new downloads, cannot tell which is ours: " + ", ".join(p.name for p in fresh))
        if fresh:
            size = fresh[0].stat().st_size
            time.sleep(1.5)
            if size and fresh[0].stat().st_size == size:
                return fresh[0]
        time.sleep(2)
    raise Stop("the download never arrived in " + str(DOWNLOADS))


def rows():
    return [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()] if LEDGER.exists() else []


def log(**row):
    HOME.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), **row}, ensure_ascii=False) + "\n")


def spent(project):
    return sum(r.get("credits", 0) for r in rows() if r.get("project") == project)


def quote(question, model):
    """Price in Flow's question, or Stop. Only the agent's own wording counts, not our prompt echoed back."""
    prices = [int(n.replace(",", "")) for n in re.findall(r"cost(?:ing|s)?(?:\s+(?:is|of))?\s+([0-9][0-9,]*)\s+credits", question, re.I)]
    if not prices:
        raise Stop("no price found in Flow's question: " + question[-500:])
    if model.lower() not in question.lower():
        raise Stop(f"Flow did not offer {model}: " + question[-500:])
    return prices[-1]
