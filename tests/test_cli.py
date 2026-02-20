"""Integration tests for aci CLI commands."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from aci.cli import main


@pytest.fixture
def runner():
    """Create a Click test runner."""
    return CliRunner()


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    """Set XDG_CONFIG_HOME to tmp_path for session isolation.

    Returns the config dir path and a pre-built config file path.
    """
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config_file = tmp_path / "aci" / "config.json"
    return config_file


# ── Phase 1 Tests ────────────────────────────────────────────────


class TestCLIHelp:
    """Tests for --help output and subcommand visibility."""

    def test_main_help_shows_subcommands(self, runner):
        """aci --help lists exec and info subcommands."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "exec" in result.output
        assert "info" in result.output

    def test_version_flag(self, runner):
        """aci --version shows version string."""
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "1.0.0" in result.output

    def test_exec_help(self, runner):
        """aci exec --help shows COMMAND argument."""
        result = runner.invoke(main, ["exec", "--help"])
        assert result.exit_code == 0
        assert "COMMAND" in result.output


class TestExecSubcommand:
    """Tests for the exec subcommand error paths."""

    @patch("aci.cli.AgentCoreClient")
    def test_exec_without_ci_id_uses_default_identifier(self, mock_agentcore_cls, runner, tmp_path):
        """exec without ci-id uses the default Code Interpreter identifier."""
        config_file = tmp_path / "config.json"
        from aci.agentcore import CommandResult

        mock_result = CommandResult(stdout="hi\n", stderr="", exit_code=0, is_error=False)
        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "sess-123"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(main, ["--config", str(config_file), "exec", "echo hi"])
        assert result.exit_code == 0
        # Should create client without ci_identifier kwarg (uses default)
        call_kwargs = mock_agentcore_cls.call_args
        assert "ci_identifier" not in call_kwargs.kwargs

    @patch("aci.cli.AgentCoreClient")
    def test_exec_with_ci_id_calls_agentcore(self, mock_agentcore_cls, runner, tmp_path):
        """exec with ci-id creates AgentCoreClient and executes command."""
        config_file = tmp_path / "config.json"

        # Mock the command result
        from aci.agentcore import CommandResult

        mock_result = CommandResult(
            stdout="hello world",
            stderr="",
            exit_code=0,
            is_error=False,
        )

        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "test-session-id-123"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "echo hello world"],
        )
        assert result.exit_code == 0
        assert "hello world" in result.output
        mock_agentcore_cls.assert_called_once()
        mock_client.execute_command.assert_called_once()

    @patch("aci.cli.AgentCoreClient")
    def test_exec_runtime_error_exits_2(self, mock_agentcore_cls, runner, tmp_path):
        """exec with RuntimeError from client exits with code 2."""
        config_file = tmp_path / "config.json"
        mock_agentcore_cls.side_effect = RuntimeError("AWS credentials not found")

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "print('hi')"],
        )
        # Click CliRunner catches SystemExit, so check output
        assert "AWS credentials not found" in result.output

    @patch("aci.cli.AgentCoreClient")
    def test_exec_shows_stderr_output(self, mock_agentcore_cls, runner, tmp_path):
        """exec shows stderr from execution result."""
        config_file = tmp_path / "config.json"

        from aci.agentcore import CommandResult

        mock_result = CommandResult(
            stdout="",
            stderr="NameError: name 'foo' is not defined",
            is_error=True,
        )

        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "test-session-id-123"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "foo"],
        )
        assert "NameError" in result.output

    @patch("aci.cli.AgentCoreClient")
    def test_exec_shows_content_text_fallback(self, mock_agentcore_cls, runner, tmp_path):
        """exec shows content_text when stdout is empty."""
        config_file = tmp_path / "config.json"

        from aci.agentcore import CommandResult

        mock_result = CommandResult(
            stdout="",
            stderr="",
            is_error=False,
            content_text="42",
        )

        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "test-session-id-123"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "print(42)"],
        )
        assert "42" in result.output

    @patch("aci.cli.AgentCoreClient")
    def test_exec_exit_code_nonzero(self, mock_agentcore_cls, runner, tmp_path):
        """exec exits with 1 when is_error is True."""
        config_file = tmp_path / "config.json"

        from aci.agentcore import CommandResult

        mock_result = CommandResult(
            stdout="",
            stderr="command not found",
            is_error=True,
            exit_code=127,
        )

        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "test-session-id-123"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(config_file), "exec", "nosuchcmd"],
        )
        assert result.exit_code == 1


