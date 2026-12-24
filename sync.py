"""Mirror my agent setup (Claude Code, Codex, Opencode, Hermes, agy, Herdr app, noctty) into this repo.

Every run rebuilds each tool folder from the live files, strips secrets from
configs, applies the private redaction map, and secret-scans the result.
`--push` commits and pushes only when the scan is clean.

    python sync.py            # rebuild + scan
    python sync.py --push     # rebuild + scan + commit + push
"""
import argparse
import copy
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

import project_skills

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
REDACTIONS = ROOT / ".private" / "redactions.json"
R = "<REDACTED>"

# (source, destination in repo, kind) — kind: tree | file | json | config | mcp
SOURCES = [
    (".claude/CLAUDE.md", "claude/CLAUDE.md", "file"),
    (".claude/agents", "claude/agents", "tree"),
    (".claude/commands", "claude/commands", "tree"),
    (".claude/hooks", "claude/hooks", "tree"),
    (".claude/skills", "claude/skills", "tree"),
    (".claude/settings.json", "claude/settings.json", "json"),
    (".claude.json", "claude/mcp-servers.json", "mcp"),
    # Claude memory is not mirrored: it names clients and accounts; the private wiki repo keeps it (raw/claude-memory)
    (".codex/AGENTS.md", "codex/AGENTS.md", "file"),
    (".codex/agents", "codex/agents", "tree"),
    (".codex/skills", "codex/skills", "tree"),
    (".codex/hooks.json", "codex/hooks.json", "json"),
    (".codex/hooks", "codex/hooks", "tree"),  # PreToolUse inline-script guard (2026-11-25)
    (".codex/config.toml", "codex/config.toml", "config"),
    # .codex/memories/MEMORY.md is not mirrored: it holds client project notes and this repo is public
    (".config/opencode/AGENTS.md", "opencode/AGENTS.md", "file"),
    (".config/opencode/agents", "opencode/agents", "tree"),
    (".config/opencode/command", "opencode/command", "tree"),
    (".config/opencode/commands", "opencode/commands", "tree"),
    (".config/opencode/plugins", "opencode/plugins", "tree"),
    (".config/opencode/skills", "opencode/skills", "tree"),
    (".config/opencode/opencode.json", "opencode/opencode.json", "json"),
    (".config/opencode/tui.jsonc", "opencode/tui.jsonc", "config"),
    (".config/opencode/package.json", "opencode/package.json", "file"),
    # HERMES_HOME is %LOCALAPPDATA%/hermes; ~/.hermes only holds older scripts and a few skills.
    ("AppData/Local/hermes/SOUL.md", "hermes/SOUL.md", "file"),
    ("AppData/Local/hermes/config.yaml", "hermes/config.yaml", "config"),
    (".hermes/skills", "hermes/skills", "tree"),
    (".hermes/scripts", "hermes/scripts", "tree"),
    (".hermes/cron", "hermes/cron", "tree"),
    # Live Hermes plugins dir: only my own plugin.
    ("AppData/Local/hermes/plugins/swarm-gateway-guard", "hermes/plugins/swarm-gateway-guard", "tree"),
    ("AppData/Local/hermes/agent-hooks", "hermes/agent-hooks", "tree"),
    # Live Hermes cron script (job "Weekly Disk Cleanup (Sunday)"); the job itself is recreated per README.
    ("AppData/Local/hermes/scripts/disk-cleanup.py", "hermes/live-scripts/disk-cleanup.py", "file"),
    # Gateway auto-restart (vendor launcher can't be supervised); bootstrap runs its register-task.ps1.
    ("AppData/Local/hermes-watchdog", "hermes/gateway-watchdog", "tree"),
    # agy (Antigravity CLI): global rules are ~/.gemini/GEMINI.md (gemini-cli reads it too); skills only from its own dir.
    (".gemini/GEMINI.md", "agy/GEMINI.md", "file"),
    (".gemini/config/skills", "agy/skills", "tree"),
    (".gemini/config/mcp_config.json", "agy/mcp_config.json", "json"),
    # Extra skill dirs for agy; kept empty since 2026-11-24 (each harness loads only its own skills).
    (".gemini/config/skills.json", "agy/skills.json", "json"),
    (".gemini/config/hooks.json", "agy/hooks.json", "json"),
    (".gemini/config/hooks", "agy/hooks", "tree"),
    # Default model and permission settings; trustedWorkspaces is dropped (see MACHINE_LOCAL_KEYS).
    (".gemini/antigravity-cli/settings.json", "agy/settings.json", "json"),
    ("AGENTS.md", "shared/AGENTS.md", "file"),
    ("AppData/Local/noctty/config.ghostty", "noctty/config.ghostty", "file"),
    (".config/noctty", "noctty/dotconfig", "tree"),  # shaders, background images
    # Herdr app (herdr-app + herdr-core `hc`) user settings, personal layout/theme, and custom mods.
    # The app regenerates AGENTS.md, *.d.ts, jsconfig.json, frame/, icons/, installed.json and built-in
    # mods/themes on start, and view/state files are per machine.
    (".config/herdr-app/keys.json", "herdr/app/keys.json", "file"),
    (".config/herdr-app/settings.json", "herdr/app/settings.json", "file"),
    (".config/herdr-app/layouts/tui.json", "herdr/app/layouts/tui.json", "file"),
    (".config/herdr-app/themes/matrix.json", "herdr/app/themes/matrix.json", "file"),
    (".config/herdr-app/mods/tui", "herdr/app/mods/tui", "tree"),
    (".config/herdr-app/mods/html-open", "herdr/app/mods/html-open", "tree"),
    # Agent notes on this setup (Herdr never writes it): time-limit `herdr-app check`, layouts vs mods.
    (".config/herdr-app/AGENTS.local.md", "herdr/app/AGENTS.local.md", "file"),
    # Kills runaway `herdr-app check` processes (2026-11-27 incident, see its README); bootstrap registers it.
    ("AppData/Local/herdr-watchdog", "herdr/check-watchdog", "tree"),
    # Windows PowerShell 5.1 $PROFILE (codex wrapper, claude-code-mode, agy YOLO wrapper). Assumes OneDrive redirects Documents.
    ("OneDrive/Documents/WindowsPowerShell/Microsoft.PowerShell_profile.ps1",
     "machine/powershell/Microsoft.PowerShell_profile.ps1", "file"),
    # Git Bash ~/.bashrc (tmux PATH, agy YOLO wrapper).
    (".bashrc", "machine/bash/.bashrc", "file"),
    # UTF-8 stdio even under `python -I`; path assumes winget's per-user Python 3.14 install.
    ("AppData/Local/Programs/Python/Python314/Lib/site-packages/sitecustomize.py",
     "machine/python/sitecustomize.py", "file"),
    # Supply-chain delay: uv and bun skip releases younger than 7 days (npm 11.6 has no relative option).
    ("AppData/Roaming/uv/uv.toml", "machine/uv/uv.toml", "file"),
    (".bunfig.toml", "machine/bun/.bunfig.toml", "file"),
]
TOOL_DIRS = ["claude", "codex", "opencode", "hermes", "agy", "shared", "noctty", "herdr", "machine"]

