"""Tests for launch_opencode.py (model pinning, opencode-go guard, dry-run)."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import launch_opencode  # noqa: E402


class LaunchOpencodeTests(unittest.TestCase):
    def test_pins_requested_model_and_preserves_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "model.json"
            src.write_text(json.dumps({
                "recent": [{"providerID": "opencode-go", "modelID": "other"}],
                "variant": {"opencode-go/deepseek-v4.1-flash": "high"},
            }), encoding="utf-8")
            state = launch_opencode.build_model_state("opencode-go/glm-5.3-flash", user_model_json=src)
            self.assertEqual(state["recent"], [{"providerID": "opencode-go", "modelID": "glm-5.3-flash"}])
            self.assertEqual(state["variant"], {"opencode-go/deepseek-v4.1-flash": "high"})

    def test_default_model_pins_high_variant(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "model.json"
            src.write_text(json.dumps({"variant": {
                "opencode-go/deepseek-v4.1-flash": "low", "opencode-go/glm-5.3": "default"}}), encoding="utf-8")
            build = launch_opencode.build_model_state
            flash = "opencode-go/deepseek-v4.1-flash"
            self.assertEqual(build(flash, user_model_json=src)["variant"][flash], "high")
            self.assertEqual(build(flash, user_model_json=src, variant="max")["variant"][flash], "max")
            # Other models keep the saved picker setting unless a variant is passed.
            self.assertEqual(build("opencode-go/glm-5.3", user_model_json=src)["variant"]["opencode-go/glm-5.3"], "default")

    def test_rejects_non_opencode_go_models(self):
        with self.assertRaises(ValueError):
            launch_opencode.build_model_state("anthropic/claude-opus-4")
        with self.assertRaises(ValueError):
            launch_opencode.build_model_state("deepseek-v4.1-flash")

    def test_opencode_zen_model_needs_explicit_allow(self):
        with self.assertRaises(ValueError) as ctx:
            launch_opencode.build_model_state("opencode/muse-ember-1.1-free")
        self.assertIn("--allow-opencode", str(ctx.exception))
        state = launch_opencode.build_model_state("opencode/muse-ember-1.1-free", allow_opencode=True)
        self.assertEqual(state["recent"], [{"providerID": "opencode", "modelID": "muse-ember-1.1-free"}])
        with self.assertRaises(ValueError):
            launch_opencode.build_model_state("openai/gpt-5", allow_opencode=True)

    def test_cli_allow_opencode_flag_pins_zen_model(self):
        p = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPTS / "launch_opencode.py"),
             "--model", "opencode/muse-ember-1.1-free", "--allow-opencode",
             "--prompt", "hi", "--dry-run"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["model_state"]["recent"][0]["providerID"], "opencode")

    def test_dry_run_prints_standalone_auto_and_goal_prompt(self):
        p = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPTS / "launch_opencode.py"),
             "--model", "opencode-go/glm-5.3-flash",
             "--prompt", "/goal Read brief.md",
             "--dry-run"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertIn("--standalone", out["cmd"])
        self.assertIn("--auto", out["cmd"])
        self.assertEqual(out["cmd"][-2:], ["-p", "/goal Read brief.md"])
        self.assertEqual(out["model_state"]["recent"][0]["modelID"], "glm-5.3-flash")

    def test_lanes_run_in_full_code_mode_and_keep_other_flags(self):
        def flags(value):
            env = {k: v for k, v in os.environ.items() if k != "OPENCODE_FLAGS"}
            if value:
                env["OPENCODE_FLAGS"] = value
            p = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / "launch_opencode.py"), "--prompt", "hi", "--dry-run"],
                               capture_output=True, text=True, encoding="utf-8", env=env)
            return json.loads(p.stdout)["env"]["OPENCODE_FLAGS"]
        self.assertEqual(flags(None), "full_codemode")
        self.assertEqual(flags("todo"), "todo,full_codemode")
        self.assertEqual(flags("-full_codemode"), "-full_codemode")  # the user's opt-out wins

    def test_lanes_never_auto_update_opencode(self):
        p = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / "launch_opencode.py"), "--prompt", "hi", "--dry-run"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(json.loads(p.stdout)["env"].get("OPENCODE_DISABLE_AUTOUPDATE"), "1")

    def test_cli_exits_2_on_disallowed_provider(self):
        p = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPTS / "launch_opencode.py"),
             "--model", "openai/gpt-5", "--prompt", "hi", "--dry-run"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(p.returncode, 2)
        self.assertIn("opencode-go", p.stderr)


if __name__ == "__main__":
    unittest.main()