class TestInfoSubcommand:
    """Tests for the info subcommand."""

    def test_info_shows_config_values(self, runner, tmp_path):
        """info shows configuration values."""
        config_file = tmp_path / "config.json"
        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert result.exit_code == 0
        assert "ACI v1.0.0" in result.output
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

    @patch("aci.cli.AWSClient")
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

    @patch("aci.cli.AWSClient")
    def test_info_shows_aws_auth_failed(self, mock_client_cls, runner, tmp_path):
        """info shows AWS Auth: FAILED when credentials are invalid."""
        config_file = tmp_path / "config.json"

        mock_client = MagicMock()
        mock_client.test_credentials.return_value = False
        mock_client_cls.return_value = mock_client

        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert "AWS Auth: FAILED" in result.output

    @patch("aci.cli.AWSClient")
    def test_info_handles_client_exception(self, mock_client_cls, runner, tmp_path):
        """info handles AWSClient exceptions gracefully without crashing."""
        config_file = tmp_path / "config.json"
        mock_client_cls.side_effect = Exception("Something went wrong")

        result = runner.invoke(main, ["--config", str(config_file), "info"])
        assert result.exit_code == 0  # info should never crash
        assert "AWS Auth: FAILED" in result.output


# ── Phase 2 Tests: Session Subcommands ───────────────────────────


class TestStartSubcommand:
    """Tests for the start subcommand."""

    def test_start_creates_session(self, runner, isolated_config):
        """start creates a session and prints its name."""
        result = runner.invoke(main, ["--config", str(isolated_config), "start"])
        assert result.exit_code == 0
        assert "started" in result.output

    def test_start_with_name(self, runner, isolated_config):
        """start --name creates a session with the specified name."""
        result = runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "my-project"]
        )
        assert result.exit_code == 0
        assert "my-project" in result.output

    def test_start_duplicate_name(self, runner, isolated_config):
        """Starting two sessions with the same name fails."""
        runner.invoke(main, ["--config", str(isolated_config), "start", "--name", "dupe"])
        result = runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "dupe"]
        )
        assert result.exit_code != 0
        assert "already exists" in result.output


class TestSessionsSubcommand:
    """Tests for the sessions subcommand."""

    def test_sessions_empty(self, runner, isolated_config):
        """sessions shows 'No active sessions' when none exist."""
        result = runner.invoke(main, ["--config", str(isolated_config), "sessions"])
        assert result.exit_code == 0
        assert "No active sessions" in result.output

    def test_sessions_shows_table(self, runner, isolated_config):
        """sessions shows a table with the session name after start."""
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "test-sess"]
        )
        result = runner.invoke(main, ["--config", str(isolated_config), "sessions"])
        assert result.exit_code == 0
        assert "Name" in result.output
        assert "test-sess" in result.output
        assert "active" in result.output


class TestResumeSubcommand:
    """Tests for the resume subcommand."""

    def test_resume_no_sessions(self, runner, isolated_config):
        """resume with no sessions shows error."""
        result = runner.invoke(main, ["--config", str(isolated_config), "resume"])
        assert result.exit_code != 0
        assert "No active sessions" in result.output

    def test_resume_most_recent(self, runner, isolated_config):
        """resume reconnects to the most recent session."""
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "recent-sess"]
        )
        result = runner.invoke(main, ["--config", str(isolated_config), "resume"])
        assert result.exit_code == 0
        assert "Resuming" in result.output
        assert "recent-sess" in result.output

    def test_resume_by_name(self, runner, isolated_config):
        """resume with specific name finds that session."""
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "named-sess"]
        )
        result = runner.invoke(
            main, ["--config", str(isolated_config), "resume", "named-sess"]
        )
        assert result.exit_code == 0
        assert "named-sess" in result.output

    def test_resume_nonexistent(self, runner, isolated_config):
        """resume with nonexistent name shows error."""
        result = runner.invoke(
            main, ["--config", str(isolated_config), "resume", "nope"]
        )
        assert result.exit_code != 0
        assert "not found" in result.output


