"""Interactive REPL for aci with prompt_toolkit, command routing, and async polling."""

import itertools
import sys
import time
from pathlib import Path

import click
from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.history import FileHistory
from prompt_toolkit.styles import Style

import shlex

from typing import TYPE_CHECKING

from .agentcore import AgentCoreClient, CommandResult
from .errors import CIShellError, SessionExpiredError, CredentialError, NetworkError
from .file_transfer import FileTransferManager
from .multiline import is_incomplete
from .output import OutputFormatter

if TYPE_CHECKING:
    from .session import SessionManager


class InteractiveShell:
    """Interactive REPL for aci with command routing and session management.

    Provides a terminal-like experience with:
    - Shell commands via executeCommand (default mode)
    - Python execution via executeCode (!python prefix or python subshell)
    - Persistent command history with Ctrl+R reverse search
    - Multi-line input detection for unclosed brackets/quotes
    - Async command polling with spinner and Ctrl+C cancellation
    - Exit code tracking via $?
    """

    def __init__(
        self,
        client: AgentCoreClient,
        session_name: str,
        session_id: str,
        region: str,
        config_dir: Path,
        expires_at: str,
        session_manager: "SessionManager | None" = None,
    ) -> None:
        self._client = client
        self._session_name = session_name
        self._session_id = session_id
        self._region = region
        self._expires_at = expires_at
        self._session_mgr = session_manager
        self._last_exit_code = 0
        self._python_mode = False
        self._formatter = OutputFormatter(verbose=False)
        self._transfer = FileTransferManager(client, session_id)

        # prompt_toolkit styling
        style = Style.from_dict({
            "prompt": "#00aa00 bold",
            "colon": "#888888",
            "session": "#00aa00",
            "mode": "#aa8800",
        })

        # Ensure history directory exists
        history_path = config_dir / "history"
        history_path.parent.mkdir(parents=True, exist_ok=True)

        self._prompt_session = PromptSession(
            history=FileHistory(str(history_path)),
            auto_suggest=AutoSuggestFromHistory(),
            style=style,
            enable_history_search=True,  # Ctrl+R reverse search
        )

    def _get_prompt(self) -> FormattedText:
        """Generate the prompt with session name and optional mode indicator."""
        parts = [
            ("class:prompt", "aci"),
            ("class:colon", ":"),
            ("class:session", self._session_name),
        ]
        if self._python_mode:
            parts.append(("class:mode", "[py]"))
        parts.append(("", "> "))
        return FormattedText(parts)

    def _recover_session(self) -> None:
        """Auto-create a new session when the current one has expired.

        Creates a new session via the AgentCoreClient, updates internal
        session state and the FileTransferManager. When a SessionManager
        is available, persists the new session ID to disk so subsequent
        restarts don't hit the expired session again.

        Raises:
            CIShellError: If session creation itself fails.
        """
        click.echo("Session expired. Creating new session...", err=True)
        new_session_id = self._client.start_session(self._session_name)
        self._session_id = new_session_id
        self._transfer = FileTransferManager(self._client, new_session_id)

        # Persist the new session ID to disk so restarts pick it up
        if self._session_mgr is not None:
            try:
                self._session_mgr.replace_session(self._session_name, new_session_id)
            except ValueError:
                pass  # Session not in local store; non-fatal

        click.echo(f"New session created: {self._session_name}", err=True)

    def run(self) -> None:
        """Run the REPL loop until exit.

        Displays welcome message, enters prompt loop.
        Ctrl+C clears current input, Ctrl+D or 'exit' exits.
        Session is suspended (not killed) on exit.
        """
        # Calculate expires_in from expires_at
        from datetime import datetime, timezone

        try:
            expires = datetime.fromisoformat(self._expires_at)
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            delta = expires - datetime.now(timezone.utc)
            total_seconds = max(0, int(delta.total_seconds()))
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            if hours > 0:
                expires_in = f"{hours}h {minutes}m" if minutes else f"{hours}h"
            else:
                expires_in = f"{minutes}m"
        except (ValueError, TypeError):
            expires_in = "unknown"

        self._formatter.display_welcome(
            self._session_name, self._region, expires_in
        )

        while True:
            try:
                text = self._prompt_session.prompt(self._get_prompt())
                if not text.strip():
                    continue

                # Multi-line accumulation
                accumulated = text
                while is_incomplete(accumulated):
                    try:
                        continuation = self._prompt_session.prompt("... ")
                    except KeyboardInterrupt:
                        accumulated = ""
                        break
                    if not continuation.strip():
                        break  # Empty line forces submit
                    accumulated += "\n" + continuation

                if accumulated.strip():
                    self._handle_input(accumulated)

            except KeyboardInterrupt:
                continue  # Ctrl+C clears current input
            except EOFError:
                break  # Ctrl+D exits shell
            except CIShellError as e:
                click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            except Exception as e:
                click.echo(click.style(f"Unexpected error: {e}", fg="red"), err=True)

        click.echo("\nSession suspended. Run 'aci' to reconnect.", err=True)

    def _handle_input(self, text: str) -> None:
        """Route input to the appropriate handler.

        Routing:
        - 'exit' / 'quit': exit shell
        - '$?': show last exit code
        - 'python' (alone): enter Python subshell mode
        - 'exit()' in Python mode: return to shell mode
        - '!python <code>': one-liner Python execution
        - Python mode: send to executeCode
        - Default: send to executeCommand
        """
        stripped = text.strip()

        if stripped in ("exit", "quit"):
            raise EOFError()

        if stripped == "$?":
            self._formatter.display_exit_code(self._last_exit_code)
            return

        if stripped == "python" and not self._python_mode:
            self._python_mode = True
            click.echo("Entering Python mode. Type 'exit()' to return to shell.", err=True)
            return

        if self._python_mode and stripped == "exit()":
            self._python_mode = False
            click.echo("Returning to shell mode.", err=True)
            return

        if stripped.startswith("!python "):
            code = stripped[8:]
            self._execute_code(code)
            return

        if self._python_mode:
            self._execute_code(stripped)
            return

        # File transfer commands
        if stripped.startswith("upload "):
            self._handle_upload(stripped[7:])
            return

        if stripped.startswith("download "):
            self._handle_download(stripped[9:])
            return

        # Default: shell command
        self._execute_shell_command(stripped)

    def _execute_shell_command(self, command: str) -> None:
        """Execute a shell command via executeCommand.

        Auto-recovers from session expiry by creating a new session
        and retrying the command once.

        Args:
            command: Shell command string.
        """
        try:
            result = self._client.execute_command(
                self._session_id, command
            )
            self._formatter.display_result(result)
            self._last_exit_code = result.exit_code if result.exit_code is not None else 0
        except SessionExpiredError:
            self._recover_session()
            try:
                result = self._client.execute_command(
                    self._session_id, command
                )
                self._formatter.display_result(result)
                self._last_exit_code = result.exit_code if result.exit_code is not None else 0
            except CIShellError as e:
                click.echo(click.style(f"Error: {e}", fg="red"), err=True)
                self._last_exit_code = e.exit_code
        except CIShellError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = e.exit_code
        except RuntimeError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1

    def _execute_code(self, code: str) -> None:
        """Execute Python code via executeCode.

        Auto-recovers from session expiry by creating a new session
        and retrying the code execution once.

        Args:
            code: Python code string.
        """
        try:
            result = self._client.execute_code(self._session_id, code)
            self._formatter.display_result(result)
            self._last_exit_code = 0 if not result.is_error else 1
        except SessionExpiredError:
            self._recover_session()
            try:
                result = self._client.execute_code(self._session_id, code)
                self._formatter.display_result(result)
                self._last_exit_code = 0 if not result.is_error else 1
            except CIShellError as e:
                click.echo(click.style(f"Error: {e}", fg="red"), err=True)
                self._last_exit_code = e.exit_code
        except CIShellError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = e.exit_code
        except RuntimeError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1

    def _execute_async_command(self, command: str) -> None:
        """Execute a long-running command with async polling and spinner.

        Uses startCommandExecution + getTask polling. Ctrl+C cancels via stopTask.
        Auto-recovers from session expiry during command start.

        Args:
            command: Shell command string.
        """
        try:
            task_id = self._client.start_async_command(self._session_id, command)
        except SessionExpiredError:
            self._recover_session()
            try:
                task_id = self._client.start_async_command(self._session_id, command)
            except CIShellError as e:
                click.echo(click.style(f"Error: {e}", fg="red"), err=True)
                self._last_exit_code = e.exit_code
                return
        except CIShellError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = e.exit_code
            return
        except RuntimeError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1
            return

        spinner_chars = itertools.cycle(
            ["\u280b", "\u2819", "\u2839", "\u2838", "\u283c", "\u2834", "\u2826", "\u2827", "\u2807", "\u280f"]
        )

        try:
            while True:
                result = self._client.get_task(self._session_id, task_id)
                if result.task_status in ("completed", "failed"):
                    sys.stderr.write("\r\033[K")  # Clear spinner line
                    sys.stderr.flush()
                    self._formatter.display_result(result)
                    self._last_exit_code = result.exit_code if result.exit_code is not None else 0
                    return
                sys.stderr.write(f"\r{next(spinner_chars)} Running...")
                sys.stderr.flush()
                time.sleep(1.0)
        except KeyboardInterrupt:
            sys.stderr.write("\r\033[K")
            sys.stderr.flush()
            try:
                self._client.stop_task(self._session_id, task_id)
            except (CIShellError, RuntimeError):
                pass  # Best-effort cancellation
            self._formatter.display_cancelled()
            self._last_exit_code = 130  # Standard SIGINT exit code

    def _handle_upload(self, args_str: str) -> None:
        """Handle upload command in REPL.

        Supports single file upload and glob patterns.
        Usage: upload <local-path> [remote-path]

        Args:
            args_str: Arguments string after 'upload '.
        """
        try:
            args = shlex.split(args_str)
        except ValueError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1
            return

        if not args:
            click.echo("Usage: upload <local-path> [remote-path]", err=True)
            self._last_exit_code = 1
            return

        local_str = args[0]
        remote_path = args[1] if len(args) > 1 else None

        try:
            # Handle glob patterns
            is_glob = any(c in local_str for c in "*?[")
            if is_glob:
                try:
                    results = self._transfer.upload_glob(local_str, remote_path)
                except SessionExpiredError:
                    self._recover_session()
                    results = self._transfer.upload_glob(local_str, remote_path)
                if not results:
                    click.echo(f"No files match pattern: {local_str}", err=True)
                    self._last_exit_code = 1
                    return

                click.echo(f"Uploading {len(results)} file(s)...", err=True)
                with click.progressbar(
                    results, label="Uploading", show_eta=False, file=sys.stderr
                ) as bar:
                    for _ in bar:
                        pass

                success = [r for r in results if r.success]
                failed = [r for r in results if not r.success]
                click.echo(
                    f"\n{len(success)}/{len(results)} uploaded successfully.",
                    err=True,
                )
                if failed:
                    for r in failed:
                        click.echo(
                            click.style(f"  Failed: {r.path}: {r.error}", fg="red"),
                            err=True,
                        )
                self._last_exit_code = 1 if failed else 0
            else:
                local_path = Path(local_str).expanduser().resolve()
                if not local_path.exists():
                    click.echo(
                        click.style(f"File not found: {local_str}", fg="red"),
                        err=True,
                    )
                    self._last_exit_code = 1
                    return
                if not local_path.is_file():
                    click.echo(
                        click.style(f"Not a file: {local_str}", fg="red"),
                        err=True,
                    )
                    self._last_exit_code = 1
                    return

                size = local_path.stat().st_size
                click.echo(
                    f"Uploading {local_path.name} ({self._format_size(size)})...",
                    err=True,
                )
                try:
                    result = self._transfer.upload(local_path, remote_path)
                except SessionExpiredError:
                    self._recover_session()
                    result = self._transfer.upload(local_path, remote_path)
                if result.success:
                    click.echo(
                        f"  {result.path} -> {result.remote_path} "
                        f"({self._format_size(result.size)})"
                        + (" [binary]" if result.is_binary else ""),
                        err=True,
                    )
                else:
                    click.echo(
                        click.style(f"  Error: {result.error}", fg="red"),
                        err=True,
                    )
                self._last_exit_code = 0 if result.success else 1

        except CIShellError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = e.exit_code
        except (ValueError, FileNotFoundError) as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1

    def _handle_download(self, args_str: str) -> None:
        """Handle download command in REPL.

        Usage: download <remote-path> [local-path]

        Args:
            args_str: Arguments string after 'download '.
        """
        try:
            args = shlex.split(args_str)
        except ValueError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1
            return

        if not args:
            click.echo("Usage: download <remote-path> [local-path]", err=True)
            self._last_exit_code = 1
            return

        remote_path = args[0]
        local_path = Path(args[1]) if len(args) > 1 else None
        if local_path is None:
            local_path = Path.cwd() / Path(remote_path).name

        try:
            # Check overwrite
            if local_path.exists():
                if not click.confirm(
                    f"{local_path.name} already exists. Overwrite?",
                    default=False,
                ):
                    click.echo("Cancelled.", err=True)
                    self._last_exit_code = 1
                    return

            click.echo(f"Downloading {remote_path}...", err=True)
            try:
                result = self._transfer.download(remote_path, local_path)
            except SessionExpiredError:
                self._recover_session()
                result = self._transfer.download(remote_path, local_path)
            if result.success:
                click.echo(
                    f"  {result.path} -> {result.remote_path} "
                    f"({self._format_size(result.size)})",
                    err=True,
                )
            else:
                click.echo(
                    click.style(f"  Error: {result.error}", fg="red"),
                    err=True,
                )
            self._last_exit_code = 0 if result.success else 1

        except CIShellError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = e.exit_code
        except RuntimeError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        """Format a file size in bytes as a human-readable string."""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
