"""Unit tests for OutputFormatter display methods."""

from unittest.mock import patch, call

import pytest

from ci_shell.agentcore import CommandResult
from ci_shell.output import OutputFormatter


class TestDisplayResult:
    """Tests for OutputFormatter.display_result."""

    @patch("ci_shell.output.click")
    def test_display_result_stdout_only(self, mock_click):
        """stdout is displayed directly via click.echo."""
        fmt = OutputFormatter()
        result = CommandResult(stdout="hello\n")
        fmt.display_result(result)
        mock_click.echo.assert_called_with("hello\n")

    @patch("ci_shell.output.click")
    def test_display_result_stderr_red_prefixed(self, mock_click):
        """stderr is red-colored with [stderr] prefix, sent to err stream."""
        fmt = OutputFormatter()
        result = CommandResult(stderr="warning")
        mock_click.style.return_value = "[stderr] warning"
        fmt.display_result(result)
        mock_click.style.assert_called_with("[stderr] warning", fg="red")
        mock_click.echo.assert_called_with("[stderr] warning", err=True)

    @patch("ci_shell.output.click")
    def test_display_result_both_stdout_stderr(self, mock_click):
        """Both stdout and stderr are displayed."""
        fmt = OutputFormatter()
        result = CommandResult(stdout="output", stderr="error")
        mock_click.style.return_value = "[stderr] error"
        fmt.display_result(result)
        # Should have multiple echo calls: one for stdout, one for stderr
        assert mock_click.echo.call_count >= 2

    @patch("ci_shell.output.click")
    def test_display_result_content_text_fallback(self, mock_click):
        """content_text is displayed when stdout is empty."""
        fmt = OutputFormatter()
        result = CommandResult(content_text="42\n")
        fmt.display_result(result)
        mock_click.echo.assert_called_with("42\n")

    @patch("ci_shell.output.click")
    def test_display_result_content_text_not_shown_when_stdout(self, mock_click):
        """content_text is NOT displayed when stdout is present."""
        fmt = OutputFormatter()
        result = CommandResult(stdout="hello", content_text="42")
        fmt.display_result(result)
        # Only stdout should be echoed, not content_text
        calls = mock_click.echo.call_args_list
        assert any(c == call("hello") for c in calls)
        assert not any(c == call("42") for c in calls)

    @patch("ci_shell.output.click")
    def test_display_result_error_without_stderr(self, mock_click):
        """is_error without stderr shows generic error indicator."""
        fmt = OutputFormatter()
        result = CommandResult(is_error=True)
        mock_click.style.return_value = "[error] Command failed"
        fmt.display_result(result)
        mock_click.style.assert_called_with("[error] Command failed", fg="red")

    @patch("ci_shell.output.click")
    def test_display_result_multiline_stderr(self, mock_click):
        """Multi-line stderr has each line prefixed."""
        fmt = OutputFormatter()
        result = CommandResult(stderr="line1\nline2")
        fmt.display_result(result)
        # style should be called twice (once per line)
        assert mock_click.style.call_count == 2


class TestDisplayTimeout:
    """Tests for OutputFormatter.display_timeout."""

    @patch("ci_shell.output.click")
    def test_display_timeout_yellow(self, mock_click):
        """Timeout message is yellow and sent to stderr."""
        fmt = OutputFormatter()
        mock_click.style.return_value = "Command timed out"
        fmt.display_timeout()
        mock_click.style.assert_called_with("Command timed out", fg="yellow")
        mock_click.echo.assert_called_with("Command timed out", err=True)


class TestDisplayExitCode:
    """Tests for OutputFormatter.display_exit_code."""

    @patch("ci_shell.output.click")
    def test_display_exit_code_zero(self, mock_click):
        """Exit code 0 is displayed as '0'."""
        fmt = OutputFormatter()
        fmt.display_exit_code(0)
        mock_click.echo.assert_called_with("0")

    @patch("ci_shell.output.click")
    def test_display_exit_code_nonzero(self, mock_click):
        """Exit code 127 is displayed as '127'."""
        fmt = OutputFormatter()
        fmt.display_exit_code(127)
        mock_click.echo.assert_called_with("127")


class TestDisplayWelcome:
    """Tests for OutputFormatter.display_welcome."""

    @patch("ci_shell.output.click")
    def test_display_welcome_format(self, mock_click):
        """Welcome message has correct format with session name, region, expiry."""
        fmt = OutputFormatter()
        fmt.display_welcome("quick-fox", "us-west-2", "7h 45m")
        mock_click.echo.assert_called_with(
            "ci-shell:quick-fox (us-west-2) -- expires in 7h 45m"
        )


class TestDisplayCancelled:
    """Tests for OutputFormatter.display_cancelled."""

    @patch("ci_shell.output.click")
    def test_display_cancelled_yellow(self, mock_click):
        """Cancelled message is yellow and sent to stderr."""
        fmt = OutputFormatter()
        mock_click.style.return_value = "\nCommand cancelled."
        fmt.display_cancelled()
        mock_click.style.assert_called_with("\nCommand cancelled.", fg="yellow")
        mock_click.echo.assert_called_with("\nCommand cancelled.", err=True)


class TestVerboseMode:
    """Tests for verbose mode."""

    def test_verbose_mode_default_off(self):
        """Verbose mode is off by default."""
        fmt = OutputFormatter()
        assert fmt.verbose is False

    def test_verbose_mode_on(self):
        """Verbose mode can be enabled."""
        fmt = OutputFormatter(verbose=True)
        assert fmt.verbose is True