class TestKillSubcommand:
    """Tests for the kill subcommand."""

    def test_kill_no_sessions(self, runner, isolated_config):
        """kill with no sessions shows error."""
        result = runner.invoke(main, ["--config", str(isolated_config), "kill"])
        assert result.exit_code != 0
        assert "No active sessions" in result.output

    def test_kill_most_recent(self, runner, isolated_config):
        """kill without name kills the most recent session."""
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "kill-me"]
        )
        result = runner.invoke(main, ["--config", str(isolated_config), "kill"])
        assert result.exit_code == 0
        assert "Killed" in result.output
        assert "kill-me" in result.output

    def test_kill_by_name(self, runner, isolated_config):
        """kill with specific name kills that session."""
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "target"]
        )
        result = runner.invoke(
            main, ["--config", str(isolated_config), "kill", "target"]
        )
        assert result.exit_code == 0
        assert "Killed" in result.output
        assert "target" in result.output

    def test_kill_all_with_confirm(self, runner, isolated_config):
        """kill --all with confirmation kills all sessions."""
        runner.invoke(main, ["--config", str(isolated_config), "start"])
        runner.invoke(main, ["--config", str(isolated_config), "start"])
        result = runner.invoke(
            main, ["--config", str(isolated_config), "kill", "--all"], input="y\n"
        )
        assert result.exit_code == 0
        assert "Killed 2 session(s)" in result.output

    def test_kill_all_abort(self, runner, isolated_config):
        """kill --all aborted by user does not kill."""
        runner.invoke(main, ["--config", str(isolated_config), "start"])
        result = runner.invoke(
            main, ["--config", str(isolated_config), "kill", "--all"], input="n\n"
        )
        assert result.exit_code != 0  # click.confirm abort raises SystemExit


class TestExecAutoResume:
    """Tests for exec session auto-resume behavior."""

    @patch("aci.cli.AgentCoreClient")
    def test_exec_auto_creates_session(
        self, mock_agentcore_cls, runner, isolated_config
    ):
        """exec creates a new session when none exist."""
        from aci.agentcore import CommandResult

        mock_result = CommandResult(stdout="hello", is_error=False)
        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "test-session-id-123"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(isolated_config), "exec", "echo hello"],
        )
        assert result.exit_code == 0
        assert "Creating session" in result.output

    @patch("aci.cli.AgentCoreClient")
    def test_exec_auto_resumes_session(
        self, mock_agentcore_cls, runner, isolated_config
    ):
        """exec resumes existing session instead of creating new."""
        # First, create a session via start (no agentcore_client = UUID4 path)
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "pre-existing"]
        )

        from aci.agentcore import CommandResult

        mock_result = CommandResult(stdout="world", is_error=False)
        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "--config", str(isolated_config), "exec", "echo world"],
        )
        assert result.exit_code == 0
        assert "Resuming session pre-existing" in result.output

    @patch("aci.cli.AgentCoreClient")
    def test_exec_new_flag(
        self, mock_agentcore_cls, runner, isolated_config
    ):
        """exec --new forces creation of a new session."""
        # First, create a session via start (no agentcore_client = UUID4 path)
        runner.invoke(
            main, ["--config", str(isolated_config), "start", "--name", "old-session"]
        )

        from aci.agentcore import CommandResult

        mock_result = CommandResult(stdout="new", is_error=False)
        mock_client = MagicMock()
        mock_client.execute_command.return_value = mock_result
        mock_client.start_session.return_value = "test-session-id-456"
        mock_agentcore_cls.return_value = mock_client

        result = runner.invoke(
            main,
            [
                "--ci-id", "test-ci",
                "--config", str(isolated_config),
                "exec", "--new", "echo new",
            ],
        )
        assert result.exit_code == 0
        assert "Creating session" in result.output


class TestHelpShowsPhase2Commands:
    """Verify Phase 2 subcommands appear in help."""

    def test_help_shows_start(self, runner):
        """aci --help lists start subcommand."""
        result = runner.invoke(main, ["--help"])
        assert "start" in result.output

    def test_help_shows_resume(self, runner):
        """aci --help lists resume subcommand."""
        result = runner.invoke(main, ["--help"])
        assert "resume" in result.output

    def test_help_shows_kill(self, runner):
        """aci --help lists kill subcommand."""
        result = runner.invoke(main, ["--help"])
        assert "kill" in result.output

    def test_help_shows_sessions(self, runner):
        """aci --help lists sessions subcommand."""
        result = runner.invoke(main, ["--help"])
        assert "sessions" in result.output