# Global CLI packages, recorded in machine/packages.json for bootstrap.ps1 to reinstall.
NPM_GLOBAL = "AppData/Roaming/npm/node_modules"
BUN_GLOBAL = ".bun/install/global/package.json"
UV_TOOLS = "AppData/Roaming/uv/tools"

# Hermes reads skills from %LOCALAPPDATA%/hermes/skills. Only these workflow categories are
# published; personal ones (baby, personal, climate-finance, ...) stay private.
HERMES_SKILLS = "AppData/Local/hermes/skills"
HERMES_CATEGORIES = ["software-development", "opencode", "research", "engineering", "gloop", "unslop", "personal-wiki"]
HERMES_THIRD_PARTY = {"blogwatcher", "polymarket", "research-paper-writing", "rss-feeds"}

# claude.ai-synced skills live under skills/synced/<org>/; only my own are mirrored.
SYNCED_DIR = ".claude/skills/synced"
SYNCED_EXTRA_MINE = {"plan"}  # manifest leaves creatorType null, but I wrote it

EXCLUDE_NAMES = {"auth.json", ".env", "history.jsonl", "nul", "synced", ".git", "node_modules",
                 "__pycache__", ".pytest_cache", "sessions", "logs", "cache", ".DS_Store",
                 ".system",  # Codex's bundled OpenAI skills
                 ".trash",  # skills removed through /skills; never live
                 "fetch_drive.py", "fetch_emails.py",  # one-off Hermes scripts holding real Drive and Gmail ids
                 "gpui-kit.d.ts", "herdr.d.ts", "jsconfig.json"}  # Herdr app generated mod type files
