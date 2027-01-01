"""/brainstorm asks through each harness's own question picker, never as a typed list because a batch is large (2027-01-02)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# tool, questions per call (None: no cap), and whether the copy lists its allowed tools
COPIES = {
    "claude/skills/brainstorm": ("AskUserQuestion", 4, True),
    "codex/skills/brainstorm": ("request_user_input", 3, False),
    "opencode/skills/brainstorm": ("question", None, True),
    "agy/skills/brainstorm": ("ask_question", None, True),
    "hermes/skills/opencode/brainstorm": ("clarify", 5, False),
}


class BrainstormPickerTests(unittest.TestCase):
    def test_each_copy_asks_through_its_own_picker(self):
        for folder, (tool, cap, lists_tools) in COPIES.items():
            with self.subTest(folder):
                text = (ROOT / folder / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
                rule = text.split("**Presentation", 1)[1].split("\n- ", 1)[0]
                self.assertIn(f"`{tool}` tool", rule)
                self.assertIn(f"at most {cap} questions per call" if cap else "the whole batch in one call", rule)
                self.assertNotIn("When a batch is larger", text)
                self.assertNotIn("per-call cap", text)
                if lists_tools:
                    self.assertIn(f"\n  - {tool}\n", text.split("---", 2)[1])
                for other in {t for t, *_ in COPIES.values()} - {tool, "question"}:
                    self.assertNotIn(other, text)


if __name__ == "__main__":
    unittest.main()
