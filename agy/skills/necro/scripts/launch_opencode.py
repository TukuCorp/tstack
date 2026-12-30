"""Launch an interactive OpenCode v2 lane pinned to a specific opencode-go model.

Full `opencode` TUI reports status to hc (`working`/`idle`) and supports `/goal`,
but has no `--model` flag and reads its startup model from `$XDG_STATE_HOME/opencode/model.json`
(`recent[0]`). This wrapper creates an isolated temporary state dir with that model pinned
(with the user's `variant` map; the default model is pinned to `high` thinking), then runs `opencode --standalone --auto -p <prompt>`.

Usage:
    python -X utf8 launch_opencode.py --model opencode-go/deepseek-v4.1-flash --prompt "..."
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile


DEFAULT_MODEL = "opencode-go/deepseek-v4.1-flash"
DEFAULT_VARIANT = "high"  # thinking effort for DEFAULT_MODEL, whatever the TUI picker last saved


def resolve_opencode_exe():
    if os.name == "nt":
        npm_bin = (
            pathlib.Path.home()
            / "AppData" / "Roaming" / "npm" / "node_modules"
            / "@opencode" / "cli" / "bin" / "opencode.exe"
        )
        if npm_bin.is_file():
            return str(npm_bin)
    found = shutil.which("opencode")
    if not found:
        print("launch_opencode.py: opencode executable not found on PATH", file=sys.stderr)
        sys.exit(2)
    return found


def build_model_state(model_slug, user_model_json=None, allow_opencode=False, variant=None):
    if "/" not in model_slug:
        raise ValueError(f"model must be provider/model, got {model_slug!r}")
    provider, model_id = model_slug.split("/", 1)
    if provider == "opencode" and not allow_opencode:
        raise ValueError(f"opencode/* (Zen) models need --allow-opencode, passed only when the user named the model; got {model_slug!r}")
    if provider not in ("opencode-go", "opencode"):
        raise ValueError(f"only opencode-go/* models (or a user-named opencode/* model) are allowed, got {model_slug!r}")
    variants = {}
    src = user_model_json or (pathlib.Path.home() / ".local" / "state" / "opencode" / "model.json")
    if src.is_file():
        try:
            data = json.loads(src.read_text(encoding="utf-8"))
            if isinstance(data.get("variant"), dict):
                variants = data["variant"]
        except (OSError, json.JSONDecodeError):
            pass
    if variant is None and model_slug == DEFAULT_MODEL:
        variant = DEFAULT_VARIANT
    if variant:
        variants[model_slug] = variant
    return {
        "recent": [{"providerID": provider, "modelID": model_id}],
        "variant": variants,
    }


def lane_flags(current):
    """OPENCODE_FLAGS with full Code Mode on (off in OpenCode releases): shell, files and web run as scripts in `execute`."""
    flags = [f for f in (current or "").split(",") if f]
    if not {"full_codemode", "-full_codemode"} & set(flags):
        flags.append("full_codemode")
    return ",".join(flags)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Launch an interactive OpenCode necro lane.")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help=f"OpenCode Go model slug (default: {DEFAULT_MODEL})")
    ap.add_argument("--variant",
                    help=f"Thinking effort, e.g. low, high, max (default: {DEFAULT_VARIANT} for {DEFAULT_MODEL}, else the saved setting)")
    ap.add_argument("--allow-opencode", action="store_true",
                    help="Also accept an opencode/* (OpenCode Zen) model; only when the user named it")
    ap.add_argument("--prompt", required=True, help="Initial prompt (prefix with '/goal ' for goal mode)")
    ap.add_argument("--dry-run", action="store_true", help="Print resolved command and state JSON, then exit")
    a = ap.parse_args(argv)

    try:
        state = build_model_state(a.model, allow_opencode=a.allow_opencode, variant=a.variant)
    except ValueError as exc:
        print(f"launch_opencode.py: {exc}", file=sys.stderr)
        return 2

    exe = resolve_opencode_exe()
    cmd = [exe, "--standalone", "--auto", "-p", a.prompt]
    # No auto-update in lanes: closing one mid-update left opencode.exe a stub (2026-12-30).
    lane_env = {"OPENCODE_FLAGS": lane_flags(os.environ.get("OPENCODE_FLAGS")), "OPENCODE_DISABLE_AUTOUPDATE": "1"}
    if a.dry_run:
        print(json.dumps({"cmd": cmd, "model_state": state, "env": lane_env}, indent=2))
        return 0

    tmp = tempfile.mkdtemp(prefix="necro-oc-")
    try:
        oc_state = pathlib.Path(tmp) / "opencode"
        oc_state.mkdir(parents=True, exist_ok=True)
        (oc_state / "model.json").write_text(json.dumps(state), encoding="utf-8")
        env = os.environ.copy()
        env["XDG_STATE_HOME"] = tmp
        env.update(lane_env)
        env["WIKI_NO_NOTE"] = "lane"  # lanes don't log to the wiki timeline; note.py honours this
        return subprocess.call(cmd, env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
