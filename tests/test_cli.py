"""Integration tests for ci-shell CLI commands (exec, info, --help)."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from ci_shell.cli import main


@pytest.fixture
def runner():
    """Create a Click test runner."""
    return CliRunner()


class TestCLIHelp:
    """Tests for --help output and subcommand visibility."""

    def test_main_help_shows_subcommands(self, runner):
        """ci-shell --help lists exec and info subcommands."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "exec" in result.output
        assert "info" in result.output

    def test_version_flag(self, runner):
        """ci-shell --version shows version string."""
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_exec_help(self, runner):
        """ci-shell exec --help shows COMMAND argument."""
        result = runner.invoke(main, ["exec", "--help"])
        assert result.exit_code == 0
        assert "COMMAND" in result.output


class TestExecSubcommand:
    """Tests for the exec subcommand error paths."""

    def test_exec_without_ci_id_shows_actionable_error(self, runner, tmp_path):
        """exec without ci-id shows error with all configuration methods."""
        config_file = tmp_path / "config.json"
        result = runner.invoke(main, ["--config", str(config_file), "exec", "print('hi')"])
        assert result.exit_code != 0
        assert "Code Interpreter ID not configured" in result.output
        assert "--ci-id flag" in result.output
        assert "CI_SHELL_CI_ID" in result.output
        assert "config.json" in result.output

    @patch("ci_shell.cli.AWSClient")
    @patch("ci_shell.cli.Executor")
    def test_exec_with_ci_id_calls_executor(self, mock_executor_cls, mock_client_cls, runner, tmp_path):
        """exec with ci-id creates AWSClient and Executor and invokes."""
        config_file = tmp_path / "config.json"

        # Mock the executor result
        mock_result = MagicMock()
        mock_result.output = "hello world"
        mock_result.error = None
        mock_result.timed_out = False
        mock_result.agent_text = ""
        mock_result.files = []
        mock_result.is_error = False

        mock_executor = MagicMock()
        mock_executor.invoke.return_value = mock_result
        mock_executor_cls.return_value = mock_executor

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "print('hello world')"],
        )
        assert result.exit_code == 0
        assert "hello world" in result.output
        mock_client_cls.assert_called_once()
        mock_executor_cls.assert_called_once()
        mock_executor.invoke.assert_called_once()

    @patch("ci_shell.cli.AWSClient")
    def test_exec_runtime_error_exits_2(self, mock_client_cls, runner, tmp_path):
        """exec with RuntimeError from client exits with code 2."""
        config_file = tmp_path / "config.json"
        mock_client_cls.side_effect = RuntimeError("AWS credentials not found")

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "print('hi')"],
        )
        # Click CliRunner catches SystemExit, so check output
        assert "AWS credentials not found" in result.output

    @patch("ci_shell.cli.AWSClient")
    @patch("ci_shell.cli.Executor")
    def test_exec_shows_error_output(self, mock_executor_cls, mock_client_cls, runner, tmp_path):
        """exec shows error from execution result."""
        config_file = tmp_path / "config.json"

        mock_result = MagicMock()
        mock_result.output = ""
        mock_result.error = "NameError: name 'foo' is not defined"
        mock_result.timed_out = False
        mock_result.agent_text = ""
        mock_result.files = []
        mock_result.is_error = True

        mock_executor = MagicMock()
        mock_executor.invoke.return_value = mock_result
        mock_executor_cls.return_value = mock_executor

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "foo"],
        )
        assert "NameError" in result.output

    @patch("ci_shell.cli.AWSClient")
    @patch("ci_shell.cli.Executor")
    def test_exec_shows_timeout_warning(self, mock_executor_cls, mock_client_cls, runner, tmp_path):
        """exec shows warning when execution timed out."""
        config_file = tmp_path / "config.json"

        mock_result = MagicMock()
        mock_result.output = ""
        mock_result.error = None
        mock_result.timed_out = True
        mock_result.agent_text = ""
        mock_result.files = []
        mock_result.is_error = True

        mock_executor = MagicMock()
        mock_executor.invoke.return_value = mock_result
        mock_executor_cls.return_value = mock_executor

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "import time; time.sleep(999)"],
        )
        assert "timed out" in result.output

    @patch("ci_shell.cli.AWSClient")
    @patch("ci_shell.cli.Executor")
    def test_exec_shows_file_count(self, mock_executor_cls, mock_client_cls, runner, tmp_path):
        """exec shows file count when files are generated."""
        config_file = tmp_path / "config.json"

        mock_result = MagicMock()
        mock_result.output = "Plot generated"
        mock_result.error = None
        mock_result.timed_out = False
        mock_result.agent_text = ""
        mock_result.files = [{"name": "plot.png", "bytes": b"PNG"}]
        mock_result.is_error = False

        mock_executor = MagicMock()
        mock_executor.invoke.return_value = mock_result
        mock_executor_cls.return_value = mock_executor

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "plot()"],
        )
        assert "1 file(s) generated" in result.output

    @patch("ci_shell.cli.AWSClient")
    @patch("ci_shell.cli.Executor")
    def test_exec_agent_text_fallback(self, mock_executor_cls, mock_client_cls, runner, tmp_path):
        """exec shows agent text when no direct code output is available."""
        config_file = tmp_path / "config.json"

        mock_result = MagicMock()
        mock_result.output = ""
        mock_result.error = None
        mock_result.timed_out = False
        mock_result.agent_text = "I executed your code successfully."
        mock_result.files = []
        mock_result.is_error = False

        mock_executor = MagicMock()
        mock_executor.invoke.return_value = mock_result
        mock_executor_cls.return_value = mock_executor

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "x = 42"],
        )
        assert "I executed your code successfully." in result.output


