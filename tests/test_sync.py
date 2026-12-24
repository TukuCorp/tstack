import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sync  # noqa: E402


class FilterTests(unittest.TestCase):
    def test_excludes_secret_and_noise_paths(self):
        for p in [
            "auth.json", "sub/.env", "x.sqlite", "agent.db", "agent.db-wal",
            "history.jsonl", "sessions/a.json", "logs/x.log", "node_modules/a/b.js",
            "__pycache__/m.pyc", "banana/.pytest_cache/README.md", "plan.md.bak-interview", "config.toml.bak.20260927",
            "ask.md.disabled", "SOUL.md.draft", "report/render-check-fixed.png",
            "a/nul", "agents/.bak-20260831-170927/x.md", ".system/skill/SKILL.md",
        ]:
            self.assertTrue(sync.is_excluded(p), p)

    def test_keeps_setup_files(self):
        for p in ["SKILL.md", "agents/ask.md", "hooks/inline-script-guard.py",
                  "plugins/axi-gh-axi.js", "scripts/cc-nightly.py", "references/x.md"]:
            self.assertFalse(sync.is_excluded(p), p)


class CopyTreeTests(unittest.TestCase):
    def test_skips_vendored_skills_that_ship_a_license(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            src, dest = Path(tmp, "src"), Path(tmp, "dest")
            (src / "mine").mkdir(parents=True)
            (src / "mine" / "SKILL.md").write_text("mine", encoding="utf-8")
            (src / "vendored" / "scripts").mkdir(parents=True)
            (src / "vendored" / "SKILL.md").write_text("x", encoding="utf-8")
            (src / "vendored" / "LICENSE.txt").write_text("x", encoding="utf-8")
            (src / "vendored" / "scripts" / "a.py").write_text("x", encoding="utf-8")
            sync._copy_tree(src, dest, {})
            self.assertTrue((dest / "mine" / "SKILL.md").exists())
            self.assertFalse((dest / "vendored").exists())


class HermesSkillsTests(unittest.TestCase):
    def test_copies_own_skills_in_allowed_categories_only(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            src, dest = Path(tmp, "skills"), Path(tmp, "dest")
            for rel in ["software-development/plan", "software-development/systematic-debugging",
                        "baby/feeding-log", ".archive/software-development/old"]:
                (src / rel).mkdir(parents=True)
                (src / rel / "SKILL.md").write_text(rel, encoding="utf-8")
            (src / ".bundled_manifest").write_text("systematic-debugging:abc123\n", encoding="utf-8")
            (src / "software-development" / "vendored-thing").mkdir(parents=True)
            (src / "software-development" / "vendored-thing" / "SKILL.md").write_text("x", encoding="utf-8")
            sync._copy_hermes_skills(src, dest, {}, ["software-development"], exclude={"vendored-thing"})
            self.assertFalse((dest / "software-development" / "vendored-thing").exists())
            self.assertTrue((dest / "software-development" / "plan" / "SKILL.md").exists())
            self.assertFalse((dest / "software-development" / "systematic-debugging").exists())
            self.assertFalse((dest / "baby").exists())
            self.assertFalse((dest / ".archive").exists())


class SanitizeJsonTests(unittest.TestCase):
    def test_redacts_sensitive_keys_and_whole_env_headers_blocks(self):
        src = {
            "model": "opus",
            "env": {"HARMLESS_NAME": "value", "N": "1"},
            "mcpServers": {"fc": {"command": "firecrawl-mcp",
                                  "env": {"FIRECRAWL_API_KEY": "fc-abc"},
                                  "headers": {"Authorization": "Bearer x"}}},
            "provider": {"apiKey": "sk-123", "baseURL": "https://x"},
            "permissions": {"allow": ["Bash(ls)"]},
        }
        out = sync.sanitize_json(src)
        self.assertEqual(out["model"], "opus")
        self.assertEqual(out["env"], {"HARMLESS_NAME": "<REDACTED>", "N": "<REDACTED>"})
        self.assertEqual(out["mcpServers"]["fc"]["env"]["FIRECRAWL_API_KEY"], "<REDACTED>")
        self.assertEqual(out["mcpServers"]["fc"]["headers"]["Authorization"], "<REDACTED>")
        self.assertEqual(out["mcpServers"]["fc"]["command"], "firecrawl-mcp")
        self.assertEqual(out["provider"]["apiKey"], "<REDACTED>")
        self.assertEqual(out["provider"]["baseURL"], "https://x")
        self.assertEqual(out["permissions"]["allow"], ["Bash(ls)"])

    def test_does_not_mutate_input(self):
        src = {"token": "abc"}
        sync.sanitize_json(src)
        self.assertEqual(src, {"token": "abc"})

    def test_drops_machine_local_folder_lists(self):
        # agy's trustedWorkspaces names private project folders and only means something on this machine
        out = sync.sanitize_json({"model": "Gemini 4 Neon (Medium)", "trustedWorkspaces": ["C:\\x\\client"]})
        self.assertEqual(out, {"model": "Gemini 4 Neon (Medium)"})


class AgyTests(unittest.TestCase):
    def test_agy_settings_are_mirrored(self):
        # carries the default model (Gemini 4 Neon) to a new machine
        self.assertIn((".gemini/antigravity-cli/settings.json", "agy/settings.json", "json"), sync.SOURCES)


class SanitizeTextConfigTests(unittest.TestCase):
    def test_toml(self):
        src = ('model = "gpt"\napi_key = "sk-1"\n[mcp_servers.fc.env]\nFOO = "bar"\n'
               '[mcp_servers.fc]\ncommand = "fc"\nbearer_token_env_var = "X"\n'
               '[shell_environment_policy.set]\nSHA = "abc"\n')
        out = sync.sanitize_text_config(src)
        self.assertIn('model = "gpt"', out)
        self.assertIn('api_key = "<REDACTED>"', out)
        self.assertIn('FOO = "<REDACTED>"', out)
        self.assertIn('command = "fc"', out)
        self.assertIn('bearer_token_env_var = "<REDACTED>"', out)
        self.assertIn('SHA = "<REDACTED>"', out)

    def test_keybinding_tables_keep_their_key_chords(self):
        src = ('[[keys.command]]\nkey = "prefix+f"\ncommand = "x"\n'
               '[provider]\nkey = "sk-1"\n')
        out = sync.sanitize_text_config(src)
        self.assertIn('key = "prefix+f"', out)
        self.assertIn('key = "<REDACTED>"', out)

    def test_codex_trusted_projects_are_dropped(self):
        # [projects.'<path>'] names private client and family folders; this repo is public (2026-12-22)
        src = ("model = \"gpt\"\n[projects.'c:\\users\\me\\client-x']\ntrust_level = \"trusted\"\n\n"
               "[plugins.\"a@b\"]\nenabled = true\n")
        out = sync.sanitize_text_config(src)
        self.assertNotIn("client-x", out)
        self.assertNotIn("trust_level", out)
        self.assertIn('[plugins."a@b"]\nenabled = true', out)

    def test_table_headers_with_brackets_or_comments_are_still_recognised(self):
        src = ("[projects.'c:/x/client [a]']\ntrust_level = \"trusted\"\n[projects.'c:/x/ok'] # note\nn = 1\n"
               "[mcp.env] # keys\nFOO = \"bar\"\n[tui]\ntheme = \"dark\"\n")
        self.assertEqual(sync.sanitize_text_config(src),
                         '[mcp.env] # keys\nFOO = "<REDACTED>"\n[tui]\ntheme = "dark"\n')

    def test_empty_values_are_not_replaced_by_a_placeholder(self):
        # restore.py would otherwise write "<REDACTED>" into fields that were meant to be empty
        self.assertEqual(sync.sanitize_text_config("api_key: ''\ntoken = \"\"\n"), "api_key: ''\ntoken = \"\"\n")

    def test_yaml(self):
        src = "model: x\nopenrouter_api_key: abc123\nenv:\n  SLACK: xyz\n  OTHER: 2\nname: me\n"
        out = sync.sanitize_text_config(src)
        self.assertIn("model: x", out)
        self.assertIn("openrouter_api_key: <REDACTED>", out)
        self.assertIn("  SLACK: <REDACTED>", out)
        self.assertIn("  OTHER: <REDACTED>", out)
        self.assertIn("name: me", out)


class RedactTests(unittest.TestCase):
    def test_applies_map_and_masks_emails(self):
        out = sync.redact("Send to boss@acme.com, sheet 1AbC_xyz, ask Jane",
                          {"1AbC_xyz": "<SHEET_ID>", "Jane": "<APPROVER>"})
        self.assertEqual(out, "Send to <EMAIL>, sheet <SHEET_ID>, ask <APPROVER>")

    def test_matches_whole_words_only(self):
        self.assertEqual(sync.redact("Ann approved in Annual", {"Ann": "<SUPERVISOR>"}),
                         "<SUPERVISOR> approved in Annual")

    def test_ids_match_inside_escaped_text(self):
        self.assertEqual(sync.redact(r"'\x271-AbC9_x\x27'", {"1-AbC9_x": "<ID>"}), r"'\x27<ID>\x27'")

    def test_google_file_ids_are_masked(self):
        for fid in ("1" + "aB3_" * 8, "1" + "aB3-" * 10 + "xYz"):
            self.assertEqual(sync.redact(f'"{fid}"', {}), '"<DRIVE_ID>"')
        sha = "1" + "a" * 39
        self.assertEqual(sync.redact(sha, {}), sha)

    def test_keeps_noreply_and_example_emails(self):
        s = "noreply@anthropic.com you@example.com ssh -T git@github.com"
        self.assertEqual(sync.redact(s, {}), s)


class ScanTests(unittest.TestCase):
    def test_flags_known_secret_shapes(self):
        for s in ["sk-ant-api03-" + "a" * 40, "ghp_" + "A" * 36, "github_pat_" + "a" * 50,
                  "fc-" + "0123456789abcdef" * 2, "AIza" + "B" * 35, "xoxb-" + "1234-5678-abcd",
                  "AKIA" + "ABCDEFGHIJKLMNOP", "-----BEGIN RSA " + "PRIVATE KEY-----",
                  "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxIn0.abcdefghijklmnop"]:
            self.assertTrue(sync.scan_secrets(s), s)

    def test_scan_covers_every_file_a_push_would_publish(self):
        # --push stages the whole repo, so a secret outside the mirrored folders must abort too (2026-12-22)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            Path(tmp, ".gitignore").write_text("private/\n", encoding="utf-8")
            for rel in ("research/note.md", "private/note.md"):
                Path(tmp, rel).parent.mkdir()
                Path(tmp, rel).write_text("AKIA" + "ABCDEFGHIJKLMNOP", encoding="utf-8")
            with mock.patch.object(sync, "ROOT", Path(tmp)):
                self.assertEqual([p for p, _ in sync.scan_repo()], ["research/note.md"])

    def test_ignores_placeholders(self):
        self.assertEqual(sync.scan_secrets('api_key = "<REDACTED>" sk-... fc-YOUR_KEY'), [])


class PushTests(unittest.TestCase):
    """Real git: a bare remote that moved on since the last sync (the 2026-12-13 push failure)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.run_git(self.tmp, "init", "-q", "--bare", "-b", "main", "remote.git")
        for name in ("mine", "other"):
            self.run_git(self.tmp, "clone", "-q", "remote.git", name)
            for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
                self.run_git(self.tmp / name, "config", k, v)
            if name == "mine":
                self.commit("mine", "a.txt", "1")
                self.run_git(self.tmp / "mine", "push", "-q", "-u", "origin", "HEAD:main")

    def tearDown(self):
        self._tmp.cleanup()

    def run_git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout

    def commit(self, repo, name, text):
        (self.tmp / repo / name).write_text(text, encoding="utf-8")
        self.run_git(self.tmp / repo, "add", "-A")
        self.run_git(self.tmp / repo, "commit", "-qm", name)

    def test_rebases_onto_a_remote_that_moved(self):
        self.commit("other", "b.txt", "2")
        self.run_git(self.tmp / "other", "push", "-q", "origin", "HEAD:main")
        (self.tmp / "mine" / "c.txt").write_text("3", encoding="utf-8")
        with mock.patch.object(sync, "ROOT", self.tmp / "mine"):
            self.assertEqual(sync.publish(), 0)
        files = self.run_git(self.tmp / "remote.git", "ls-tree", "--name-only", "main").split()
        self.assertEqual(files, ["a.txt", "b.txt", "c.txt"])

    def test_failure_says_why_and_leaves_no_rebase_behind(self):
        self.commit("other", "a.txt", "theirs")
        self.run_git(self.tmp / "other", "push", "-q", "origin", "HEAD:main")
        (self.tmp / "mine" / "a.txt").write_text("ours", encoding="utf-8")
        out = io.StringIO()
        with mock.patch.object(sync, "ROOT", self.tmp / "mine"), contextlib.redirect_stdout(out):
            self.assertEqual(sync.publish(), 1)
        self.assertIn("CONFLICT", out.getvalue())
        self.assertFalse((self.tmp / "mine/.git/rebase-merge").exists())

    def test_reports_the_original_error_when_a_rebase_never_starts(self):
        self.commit("other", "b.txt", "2")
        self.run_git(self.tmp / "other", "push", "-q", "origin", "HEAD:main")
        hook = self.tmp / "mine/.git/hooks/pre-rebase"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho hook-says-no >&2\nexit 1\n", encoding="utf-8", newline="\n")
        hook.chmod(0o755)
        out = io.StringIO()
        with mock.patch.object(sync, "ROOT", self.tmp / "mine"), contextlib.redirect_stdout(out):
            self.assertEqual(sync.publish(), 1)
        self.assertIn("hook-says-no", out.getvalue())


class PrivacyTests(unittest.TestCase):
    def test_claude_memory_is_not_published(self):
        # Memory moved to the private wiki repo (raw/claude-memory); this repo is public
        self.assertFalse([s for s, _, _ in sync.SOURCES if "/memory" in s])

    def test_hermes_config_and_persona_come_from_the_live_home(self):
        # HERMES_HOME is %LOCALAPPDATA%/hermes; ~/.hermes is a leftover the agent does not read
        live = {dest: src for src, dest, _ in sync.SOURCES}
        self.assertEqual(live["hermes/config.yaml"], "AppData/Local/hermes/config.yaml")
        self.assertEqual(live["hermes/SOUL.md"], "AppData/Local/hermes/SOUL.md")

    def test_mirror_holds_no_private_paths_or_file_ids(self):
        root = Path(sync.__file__).resolve().parent
        listed = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files"], cwd=root, capture_output=True,
                                text=True, encoding="utf-8", check=True).stdout.splitlines()
        hits = []
        for rel in listed:
            text = sync._read_text(root / rel) if (root / rel).is_file() else None
            if text and (sync.DRIVE_ID_RE.search(text) or (rel == "codex/config.toml" and "[projects." in text)):
                hits.append(rel)
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
