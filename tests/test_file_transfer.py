"""Unit tests for FileTransferManager."""

import base64
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ci_shell.agentcore import CommandResult
from ci_shell.file_transfer import (
    FileTransferManager,
    TransferResult,
    MAX_GLOB_FILES,
    MAX_UPLOAD_BYTES,
)


@pytest.fixture
def mock_client():
    """Create a mock AgentCoreClient with default successful responses."""
    client = MagicMock()
    client.write_files.return_value = CommandResult(
        content_text="File written successfully"
    )
    client.read_files.return_value = CommandResult(
        content_text="file content here"
    )
    client.execute_command.return_value = CommandResult(exit_code=0)
    return client


@pytest.fixture
def transfer(mock_client):
    """Create a FileTransferManager with the mock client."""
    return FileTransferManager(mock_client, "test-session-id")


# ── Upload Tests ────────────────────────────────────────────────


class TestUploadTextFile:
    """Tests for text file uploads."""

    def test_upload_text_file(self, transfer, mock_client, tmp_path):
        """Upload a text file and verify writeFiles called with correct args."""
        test_file = tmp_path / "data.csv"
        test_file.write_text("a,b,c\n1,2,3\n")

        result = transfer.upload(test_file)

        assert result.success is True
        assert result.is_binary is False
        assert result.remote_path == "data.csv"
        mock_client.write_files.assert_called_once_with(
            "test-session-id",
            [{"path": "data.csv", "text": "a,b,c\n1,2,3\n"}],
        )

    def test_upload_default_remote_path(self, transfer, mock_client, tmp_path):
        """Upload without remote_path uses filename as default."""
        test_file = tmp_path / "script.py"
        test_file.write_text("print('hello')")

        result = transfer.upload(test_file)

        assert result.remote_path == "script.py"

    def test_upload_custom_remote_path(self, transfer, mock_client, tmp_path):
        """Upload with explicit remote_path uses the provided path."""
        test_file = tmp_path / "data.csv"
        test_file.write_text("a,b")

        result = transfer.upload(test_file, remote_path="/tmp/uploaded.csv")

        assert result.remote_path == "/tmp/uploaded.csv"
        mock_client.write_files.assert_called_once_with(
            "test-session-id",
            [{"path": "/tmp/uploaded.csv", "text": "a,b"}],
        )

    def test_upload_result_fields(self, transfer, tmp_path):
        """TransferResult has correct field values for text upload."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("hello world")

        result = transfer.upload(test_file)

        assert result.success is True
        assert result.path == str(test_file)
        assert result.remote_path == "test.txt"
        assert result.size == test_file.stat().st_size
        assert result.is_binary is False
        assert result.error == ""


class TestUploadBinaryFile:
    """Tests for binary file uploads via base64 pipeline."""

    def test_upload_binary_file(self, transfer, mock_client, tmp_path):
        """Binary file triggers base64 encode + CI-side decode pipeline."""
        test_file = tmp_path / "image.bin"
        binary_data = bytes(range(256))
        test_file.write_bytes(binary_data)

        result = transfer.upload(test_file)

        assert result.success is True
        assert result.is_binary is True
        # Should call write_files (base64 to temp) and execute_command (decode)
        assert mock_client.write_files.call_count == 1
        assert mock_client.execute_command.call_count == 1

        # Verify base64 content was sent
        write_call = mock_client.write_files.call_args
        files_arg = write_call[0][1]
        assert len(files_arg) == 1
        assert files_arg[0]["path"].startswith("/tmp/.ci_b64_")
        # Verify the content is valid base64 of the original data
        decoded = base64.b64decode(files_arg[0]["text"])
        assert decoded == binary_data

    def test_upload_binary_decode_command(self, transfer, mock_client, tmp_path):
        """Binary upload sends correct decode command to CI."""
        test_file = tmp_path / "data.bin"
        test_file.write_bytes(b"\x00\x01\x02\xff")

        transfer.upload(test_file, remote_path="output.bin")

        # Verify decode command format
        exec_call = mock_client.execute_command.call_args
        command = exec_call[0][1]
        assert "base64 -d" in command
        assert "output.bin" in command
        assert "rm " in command


class TestUploadErrors:
    """Tests for upload error paths."""

    def test_upload_file_not_found(self, transfer, tmp_path):
        """Upload nonexistent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError, match="File not found"):
            transfer.upload(tmp_path / "nonexistent.txt")

    def test_upload_directory_raises(self, transfer, tmp_path):
        """Upload a directory raises ValueError."""
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        with pytest.raises(ValueError, match="Cannot upload a directory"):
            transfer.upload(subdir)

    def test_upload_exceeds_size_limit(self, transfer, tmp_path, monkeypatch):
        """File exceeding 75MB raises ValueError with clear message."""
        test_file = tmp_path / "huge.bin"
        test_file.write_text("x")  # Create a small file

        # Mock stat to report huge size
        original_stat = test_file.stat

        class FakeStat:
            def __init__(self):
                real = original_stat()
                self.st_mode = real.st_mode
                self.st_size = MAX_UPLOAD_BYTES + 1  # Just over limit

        monkeypatch.setattr(Path, "stat", lambda self: FakeStat())

        with pytest.raises(ValueError, match="limit is 75 MB"):
            transfer.upload(test_file)

    def test_upload_write_error(self, transfer, mock_client, tmp_path):
        """Upload returns failure when writeFiles reports an error."""
        mock_client.write_files.return_value = CommandResult(
            is_error=True, content_text="writeFiles failed: disk full"
        )
        test_file = tmp_path / "data.txt"
        test_file.write_text("content")

        result = transfer.upload(test_file)

        assert result.success is False
        assert "writeFiles failed" in result.error


