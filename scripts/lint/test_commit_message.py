"""The commit-msg hook refuses a credit to an agent and accepts one to a person."""

import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / ".githooks/commit-msg"
PEOPLE = ("Co-authored-by: Ana Raider <ana@x.org>",
          "Co-authored-by: Claude Dupont <claude.dupont@univ.fr>",
          "Co-authored-by: Claude-Marie Roy <cm@univ.fr>",
          "Co-authored-by: Ana <ana@openai.com>",
          "Co-authored-by: Claude Botrel <cb@univ.fr>",
          "Co-authored-by: Aider Agirre <aider@ehu.eus>",
          "Signed-off-by: Jean-Claude Roy",
          "Assisted-by: Ana Raider",
          "Assisted-by: Claude Dupont",
          "Co-authored-by: dependabot[bot] <support@github.com>")
AGENTS = ("Co-Authored-By: Claude <noreply@anthropic.com>",
          "Co-Authored-By: Claude Opus 4.5 (1M context) <noreply@anthropic.com>",
          "Co-authored-by: A New Model Name <noreply@anthropic.com>",
          "Co-authored-by: Claude",
          "Assisted-by: Claude:claude-opus-4-5",
          "Generated-by: claude-code",
          "Assisted-by: an AI agent",
          "Co-authored-by: OpenAI Codex <codex@openai.com>",
          "Co-authored-by: Cursor Agent <cursoragent@cursor.com>",
          "Co-authored-by: aider (gpt-5) <aider@aider.chat>",
          "Co-authored-by: copilot-swe-agent[bot] <198982749+Copilot@users.noreply.github.com>",
          "Co-authored-by: Claude Helper <209825114+claude[bot]@users.noreply.github.com>",
          "Co-authored-by: Autofix <175728472+Copilot@users.noreply.github.com>",
          "Co-authored-by: Copilot Autofix powered by AI <x@y.org>",
          "Co-authored-by: Claude Sonnet 4 Thinking <claude@anthropic.com>",
          "Co-authored-by: Claude Assistant <x@y.org>",
          "Co-authored-by: OpenAI GPT-5 <gpt@openai.com>",
          "Co-authored-by: Anthropic Claude <claude@anthropic.com>",
          "Assisted-by: Claude Code with Opus",
          "Generated-by: OpenAI's ChatGPT",
          "Generated-by: https://claude.com/claude-code",
          "Generated with [Claude Code](https://claude.com/claude-code)")


class CommitMessageTests(unittest.TestCase):
    def accepted(self, line: str) -> bool:
        with tempfile.TemporaryDirectory() as folder:
            message = Path(folder) / "message"
            message.write_text(f"fix: keep the title\n\n{line}\n", encoding="utf-8")
            return subprocess.run(["sh", str(HOOK), str(message)], capture_output=True).returncode == 0

    def test_only_a_credit_to_an_agent_is_refused(self):
        for lines, accepted in ((PEOPLE, True), (AGENTS, False)):
            for line in lines:
                with self.subTest(line):
                    self.assertEqual(self.accepted(line), accepted)


if __name__ == "__main__":
    unittest.main()
