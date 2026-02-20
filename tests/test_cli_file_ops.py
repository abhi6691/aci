"""CLI integration tests for upload and download subcommands."""

from pathlib import Path
from unittest.mock import MagicMock, PropertyMock, patch

import pytest
from click.testing import CliRunner

from aci.cli import main
from aci.file_transfer import TransferResult
from aci.session import SessionRecord


@pytest.fixture
def runner():
    """Create a Click test runner."""
    return CliRunner()


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    """Set XDG_CONFIG_HOME to tmp_path for session isolation."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config_file = tmp_path / "aci" / "config.json"
    return config_file


@pytest.fixture
def mock_session():
    """Create a mock SessionRecord."""
    return SessionRecord(
        session_id="test-session-123",
        name="test-session",
        region="us-west-2",
        created_at="2026-01-01T00:00:00Z",
        expires_at="2026-01-01T08:00:00Z",
        last_used_at="2026-01-01T00:00:00Z",
    )


# ── Help Tests ──────────────────────────────────────────────────


class TestFileOpsHelp:
    """Tests for upload/download visibility in help output."""

    def test_upload_shows_in_help(self, runner):
        """aci --help lists upload subcommand."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "upload" in result.output

    def test_download_shows_in_help(self, runner):
        """aci --help lists download subcommand."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "download" in result.output

    def test_upload_help(self, runner):
        """aci upload --help shows arguments and --force flag."""
        result = runner.invoke(main, ["upload", "--help"])
        assert result.exit_code == 0
        assert "LOCAL_PATH" in result.output
        assert "--force" in result.output

    def test_download_help(self, runner):
        """aci download --help shows arguments and --force flag."""
        result = runner.invoke(main, ["download", "--help"])
        assert result.exit_code == 0
        assert "REMOTE_PATH" in result.output
        assert "--force" in result.output


# ── Upload Tests ────────────────────────────────────────────────


class TestUploadSubcommand:
    """Tests for the upload subcommand."""

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_upload_without_ci_id_uses_default(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Upload without ci-id proceeds using default identifier."""
        config_file = tmp_path / "config.json"
        test_file = tmp_path / "test.txt"
        test_file.write_text("content")

        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        mock_transfer = MagicMock()
        mock_transfer.upload.return_value = TransferResult(
            success=True,
            path=str(test_file),
            remote_path="test.txt",
            size=7,
            is_binary=False,
        )
        mock_ft.return_value = mock_transfer

        result = runner.invoke(
            main,
            ["--config", str(config_file), "upload", str(test_file)],
        )

        assert result.exit_code == 0
        # Should create client without ci_identifier kwarg (uses default)
        call_kwargs = mock_ac.call_args
        assert "ci_identifier" not in call_kwargs.kwargs

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_upload_single_file(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Upload single file shows success message."""
        # Setup mocks
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.upload.return_value = TransferResult(
            success=True,
            path=str(tmp_path / "data.csv"),
            remote_path="data.csv",
            size=100,
            is_binary=False,
        )
        mock_ft.return_value = transfer

        test_file = tmp_path / "data.csv"
        test_file.write_text("a,b,c")

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "upload", str(test_file)],
        )

        assert result.exit_code == 0
        transfer.upload.assert_called_once()

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_upload_with_remote_path(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Upload with explicit remote_path passes it through."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.upload.return_value = TransferResult(
            success=True,
            path=str(tmp_path / "data.csv"),
            remote_path="/tmp/data.csv",
            size=100,
            is_binary=False,
        )
        mock_ft.return_value = transfer

        test_file = tmp_path / "data.csv"
        test_file.write_text("a,b,c")

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "upload", str(test_file), "/tmp/data.csv"],
        )

        assert result.exit_code == 0
        call_args = transfer.upload.call_args
        assert call_args[0][1] == "/tmp/data.csv"

    def test_upload_missing_file(self, runner, tmp_path):
        """Upload nonexistent file shows error."""
        # Use a file path that doesn't exist but looks valid
        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "upload", str(tmp_path / "nonexistent.txt")],
        )

        assert result.exit_code != 0

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_upload_shows_size(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Upload output includes file size."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.upload.return_value = TransferResult(
            success=True,
            path=str(tmp_path / "data.csv"),
            remote_path="data.csv",
            size=2048,
            is_binary=False,
        )
        mock_ft.return_value = transfer

        test_file = tmp_path / "data.csv"
        test_file.write_text("a" * 2048)

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "upload", str(test_file)],
        )

        assert result.exit_code == 0
        # Should show size somewhere in output
        assert "KB" in result.output or "B" in result.output

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_upload_failure(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Upload failure shows error and exits with code 1."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.upload.return_value = TransferResult(
            success=False,
            path=str(tmp_path / "data.csv"),
            remote_path="data.csv",
            size=100,
            is_binary=False,
            error="writeFiles failed: disk full",
        )
        mock_ft.return_value = transfer

        test_file = tmp_path / "data.csv"
        test_file.write_text("a,b,c")

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "upload", str(test_file)],
        )

        assert result.exit_code == 1
        assert "Error" in result.output


# ── Download Tests ──────────────────────────────────────────────


class TestDownloadSubcommand:
    """Tests for the download subcommand."""

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_download_without_ci_id_uses_default(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Download without ci-id proceeds using default identifier."""
        config_file = tmp_path / "config.json"

        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        mock_transfer = MagicMock()
        mock_transfer.download.return_value = TransferResult(
            success=True,
            path=str(tmp_path / "results.csv"),
            remote_path="results.csv",
            size=50,
            is_binary=False,
        )
        mock_ft.return_value = mock_transfer

        result = runner.invoke(
            main,
            ["--config", str(config_file), "download", "results.csv"],
        )

        assert result.exit_code == 0
        call_kwargs = mock_ac.call_args
        assert "ci_identifier" not in call_kwargs.kwargs

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_download_file(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Download file shows success message."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.download.return_value = TransferResult(
            success=True,
            path="results.csv",
            remote_path=str(tmp_path / "results.csv"),
            size=200,
            is_binary=False,
        )
        mock_ft.return_value = transfer

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "download", "results.csv"],
        )

        assert result.exit_code == 0
        transfer.download.assert_called_once()

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_download_with_local_path(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Download with explicit local_path passes it through."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.download.return_value = TransferResult(
            success=True,
            path="results.csv",
            remote_path=str(tmp_path / "output.csv"),
            size=200,
            is_binary=False,
        )
        mock_ft.return_value = transfer

        result = runner.invoke(
            main,
            [
                "--ci-id", "test-ci", "download",
                "results.csv", str(tmp_path / "output.csv"),
            ],
        )

        assert result.exit_code == 0
        call_args = transfer.download.call_args
        assert str(call_args[0][1]) == str(tmp_path / "output.csv")

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_download_force_flag(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Download with --force skips overwrite confirmation."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.download.return_value = TransferResult(
            success=True,
            path="results.csv",
            remote_path=str(tmp_path / "results.csv"),
            size=200,
            is_binary=False,
        )
        mock_ft.return_value = transfer

        # Create existing file (would trigger overwrite prompt without --force)
        existing = tmp_path / "results.csv"
        existing.write_text("old content")

        result = runner.invoke(
            main,
            [
                "--ci-id", "test-ci", "download",
                "results.csv", str(existing), "--force",
            ],
        )

        assert result.exit_code == 0
        transfer.download.assert_called_once()

    @patch("aci.cli.FileTransferManager")
    @patch("aci.cli.AgentCoreClient")
    @patch("aci.cli._get_session_manager")
    def test_download_failure(
        self, mock_get_mgr, mock_ac, mock_ft, runner, tmp_path, mock_session
    ):
        """Download failure shows error and exits with code 1."""
        mgr = MagicMock()
        mgr.get_or_create.return_value = (mock_session, True)
        mock_get_mgr.return_value = mgr

        transfer = MagicMock()
        transfer.download.return_value = TransferResult(
            success=False,
            path="results.csv",
            remote_path=str(tmp_path / "results.csv"),
            size=0,
            is_binary=False,
            error="File not found on remote",
        )
        mock_ft.return_value = transfer

        result = runner.invoke(
            main,
            ["--ci-id", "test-ci", "download", "results.csv"],
        )

        assert result.exit_code == 1
        assert "Error" in result.output