# ── Upload Glob Tests ──────────────────────────────────────────


class TestUploadGlob:
    """Tests for glob pattern upload expansion."""

    def test_upload_glob_matches(self, transfer, mock_client, tmp_path, monkeypatch):
        """Glob *.py expands and uploads all matching files."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "a.py").write_text("# a")
        (tmp_path / "b.py").write_text("# b")
        (tmp_path / "c.py").write_text("# c")

        results = transfer.upload_glob("*.py")

        assert len(results) == 3
        assert all(r.success for r in results)
        assert mock_client.write_files.call_count == 3

    def test_upload_glob_no_matches(self, transfer, tmp_path, monkeypatch):
        """Glob with no matches returns empty list."""
        monkeypatch.chdir(tmp_path)

        results = transfer.upload_glob("*.xyz")

        assert results == []

    def test_upload_glob_exceeds_max(self, transfer, tmp_path, monkeypatch):
        """Glob matching >50 files raises ValueError."""
        monkeypatch.chdir(tmp_path)
        for i in range(MAX_GLOB_FILES + 1):
            (tmp_path / f"file_{i:03d}.txt").write_text(f"content {i}")

        with pytest.raises(ValueError, match=f"max {MAX_GLOB_FILES}"):
            transfer.upload_glob("*.txt")

    def test_upload_glob_partial_failure(
        self, transfer, mock_client, tmp_path, monkeypatch
    ):
        """Glob upload continues on per-file failure, reports mixed results."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "good.py").write_text("# good")
        (tmp_path / "bad.py").write_text("# bad")

        # Second write_files call returns error
        mock_client.write_files.side_effect = [
            CommandResult(content_text="OK"),
            CommandResult(is_error=True, content_text="disk full"),
        ]

        results = transfer.upload_glob("*.py")

        assert len(results) == 2
        success = [r for r in results if r.success]
        failed = [r for r in results if not r.success]
        assert len(success) == 1
        assert len(failed) == 1
        assert "disk full" in failed[0].error

    def test_upload_glob_skips_directories(
        self, transfer, mock_client, tmp_path, monkeypatch
    ):
        """Glob expansion filters out directories."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "file.py").write_text("# file")
        (tmp_path / "dir.py").mkdir()  # Directory that matches pattern

        results = transfer.upload_glob("*.py")

        assert len(results) == 1
        assert results[0].remote_path == "file.py"

    def test_upload_glob_with_remote_dir(
        self, transfer, mock_client, tmp_path, monkeypatch
    ):
        """Glob upload with remote_dir prefixes each file."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "a.py").write_text("# a")

        results = transfer.upload_glob("*.py", remote_dir="/data/scripts")

        assert len(results) == 1
        assert results[0].remote_path == "/data/scripts/a.py"


