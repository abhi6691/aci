"""Interactive REPL for ci-shell with prompt_toolkit, command routing, and async polling."""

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

from .agentcore import AgentCoreClient, CommandResult
from .multiline import is_incomplete
from .output import OutputFormatter


class InteractiveShell:
    """Interactive REPL for ci-shell with command routing and session management.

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
    ) -> None:
        self._client = client
        self._session_name = session_name
        self._session_id = session_id
        self._region = region
        self._expires_at = expires_at
        self._last_exit_code = 0
        self._python_mode = False
        self._formatter = OutputFormatter(verbose=False)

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
            ("class:prompt", "ci-shell"),
            ("class:colon", ":"),
            ("class:session", self._session_name),
        ]
        if self._python_mode:
            parts.append(("class:mode", "[py]"))
        parts.append(("", "> "))
        return FormattedText(parts)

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

        click.echo("\nSession suspended. Run 'ci-shell' to reconnect.", err=True)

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

        # Default: shell command
        self._execute_shell_command(stripped)

    def _execute_shell_command(self, command: str) -> None:
        """Execute a shell command via executeCommand.

        Args:
            command: Shell command string.
        """
        try:
            result = self._client.execute_command(
                self._session_id, command
            )
            self._formatter.display_result(result)
            self._last_exit_code = result.exit_code if result.exit_code is not None else 0
        except RuntimeError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1

    def _execute_code(self, code: str) -> None:
        """Execute Python code via executeCode.

        Args:
            code: Python code string.
        """
        try:
            result = self._client.execute_code(self._session_id, code)
            self._formatter.display_result(result)
            self._last_exit_code = 0 if not result.is_error else 1
        except RuntimeError as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            self._last_exit_code = 1

    def _execute_async_command(self, command: str) -> None:
        """Execute a long-running command with async polling and spinner.

        Uses startCommandExecution + getTask polling. Ctrl+C cancels via stopTask.

        Args:
            command: Shell command string.
        """
        try:
            task_id = self._client.start_async_command(self._session_id, command)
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
            except RuntimeError:
                pass  # Best-effort cancellation
            self._formatter.display_cancelled()
            self._last_exit_code = 130  # Standard SIGINT exit code
