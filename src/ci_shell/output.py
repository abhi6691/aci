"""Output formatting for command results with colored stderr, timeouts, and exit codes."""

import click

from .agentcore import CommandResult


class OutputFormatter:
    """Formats and displays CommandResult output with consistent styling.

    stdout: printed directly, no decoration.
    stderr: red color with [stderr] prefix, printed to stderr stream.
    Timeouts: yellow warning.
    Exit codes: tracked internally, displayed only on demand ($?).
    Agent text: hidden by default (verbose mode to show).
    """

    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose

    def display_result(self, result: CommandResult) -> None:
        """Display a command result with appropriate formatting.

        stdout is printed plain. stderr is red with [stderr] prefix.
        content_text is used as fallback when stdout is empty (executeCode output).
        Agent text is hidden unless verbose mode is enabled.
        """
        if result.stdout:
            click.echo(result.stdout)

        if result.stderr:
            for line in result.stderr.splitlines():
                click.echo(
                    click.style(f"[stderr] {line}", fg="red"), err=True
                )

        if result.is_error and not result.stderr:
            click.echo(
                click.style("[error] Command failed", fg="red"), err=True
            )

        if result.content_text and not result.stdout:
            click.echo(result.content_text)

    def display_timeout(self) -> None:
        """Display a yellow timeout warning."""
        click.echo(
            click.style("Command timed out", fg="yellow"), err=True
        )

    def display_exit_code(self, code: int) -> None:
        """Display the exit code value (called when user types $?)."""
        click.echo(str(code))

    def display_welcome(
        self, session_name: str, region: str, expires_in: str
    ) -> None:
        """Display a one-line welcome message with session info."""
        click.echo(
            f"ci-shell:{session_name} ({region}) -- expires in {expires_in}"
        )

    def display_cancelled(self) -> None:
        """Display a yellow cancellation message."""
        click.echo(
            click.style("\nCommand cancelled.", fg="yellow"), err=True
        )