# ── Download Tests ─────────────────────────────────────────────


class TestDownload:
    """Tests for file downloads."""

    def test_download_file(self, transfer, mock_client, tmp_path):
        """Download writes file content to local path."""
        local_path = tmp_path / "results.csv"

        result = transfer.download("results.csv", local_path)

        assert result.success is True
        assert local_path.exists()
        assert local_path.read_text() == "file content here"
        mock_client.read_files.assert_called_once_with(
            "test-session-id", ["results.csv"]
        )

    def test_download_default_local_path(self, transfer, tmp_path, monkeypatch):
        """Download without local_path uses CWD + filename."""
        monkeypatch.chdir(tmp_path)

        result = transfer.download("results.csv")

        assert result.success is True
        expected = tmp_path / "results.csv"
        assert expected.exists()

    def test_download_custom_local_path(self, transfer, mock_client, tmp_path):
        """Download with explicit local_path writes there."""
        local_path = tmp_path / "custom" / "output.csv"

        result = transfer.download("results.csv", local_path)

        assert result.success is True
        assert local_path.exists()
        assert result.remote_path == str(local_path)

    def test_download_result_fields(self, transfer, tmp_path):
        """TransferResult has correct field values for download."""
        local_path = tmp_path / "data.csv"

        result = transfer.download("data.csv", local_path)

        assert result.success is True
        assert result.path == "data.csv"
        assert result.remote_path == str(local_path)
        assert result.size > 0
        assert result.is_binary is False
        assert result.error == ""

    def test_download_error(self, transfer, mock_client, tmp_path):
        """Download returns failure when readFiles reports an error."""
        mock_client.read_files.return_value = CommandResult(
            is_error=True, content_text="File not found"
        )

        result = transfer.download("missing.csv", tmp_path / "out.csv")

        assert result.success is False
        assert "File not found" in result.error

    def test_download_runtime_error(self, transfer, mock_client, tmp_path):
        """Download returns failure when client raises RuntimeError."""
        mock_client.read_files.side_effect = RuntimeError("connection lost")

        result = transfer.download("data.csv", tmp_path / "out.csv")

        assert result.success is False
        assert "connection lost" in result.error


# ── Check Overwrite Tests ──────────────────────────────────────


class TestCheckOverwrite:
    """Tests for overwrite check utility."""

    def test_check_overwrite_file_exists(self, tmp_path):
        """Returns False when file exists (not safe to write)."""
        existing = tmp_path / "exists.txt"
        existing.write_text("content")

        assert FileTransferManager.check_overwrite(existing) is False

    def test_check_overwrite_file_not_exists(self, tmp_path):
        """Returns True when file does not exist (safe to write)."""
        nonexistent = tmp_path / "new.txt"

        assert FileTransferManager.check_overwrite(nonexistent) is True


# ── Constants Tests ────────────────────────────────────────────


class TestConstants:
    """Tests for module-level constants."""

    def test_max_upload_bytes(self):
        """MAX_UPLOAD_BYTES is 75MB (accounts for base64 overhead)."""
        assert MAX_UPLOAD_BYTES == 75 * 1024 * 1024

    def test_max_glob_files(self):
        """MAX_GLOB_FILES is 50."""
        assert MAX_GLOB_FILES == 50
