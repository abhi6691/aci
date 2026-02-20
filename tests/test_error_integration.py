"""Integration tests for error handling in CLI commands.

Tests that CLI commands properly handle SessionExpiredError, CredentialError,
NetworkError, and other error paths via the Click test runner.
"""

from unittest.mock import MagicMock, patch, PropertyMock

import pytest
from click.testing import CliRunner

from ci_shell.agentcore import AgentCoreClient, CommandResult
from ci_shell.cli import main
from ci_shell.errors import (
    CIShellError,
    CredentialError,
    NetworkError,
    SessionExpiredError,
)


@pytest.fixture
def runner():
    """Create a Click test runner."""
    return CliRunner()


@pytest.fixture
def mock_config(tmp_path, monkeypatch):
    """Provide a valid config file with ci_id set."""
    config_dir = tmp_path / "ci-shell"
    config_dir.mkdir()
    config_file = config_dir / "config.json"
    config_file.write_text('{"ci_id": "test-ci", "region": "us-west-2", "profile": "test"}')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return config_file


def _mock_session():
    """Create a mock session object for SessionManager.get_or_create."""
    session = MagicMock()
    session.name = "test-session"
    session.session_id = "sess-abc123"
    session.expires_at = "2099-01-01T00:00:00Z"
    return session


class TestExecErrorRecovery:
    """Tests for 'ci-shell exec' error handling."""

    @patch("ci_shell.cli.InteractiveShell")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_exec_credential_error(
        self, mock_client_prop, mock_session_cls, mock_shell, runner, mock_config
    ):
        """Credential error shows actionable message on stderr with exit code 2."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        mock_boto.invoke_code_interpreter.side_effect = CredentialError()

        result = runner.invoke(main, [
            "--config", str(mock_config), "exec", "ls -la"
        ])

        assert result.exit_code == 2
        assert "aws configure" in result.output.lower() or "Error" in result.output

    @patch("ci_shell.cli.InteractiveShell")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_exec_network_error(
        self, mock_client_prop, mock_session_cls, mock_shell, runner, mock_config
    ):
        """Network error shows connection failed message with exit code 2."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        mock_boto.invoke_code_interpreter.side_effect = NetworkError()

        result = runner.invoke(main, [
            "--config", str(mock_config), "exec", "ls -la"
        ])

        assert result.exit_code == 2
        assert "Connection failed" in result.output or "Error" in result.output


class TestUploadErrorRecovery:
    """Tests for 'ci-shell upload' error handling."""

    @patch("ci_shell.cli.FileTransferManager")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_upload_file_not_found(
        self, mock_client_prop, mock_session_cls, mock_transfer_cls, runner, mock_config
    ):
        """Upload of nonexistent file shows error with exit code 1."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        result = runner.invoke(main, [
            "--config", str(mock_config), "upload", "/nonexistent/file.txt"
        ])

        assert result.exit_code == 1
        assert "not found" in result.output.lower() or "Error" in result.output.lower()

    @patch("ci_shell.cli.FileTransferManager")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_upload_api_error(
        self, mock_client_prop, mock_session_cls, mock_transfer_cls, runner, mock_config, tmp_path
    ):
        """Upload API error shows error with exit code 2."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        # Create a real file to upload
        test_file = tmp_path / "test.txt"
        test_file.write_text("hello")

        mock_transfer = MagicMock()
        mock_transfer.upload.side_effect = RuntimeError("API error")
        mock_transfer_cls.return_value = mock_transfer

        result = runner.invoke(main, [
            "--config", str(mock_config), "upload", str(test_file)
        ])

        assert result.exit_code == 2


class TestDownloadErrorRecovery:
    """Tests for 'ci-shell download' error handling."""

    @patch("ci_shell.cli.FileTransferManager")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_download_api_error(
        self, mock_client_prop, mock_session_cls, mock_transfer_cls, runner, mock_config, tmp_path
    ):
        """Download API error shows error with exit code 2."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        mock_transfer = MagicMock()
        mock_transfer.download.side_effect = RuntimeError("Download failed")
        mock_transfer_cls.return_value = mock_transfer

        result = runner.invoke(main, [
            "--config", str(mock_config), "download", "remote.txt", str(tmp_path / "local.txt")
        ])

        assert result.exit_code == 2


class TestExitCodes:
    """Tests for correct exit codes across different error types."""

    @patch("ci_shell.cli.InteractiveShell")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_exit_code_1_on_command_error(
        self, mock_client_prop, mock_session_cls, mock_shell, runner, mock_config
    ):
        """Command that reports error returns exit code 1."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        # Mock invoke_code_interpreter to return an error result
        mock_boto.invoke_code_interpreter.return_value = {
            "stream": iter([{
                "result": {
                    "structuredContent": {
                        "stdout": "",
                        "stderr": "command not found",
                        "exitCode": 127,
                    },
                    "isError": True,
                }
            }])
        }

        result = runner.invoke(main, [
            "--config", str(mock_config), "exec", "nonexistent_command"
        ])

        assert result.exit_code == 1

    @patch("ci_shell.cli.InteractiveShell")
    @patch("ci_shell.cli.SessionManager")
    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_cli_exit_code_2_on_system_error(
        self, mock_client_prop, mock_session_cls, mock_shell, runner, mock_config
    ):
        """System/API error returns exit code 2."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        mock_mgr = MagicMock()
        session = _mock_session()
        mock_mgr.get_or_create.return_value = (session, False)
        mock_session_cls.return_value = mock_mgr

        mock_boto.invoke_code_interpreter.side_effect = CIShellError("API failure")

        result = runner.invoke(main, [
            "--config", str(mock_config), "exec", "ls"
        ])

        assert result.exit_code == 2

    def test_cli_exit_code_0_on_success(self, runner, mock_config):
        """Successful exec returns exit code 0."""
        with patch.object(AgentCoreClient, "client", new_callable=PropertyMock) as mock_client_prop, \
             patch("ci_shell.cli.SessionManager") as mock_session_cls:

            mock_boto = MagicMock()
            mock_client_prop.return_value = mock_boto

            mock_mgr = MagicMock()
            session = _mock_session()
            mock_mgr.get_or_create.return_value = (session, False)
            mock_session_cls.return_value = mock_mgr

            mock_boto.invoke_code_interpreter.return_value = {
                "stream": iter([{
                    "result": {
                        "structuredContent": {
                            "stdout": "file1.txt\n",
                            "stderr": "",
                            "exitCode": 0,
                        },
                        "isError": False,
                    }
                }])
            }

            result = runner.invoke(main, [
                "--config", str(mock_config), "exec", "ls"
            ])

            assert result.exit_code == 0