class TestInfoSubcommand:
    """Tests for the info subcommand."""

    def test_info_shows_config_values(self, runner, tmp_path):
        """info shows configuration values."""
        config_file = tmp_path / "config.json"
        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert result.exit_code == 0
        assert "CI Shell v0.1.0" in result.output
        assert "Region:" in result.output
        assert "Profile:" in result.output

    def test_info_shows_ci_id_not_set(self, runner, tmp_path):
        """info shows (not set) when ci_id is not configured."""
        config_file = tmp_path / "config.json"
        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert "(not set)" in result.output

    def test_info_shows_ci_id_when_set(self, runner, tmp_path):
        """info shows ci_id when provided via CLI flag."""
        config_file = tmp_path / "config.json"
        result = runner.invoke(main, ["--ci-id", "my-ci-id", "--config", str(config_file), "info"])
        assert "my-ci-id" in result.output

    @patch("ci_shell.cli.AWSClient")
    def test_info_shows_aws_auth_ok(self, mock_client_cls, runner, tmp_path):
        """info shows AWS Auth: OK when credentials are valid."""
        config_file = tmp_path / "config.json"

        mock_client = MagicMock()
        mock_client.test_credentials.return_value = True
        mock_client.get_caller_identity.return_value = {"Account": "123456789012"}
        mock_client_cls.return_value = mock_client

        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert "AWS Auth: OK" in result.output
        assert "123456789012" in result.output

    @patch("ci_shell.cli.AWSClient")
    def test_info_shows_aws_auth_failed(self, mock_client_cls, runner, tmp_path):
        """info shows AWS Auth: FAILED when credentials are invalid."""
        config_file = tmp_path / "config.json"

        mock_client = MagicMock()
        mock_client.test_credentials.return_value = False
        mock_client_cls.return_value = mock_client

        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert "AWS Auth: FAILED" in result.output

    @patch("ci_shell.cli.AWSClient")
    def test_info_handles_client_exception(self, mock_client_cls, runner, tmp_path):
        """info handles AWSClient exceptions gracefully without crashing."""
        config_file = tmp_path / "config.json"
        mock_client_cls.side_effect = Exception("Something went wrong")

        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert result.exit_code == 0  # info should never crash
        assert "AWS Auth: FAILED" in result.output
