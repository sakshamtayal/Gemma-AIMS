"""Tests for NyayaBot AI prompt builder and token estimator."""

import os
import tempfile
import unittest
from packages.ai.errors import ConfigurationError, ContextOverflowError
from packages.ai.prompt import PromptBuilder, count_tokens


class TestPrompt(unittest.TestCase):

    def test_count_tokens(self):
        # Test count_tokens formula: (len(text) + 3) // 4
        self.assertEqual(count_tokens(""), 0)
        self.assertEqual(count_tokens("a"), 1)
        self.assertEqual(count_tokens("abc"), 1)
        self.assertEqual(count_tokens("abcd"), 1)
        self.assertEqual(count_tokens("abcde"), 2)
        self.assertEqual(count_tokens("abcdefgh"), 2)
        self.assertEqual(count_tokens("abcdefghi"), 3)

    def test_format_history(self):
        history = [
            {"role": "user", "content": "hello"},
            ("assistant", "hi there"),
            "system-level log or custom message",
        ]
        formatted = PromptBuilder.format_history(history)
        expected = (
            "User: hello\n"
            "Assistant: hi there\n"
            "system-level log or custom message"
        )
        self.assertEqual(formatted, expected)

    def test_prompt_builder_rendering_no_history(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            template_path = os.path.join(tmp_dir, "test_tpl.txt")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write("System: Case ID is {{ case_id }}.")

            builder = PromptBuilder(template_dir=tmp_dir)
            rendered = builder.render(
                template_name="test_tpl.txt",
                context={"case_id": "case-456"},
                history=[],
                max_tokens=10,
                context_ceiling=100,
            )
            self.assertEqual(rendered, "System: Case ID is case-456.")

    def test_prompt_builder_rendering_history_in_template(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            template_path = os.path.join(tmp_dir, "test_tpl_history.j2")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write(
                    "System: Instructions.\n"
                    "{% for msg in history %}"
                    "{{ msg.role }}: {{ msg.content }}\n"
                    "{% endfor %}"
                )

            builder = PromptBuilder(template_dir=tmp_dir)
            history = [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hi"},
            ]
            rendered = builder.render(
                template_name="test_tpl_history",
                context={},
                history=history,
                max_tokens=5,
                context_ceiling=100,
            )
            expected = "System: Instructions.\nuser: hello\nassistant: hi\n"
            self.assertEqual(rendered, expected)

    def test_prompt_builder_appending_history(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            template_path = os.path.join(tmp_dir, "test_tpl_append.txt")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write("System: System directive.")

            builder = PromptBuilder(template_dir=tmp_dir)
            history = [
                {"role": "user", "content": "ping"},
                {"role": "assistant", "content": "pong"},
            ]
            rendered = builder.render(
                template_name="test_tpl_append.txt",
                context={},
                history=history,
                max_tokens=5,
                context_ceiling=100,
            )
            expected = "System: System directive.\n\nUser: ping\nAssistant: pong"
            self.assertEqual(rendered, expected)

    def test_prompt_builder_sliding_window_truncation(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            template_path = os.path.join(tmp_dir, "test_tpl_sliding.txt")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write("System directive.")

            builder = PromptBuilder(template_dir=tmp_dir)
            # System directive has length 17 chars -> 5 tokens
            # max_tokens = 5
            # Remaining budget for history is context_ceiling (15) - 5 - 5 = 5 tokens (max 17 chars)
            # msg1 has "extremely long message that will definitely exceed" (approx 50+ chars -> 13+ tokens)
            # msg2 has "short" -> "User: short" (11 chars -> 3 tokens)
            # Since msg1 + msg2 exceeds budget, msg1 should be truncated.
            history = [
                {"role": "user", "content": "extremely long message that will definitely exceed"},
                {"role": "user", "content": "short"},
            ]
            rendered = builder.render(
                template_name="test_tpl_sliding.txt",
                context={},
                history=history,
                max_tokens=5,
                context_ceiling=15,
            )
            expected = "System directive.\n\nUser: short"
            self.assertEqual(rendered, expected)

    def test_prompt_builder_context_overflow(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            template_path = os.path.join(tmp_dir, "test_tpl_overflow.txt")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write("System: Instruction.")

            builder = PromptBuilder(template_dir=tmp_dir)
            # System: Instruction. has length 19 chars -> 5 tokens
            # If max_tokens is 10 and ceiling is 10: total is 15 tokens. Exceeds ceiling.
            # Even with empty history, it must fail.
            with self.assertRaises(ContextOverflowError):
                builder.render(
                    template_name="test_tpl_overflow.txt",
                    context={},
                    history=[],
                    max_tokens=10,
                    context_ceiling=10,
                )

    def test_template_not_found(self):
        builder = PromptBuilder()
        with self.assertRaises(ConfigurationError):
            builder.render(
                template_name="nonexistent_template_xyz",
                context={},
                history=[],
                max_tokens=10,
                context_ceiling=100,
            )
