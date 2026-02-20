"""File transfer operations for Code Interpreter: upload, download, glob, size validation."""

import base64
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .agentcore import AgentCoreClient

# 75MB accounts for ~33% base64 overhead against 100MB API payload limit
MAX_UPLOAD_BYTES = 75 * 1024 * 1024

# Maximum files from a single glob expansion
MAX_GLOB_FILES = 50


@dataclass
class TransferResult:
    """Result of a single file transfer operation.

    Attributes:
        success: Whether the transfer completed successfully.
        path: Local file path (upload) or remote file path (download).
        remote_path: Remote destination (upload) or local destination (download).
        size: File size in bytes.
        is_binary: Whether base64 encoding was used for the transfer.
        error: Error message if the transfer failed.
    """

    success: bool
    path: str
    remote_path: str
    size: int
    is_binary: bool
    error: str = ""


class FileTransferManager:
    """Orchestrates file transfers between local machine and Code Interpreter.

    Handles text and binary uploads (via base64 encoding), downloads,
    glob pattern expansion, size validation, and overwrite checks.
    Pure logic -- no UI dependencies (click, prompt_toolkit).
    """

    def __init__(self, client: AgentCoreClient, session_id: str) -> None:
        self._client = client
        self._session_id = session_id

    def upload(
        self,
        local_path: Path,
        remote_path: Optional[str] = None,
    ) -> TransferResult:
        """Upload a local file to the Code Interpreter environment.

        Text files are sent directly via writeFiles. Binary files are
        base64-encoded, written to a temp path, then decoded on the CI side.

        Args:
            local_path: Path to the local file.
            remote_path: Remote destination path. Defaults to filename only
                (relative to CI working directory).

        Returns:
            TransferResult with transfer outcome.

        Raises:
            FileNotFoundError: If local_path does not exist.
            ValueError: If file exceeds MAX_UPLOAD_BYTES.
        """
        local_path = Path(local_path)
        if not local_path.exists():
            raise FileNotFoundError(f"File not found: {local_path}")
        if local_path.is_dir():
            raise ValueError(f"Cannot upload a directory: {local_path}")

        file_size = local_path.stat().st_size
        if file_size > MAX_UPLOAD_BYTES:
            limit_mb = MAX_UPLOAD_BYTES / (1024 * 1024)
            actual_mb = file_size / (1024 * 1024)
            raise ValueError(
                f"File is {actual_mb:.1f} MB, limit is {limit_mb:.0f} MB "
                f"(100 MB API limit minus ~33% base64 overhead)."
            )

        if remote_path is None:
            remote_path = local_path.name

        # Try text mode first; fall back to binary
        is_binary = False
        try:
            content = local_path.read_text(encoding="utf-8")
            result = self._client.write_files(
                self._session_id,
                [{"path": remote_path, "text": content}],
            )
            if result.is_error:
                return TransferResult(
                    success=False,
                    path=str(local_path),
                    remote_path=remote_path,
                    size=file_size,
                    is_binary=False,
                    error=result.content_text or result.stderr or "writeFiles failed",
                )
        except UnicodeDecodeError:
            is_binary = True
            try:
                self._upload_binary(local_path, remote_path)
            except RuntimeError as e:
                return TransferResult(
                    success=False,
                    path=str(local_path),
                    remote_path=remote_path,
                    size=file_size,
                    is_binary=True,
                    error=str(e),
                )

        return TransferResult(
            success=True,
            path=str(local_path),
            remote_path=remote_path,
            size=file_size,
            is_binary=is_binary,
        )

    def _upload_binary(self, local_path: Path, remote_path: str) -> None:
        """Upload a binary file via base64 encode + CI-side decode.

        Writes base64-encoded content to a temp file on CI, then decodes
        it to the target path using a shell command.

        Args:
            local_path: Path to the local binary file.
            remote_path: Remote destination path.

        Raises:
            RuntimeError: If either the write or decode step fails.
        """
        raw = local_path.read_bytes()
        encoded = base64.b64encode(raw).decode("ascii")

        # Deterministic temp name from file content hash
        content_hash = hashlib.md5(raw).hexdigest()[:12]
        temp_path = f"/tmp/.ci_b64_{content_hash}"

        # Step 1: Write base64 content to temp file
        write_result = self._client.write_files(
            self._session_id,
            [{"path": temp_path, "text": encoded}],
        )
        if write_result.is_error:
            raise RuntimeError(
                f"Failed to write base64 temp file: "
                f"{write_result.content_text or write_result.stderr}"
            )

        # Step 2: Decode on CI side and clean up
        decode_result = self._client.execute_command(
            self._session_id,
            f"base64 -d {temp_path} > {remote_path} && rm {temp_path}",
        )
        if decode_result.is_error:
            raise RuntimeError(
                f"Failed to decode binary file on CI: "
                f"{decode_result.stderr or decode_result.stdout}"
            )

    def upload_glob(
        self,
        pattern: str,
        remote_dir: Optional[str] = None,
    ) -> list[TransferResult]:
        """Expand a glob pattern and upload all matching files.

        Directories are filtered out. Uploads continue on per-file failure,
        collecting results for each file.

        Args:
            pattern: Glob pattern (e.g., "*.py", "data/*.csv").
            remote_dir: Remote directory prefix for uploads. Defaults to
                None (each file uses its filename only).

        Returns:
            List of TransferResult, one per file. Caller checks success/failure.

        Raises:
            ValueError: If glob matches more than MAX_GLOB_FILES files.
        """
        matches = sorted(
            p for p in Path.cwd().glob(pattern) if p.is_file()
        )

        if not matches:
            return []

        if len(matches) > MAX_GLOB_FILES:
            raise ValueError(
                f"Glob matched {len(matches)} files (max {MAX_GLOB_FILES}). "
                f"Use a more specific pattern."
            )

        results = []
        for file_path in matches:
            remote_name = file_path.name
            if remote_dir:
                remote_name = f"{remote_dir.rstrip('/')}/{file_path.name}"

            try:
                result = self.upload(file_path, remote_name)
                results.append(result)
            except (FileNotFoundError, ValueError) as e:
                results.append(
                    TransferResult(
                        success=False,
                        path=str(file_path),
                        remote_path=remote_name,
                        size=file_path.stat().st_size if file_path.exists() else 0,
                        is_binary=False,
                        error=str(e),
                    )
                )

        return results

    def download(
        self,
        remote_path: str,
        local_path: Optional[Path] = None,
    ) -> TransferResult:
        """Download a file from the Code Interpreter environment.

        Reads file content via readFiles and writes it locally.

        Args:
            remote_path: Remote file path to download.
            local_path: Local destination path. Defaults to current directory
                with the remote filename.

        Returns:
            TransferResult with transfer outcome.
        """
        if local_path is None:
            local_path = Path.cwd() / Path(remote_path).name
        else:
            local_path = Path(local_path)

        try:
            result = self._client.read_files(self._session_id, [remote_path])
        except RuntimeError as e:
            return TransferResult(
                success=False,
                path=remote_path,
                remote_path=str(local_path),
                size=0,
                is_binary=False,
                error=str(e),
            )

        if result.is_error:
            return TransferResult(
                success=False,
                path=remote_path,
                remote_path=str(local_path),
                size=0,
                is_binary=False,
                error=result.content_text or result.stderr or "readFiles failed",
            )

        content = result.content_text
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_text(content, encoding="utf-8")
        file_size = local_path.stat().st_size

        return TransferResult(
            success=True,
            path=remote_path,
            remote_path=str(local_path),
            size=file_size,
            is_binary=False,
        )

    @staticmethod
    def check_overwrite(path: Path) -> bool:
        """Check whether it is safe to write to a path.

        Returns True if the path does not exist (safe to write).
        Returns False if the path exists (caller must handle confirmation).

        Args:
            path: File path to check.

        Returns:
            True if safe to write, False if file already exists.
        """
        return not path.exists()