EXCLUDE_GLOBS = ["*.sqlite", "*.sqlite-*", "*.db", "*.db-shm", "*.db-wal", "*.bak", "*.bak*",
                 "*.bak-*", "ocx-*.md",  # ocx-*.md: agents `ocx claude` writes on launch
                 "*.disabled", "*.draft", "*.pyc", "render-check*.png", "tmp_*",
                 "debug_*", ".env.*", "*.pem", "*.key"]

SENSITIVE_WORDS = {"key", "apikey", "token", "secret", "password", "passwd", "auth",
                   "authorization", "cookie", "credential", "credentials", "bearer", "pat"}
SENSITIVE_BLOCKS = {"env", "headers", "http_headers", "environment", "env_http_headers", "set"}
MACHINE_LOCAL_KEYS = {"trustedWorkspaces"}  # top-level JSON keys naming private folders on this machine only
PRIVATE_TABLES = {"projects"}  # Codex's trusted folders: private client and family paths, useless elsewhere
KEYBIND_TABLES = {"keys", "keybinds", "keybindings"}  # `key` in these is a key chord, not a secret

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_\-]{20,}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{40,}",
    r"fc-[0-9a-f]{24,}", r"AIza[0-9A-Za-z_\-]{35}", r"xox[abposr]-[A-Za-z0-9\-]{10,}",
    r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"eyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}",
    r"ya29\.[0-9A-Za-z_\-]{20,}", r"1//[0-9A-Za-z_\-]{30,}", r"GOCSPX-[A-Za-z0-9_\-]{20,}",
    r"(?i:bearer)\s+[A-Za-z0-9._\-]{24,}",
]
SECRET_RE = re.compile("|".join(f"(?:{p})" for p in SECRET_PATTERNS))
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Google file ids: 33 or 44 characters starting with 1, mixed case (so git and sha hashes don't match)
DRIVE_ID_RE = re.compile(r"(?<![\w-])(?=[\w-]*[A-Z])(?=[\w-]*[a-z])1[A-Za-z0-9_-]{32}(?:[A-Za-z0-9_-]{11})?(?![\w-])")
DRIVE_ID = "<DRIVE_ID>"
EMAIL_KEEP = re.compile(r"(?i)(noreply@anthropic\.com|@example\.(com|org)|@users\.noreply\.github\.com|^git@github\.com)$")


def is_excluded(relpath):
    parts = Path(relpath).parts
    if any(p in EXCLUDE_NAMES for p in parts):
        return True
    return any(fnmatch.fnmatch(p, g) for p in parts for g in EXCLUDE_GLOBS)


def _words(key):
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(key))
    return {w.lower() for w in re.split(r"[\s_\-.]+", spaced) if w}


def _is_sensitive_key(key):
    return bool(_words(key) & SENSITIVE_WORDS)


