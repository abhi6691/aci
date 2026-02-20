"""Unit tests for multi-line input detection (is_incomplete, get_continuation_prompt)."""

import pytest

from ci_shell.multiline import is_incomplete, get_continuation_prompt


class TestIsIncomplete:
    """Tests for is_incomplete() bracket/quote/continuation detection."""

    # ── Basic complete commands ──────────────────────────────────────

    def test_complete_command(self):
        """Simple command is complete."""
        assert is_incomplete("ls -la") is False

    def test_empty_string(self):
        """Empty string is complete."""
        assert is_incomplete("") is False

    # ── Parentheses ──────────────────────────────────────────────────

    def test_open_paren(self):
        """Unclosed parenthesis is incomplete."""
        assert is_incomplete("echo (") is True

    def test_closed_paren(self):
        """Balanced parentheses are complete."""
        assert is_incomplete("echo (hello)") is False

    def test_nested_parens_open(self):
        """Nested unclosed parenthesis is incomplete."""
        assert is_incomplete("foo((bar)") is True

    def test_nested_parens_closed(self):
        """Fully nested closed parentheses are complete."""
        assert is_incomplete("foo((bar))") is False

    # ── Square brackets ──────────────────────────────────────────────

    def test_open_bracket(self):
        """Unclosed square bracket is incomplete."""
        assert is_incomplete("arr = [") is True

    def test_closed_bracket(self):
        """Balanced square brackets are complete."""
        assert is_incomplete("arr = [1, 2]") is False

    # ── Curly braces ────────────────────────────────────────────────

    def test_open_brace(self):
        """Unclosed curly brace is incomplete."""
        assert is_incomplete("dict = {") is True

    def test_closed_brace(self):
        """Balanced curly braces are complete."""
        assert is_incomplete("dict = {}") is False

    # ── Mixed brackets ──────────────────────────────────────────────

    def test_mixed_brackets_incomplete(self):
        """Mixed unclosed brackets are incomplete."""
        assert is_incomplete("foo([") is True

    def test_mixed_brackets_complete(self):
        """Mixed balanced brackets are complete."""
        assert is_incomplete("foo([1, 2])") is False

    # ── Single quotes ───────────────────────────────────────────────

    def test_open_single_quote(self):
        """Unclosed single quote is incomplete."""
        assert is_incomplete("echo '") is True

    def test_closed_single_quote(self):
        """Balanced single quotes are complete."""
        assert is_incomplete("echo 'hello'") is False

    # ── Double quotes ───────────────────────────────────────────────

    def test_open_double_quote(self):
        """Unclosed double quote is incomplete."""
        assert is_incomplete('echo "') is True

    def test_closed_double_quote(self):
        """Balanced double quotes are complete."""
        assert is_incomplete('echo "hello"') is False

    # ── Backslash continuation ──────────────────────────────────────

    def test_backslash_continuation(self):
        """Trailing backslash indicates line continuation."""
        assert is_incomplete("echo \\") is True

    def test_no_backslash_continuation(self):
        """No trailing backslash is complete."""
        assert is_incomplete("echo hello") is False

    # ── Brackets inside strings ─────────────────────────────────────

    def test_brackets_inside_double_string(self):
        """Brackets inside double-quoted strings are ignored."""
        assert is_incomplete('"hello (world"') is False

    def test_brackets_inside_single_string(self):
        """Brackets inside single-quoted strings are ignored."""
        assert is_incomplete("'hello (world'") is False

    # ── Escaped quotes ──────────────────────────────────────────────

    def test_escaped_quote_in_string(self):
        """Escaped quote inside string doesn't close it."""
        # "it's" with escaped apostrophe: "it\'s" in double quotes
        assert is_incomplete('"it\\\'s"') is False

    # ── Triple quotes ───────────────────────────────────────────────

    def test_open_triple_double_quote(self):
        """Unclosed triple double quote is incomplete."""
        assert is_incomplete('"""hello') is True

    def test_closed_triple_double_quote(self):
        """Balanced triple double quotes are complete."""
        assert is_incomplete('"""hello"""') is False

    def test_open_triple_single_quote(self):
        """Unclosed triple single quote is incomplete."""
        assert is_incomplete("'''hello") is True

    def test_closed_triple_single_quote(self):
        """Balanced triple single quotes are complete."""
        assert is_incomplete("'''hello'''") is False

    # ── Complex combinations ────────────────────────────────────────

    def test_multiline_function_call(self):
        """Multi-line function call with unclosed paren."""
        assert is_incomplete("foo(\n  bar,\n  baz,") is True

    def test_complete_multiline_function(self):
        """Complete multi-line function call."""
        assert is_incomplete("foo(\n  bar,\n  baz\n)") is False

    def test_dict_literal_incomplete(self):
        """Incomplete dict literal."""
        assert is_incomplete('{"key": "value",') is True

    def test_dict_literal_complete(self):
        """Complete dict literal."""
        assert is_incomplete('{"key": "value"}') is False


class TestGetContinuationPrompt:
    """Tests for get_continuation_prompt."""

    def test_returns_dots(self):
        """Continuation prompt is dots of the specified width."""
        assert get_continuation_prompt(5) == "....."

    def test_width_zero(self):
        """Width 0 returns empty string."""
        assert get_continuation_prompt(0) == ""

    def test_width_matches_prompt(self):
        """Width matches typical prompt length."""
        prompt_width = len("ci-shell:name> ")
        result = get_continuation_prompt(prompt_width)
        assert len(result) == prompt_width