def _blank(value):
    if isinstance(value, dict):
        return {k: _blank(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_blank(v) for v in value]
    return R


def sanitize_json(obj):
    obj = copy.deepcopy(obj)
    if isinstance(obj, dict):
        for k in MACHINE_LOCAL_KEYS:
            obj.pop(k, None)

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if str(k).lower() in SENSITIVE_BLOCKS or (_is_sensitive_key(k) and not isinstance(v, (dict, list))):
                    node[k] = _blank(v)
                else:
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(obj)
    return obj


_TOML_HEADER = re.compile(r"""^\s*\[+((?:"[^"]*"|'[^']*'|[^\]"'])+)\]+\s*(?:#.*)?$""")  # quoted keys may hold brackets
_ASSIGN = re.compile(r"^(\s*)([\"']?[\w.\-]+[\"']?)(\s*[=:]\s*)(.*?)(,?)\s*$")


def sanitize_text_config(text):
    """Line-based sanitizer for TOML / YAML / JSONC."""
    out, toml_block, keybinds, private, yaml_block_indent = [], False, False, False, None
    for line in text.splitlines():
        header = _TOML_HEADER.match(line)
        if header:
            path = [p.strip().lower() for p in header.group(1).split(".")]
            private = path[0] in PRIVATE_TABLES
        if private:
            continue
        if header:
            toml_block = path[-1] in SENSITIVE_BLOCKS
            keybinds = path[0] in KEYBIND_TABLES  # herdr's [[keys.command]] key = "prefix+f"
            yaml_block_indent = None
            out.append(line)
            continue
        indent = len(line) - len(line.lstrip())
        if yaml_block_indent is not None and line.strip() and indent <= yaml_block_indent:
            yaml_block_indent = None
        m = _ASSIGN.match(line)
        if not m:
            out.append(line)
            continue
        lead, key, sep, value, comma = m.groups()
        bare = key.strip("\"'")
        v, block = value.strip(), bare.lower() in SENSITIVE_BLOCKS
        if block and v in ("", "{", "[", "|", ">"):
            yaml_block_indent = indent
            out.append(line)
            continue
        if v in ("", "{", "[", "''", '""'):  # empty, or opens a nested structure judged on its own lines
            out.append(line)
            continue
        if block:  # inline table / flow mapping, e.g. env = { FOO = "x" }
            out.append(f'{lead}{key}{sep}"{R}"{comma}')
            continue
        chord = keybinds and bare.lower() == "key"
        if toml_block or yaml_block_indent is not None or (_is_sensitive_key(bare) and not chord):
            quoted = value.strip()[:1] in ("'", '"')
            out.append(f'{lead}{key}{sep}{chr(34) + R + chr(34) if quoted else R}{comma}')
        else:
            out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def redact(text, mapping):
    for needle in sorted(mapping, key=len, reverse=True):
        if needle.isalpha():  # names: whole words only, so "Ann" never eats "Annual"
            text = re.sub(rf"(?<!\w){re.escape(needle)}(?!\w)", lambda _: mapping[needle], text)
        else:  # IDs and keys: anywhere, even glued to escapes like \x27
            text = text.replace(needle, mapping[needle])
    text = DRIVE_ID_RE.sub(DRIVE_ID, text)
    return EMAIL_RE.sub(lambda m: m.group(0) if EMAIL_KEEP.search(m.group(0)) else "<EMAIL>", text)


# C:\\Users\\, C:\Users\, C:/Users/, C--Users- (Claude slugs); any case, since Codex lowercases paths
_USER_PREFIX = r"((?i:Users)(?:\\\\|\\|/|-))"


def mask_home(text, user):
    """C:\\Users\\<name> -> C:\\Users\\<USER>, so paths restore onto any username."""
    return re.sub(rf"{_USER_PREFIX}(?i:{re.escape(user)})(?!\w)", lambda m: m.group(1) + "<USER>", text)


def unmask_home(text, user):
    # case-sensitive token: docs that literally say C:\Users\<user>\ stay as written
    return re.sub(rf"{_USER_PREFIX}<USER>", lambda m: m.group(1) + user, text)


def _js_pin(name, pkg_dir):
    # Exact installed version, so bootstrap cannot pull a newer (possibly compromised) release.
    manifest = pkg_dir / "package.json"
    version = json.loads(manifest.read_text(encoding="utf-8")).get("version") if manifest.exists() else None
    return f"{name}@{version}" if version else name


def _uv_pin(name, tool_dir):
    norm = re.sub(r"[-_.]+", "_", name).lower()
    for info in (tool_dir / "Lib" / "site-packages").glob("*.dist-info"):
        dist, _, version = info.name[:-len(".dist-info")].rpartition("-")
        if dist.lower() == norm:
            return f"{name}=={version}"
    return name


def global_packages(home):
    npm_root = home / NPM_GLOBAL
    names = []
    for d in sorted(npm_root.glob("*")):
        if d.name.startswith("@"):
            names += [f"{d.name}/{s.name}" for s in sorted(d.iterdir()) if s.is_dir() and not s.name.startswith(".")]
        elif d.is_dir() and not d.name.startswith("."):
            names.append(d.name)
    npm = [_js_pin(n, npm_root / n) for n in names]
    bun_manifest = home / BUN_GLOBAL
    bun_deps = json.loads(bun_manifest.read_text(encoding="utf-8")).get("dependencies", {}) \
        if bun_manifest.exists() else {}
    bun = [_js_pin(n, bun_manifest.parent / "node_modules" / n) for n in sorted(bun_deps)]
    uv = sorted(_uv_pin(tomllib.loads(r.read_text(encoding="utf-8"))["tool"]["requirements"][0]["name"], r.parent)
                for r in (home / UV_TOOLS).glob("*/uv-receipt.toml"))
    return {"npm": npm, "bun": bun, "uv": uv}


def scan_secrets(text):
    return [m.group(0)[:12] + "…" for m in SECRET_RE.finditer(text)]


def _read_text(path):
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return None


def _write(dest, data, mapping):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        dest.write_bytes(data)
    else:
        dest.write_text(mask_home(redact(data, mapping), HOME.name), encoding="utf-8", newline="")


def _copy_file(src, dest, mapping):
    text = _read_text(src)
    _write(dest, src.read_bytes() if text is None else text, mapping)


def _copy_tree(src, dest, mapping):
    # Assumption: a folder shipping its own LICENSE is a vendored third-party skill, not mine.
    vendored = {lic.parent for lic in src.rglob("LICENSE*") if lic.is_file()}
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if any(v == f.parent or v in f.parents for v in vendored):
            continue
        if f.is_file() and not is_excluded(rel.as_posix()):
            _copy_file(f, dest / rel, mapping)


def _copy_hermes_skills(src, dest, mapping, categories, exclude=frozenset()):
    manifest = src / ".bundled_manifest"
    bundled = {line.split(":")[0] for line in manifest.read_text(encoding="utf-8").splitlines()}         if manifest.exists() else set()
    for cat in categories:
        for skill in sorted((src / cat).rglob("SKILL.md")):
            if skill.parent.name not in bundled | set(exclude):
                _copy_tree(skill.parent, dest / skill.parent.relative_to(src), mapping)


def _synced_skills():
    base = HOME / SYNCED_DIR
    for org in base.glob("*"):
        manifest = org / "manifest.json"
        if not manifest.exists():
            continue
        for s in json.loads(manifest.read_text(encoding="utf-8")).get("skills", []):
            if s.get("creatorType") == "user" or s.get("name") in SYNCED_EXTRA_MINE:
                if (org / s["name"]).is_dir():
                    yield org / s["name"]


def build(mapping):
    for d in TOOL_DIRS:
        shutil.rmtree(ROOT / d, ignore_errors=True)
    missing = []
    for src_rel, dest_rel, kind in SOURCES:
        src, dest = HOME / src_rel, ROOT / dest_rel
        if not src.exists():
            missing.append(src_rel)
            continue
        if kind == "tree":
            _copy_tree(src, dest, mapping)
        elif kind == "file":
            _copy_file(src, dest, mapping)
        elif kind == "json":
            raw = src.read_text(encoding="utf-8")
            try:
                _write(dest, json.dumps(sanitize_json(json.loads(raw)), indent=2) + "\n", mapping)
            except json.JSONDecodeError:
                _write(dest, sanitize_text_config(raw), mapping)
        elif kind == "config":
            _write(dest, sanitize_text_config(src.read_text(encoding="utf-8")), mapping)
        elif kind == "mcp":
            servers = json.loads(src.read_text(encoding="utf-8")).get("mcpServers", {})
            _write(dest, json.dumps({"mcpServers": sanitize_json(servers)}, indent=2) + "\n", mapping)
    _write(ROOT / "machine" / "packages.json", json.dumps(global_packages(HOME), indent=2) + "\n", mapping)
    if (HOME / HERMES_SKILLS).exists():
        _copy_hermes_skills(HOME / HERMES_SKILLS, ROOT / "hermes" / "skills", mapping, HERMES_CATEGORIES,
                            HERMES_THIRD_PARTY)
    else:
        missing.append(HERMES_SKILLS)
    for skill in _synced_skills():
        _copy_tree(skill, ROOT / "claude" / "skills-synced" / skill.name, mapping)
    return missing


def scan_repo():
    """Scan every file `git add -A` would publish, not only the mirrored folders."""
    hits = []
    for rel in git("-c", "core.quotepath=off", "ls-files", "-z", "-co", "--exclude-standard").split("\0"):
        text = rel and (ROOT / rel).is_file() and _read_text(ROOT / rel)
        if text:
            hits += [(rel, h) for h in scan_secrets(text)]
    return hits


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout


def publish():
    """Commit everything, rebase onto the remote, push. Prints git's own error and returns 1 on failure."""
    try:
        git("add", "-A")
        if git("status", "--porcelain").strip():
            git("commit", "-m", f"sync {date.today().isoformat()}")
        git("fetch")
        if git("rev-list", "HEAD..@{u}").strip():
            try:
                git("rebase", "@{u}")
            except subprocess.CalledProcessError:
                # unchecked: if the rebase never started, this fails too and must not hide the real error
                subprocess.run(["git", "-C", str(ROOT), "rebase", "--abort"], capture_output=True)
                raise
        if not git("rev-list", "@{u}..HEAD").strip():
            print("no changes")
            return 0
        git("push")
    except subprocess.CalledProcessError as e:
        print(f"PUSH FAILED: {' '.join(e.cmd[3:])}\n{e.stdout}{e.stderr}")
        return 1
    print("pushed")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--push", action="store_true", help="commit and push when the scan is clean")
    args = ap.parse_args()
    mapping = json.loads(REDACTIONS.read_text(encoding="utf-8")) if REDACTIONS.exists() else {}
    missing = build(mapping)
    for m in missing:
        print(f"skip (not found): ~/{m}")
    index_problems = project_skills.Index(HOME, ROOT, HOME / "wiki").write()
    print("\n".join(index_problems) or "project skills index written")
    if any(p.startswith(project_skills.LEAK) for p in index_problems):
        print("ABORT: nothing committed.")
        return 1
    hits = scan_repo()
    for path, h in hits:
        print(f"SECRET? {path}: {h}")
    if hits:
        print(f"ABORT: {len(hits)} possible secret(s); nothing committed.")
        return 1
    print("scan clean")
    return publish() if args.push else 0


if __name__ == "__main__":
    sys.exit(main())
