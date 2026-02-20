"""Click CLI entry point for ci-shell."""

import sys
from datetime import datetime, timezone

import click
from pathlib import Path
from typing import Optional

from . import __version__
from .agentcore import AgentCoreClient
from .client import AWSClient
from .config import ConfigManager, get_config_dir
from .executor import Executor
from .repl import InteractiveShell
from .session import SessionManager


def _get_session_manager(ctx: click.Context, agentcore_client=None) -> SessionManager:
    """Create a SessionManager from the current Click context.

    Args:
        ctx: Click context with config in obj["config"].
        agentcore_client: Optional AgentCoreClient for remote session management.
    """
    cfg: ConfigManager = ctx.obj["config"]
    return SessionManager(
        config_dir=get_config_dir(),
        region=cfg.region,
        agentcore_client=agentcore_client,
    )


def _format_relative_time(iso_str: str) -> str:
    """Format an ISO 8601 timestamp as a relative time string.

    Examples: "5s ago", "10 min ago", "2h 30m ago", "3d ago".
    For future times: "in 5m", "in 2h 30m".
    """
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    delta = now - dt
    seconds = int(delta.total_seconds())

    if seconds < 0:
        # Future time (e.g., expiry)
        seconds = abs(seconds)
        if seconds < 60:
            return f"in {seconds}s"
        minutes = seconds // 60
        if minutes < 60:
            return f"in {minutes}m"
        hours = minutes // 60
        remaining_min = minutes % 60
        if hours < 24:
            if remaining_min:
                return f"in {hours}h {remaining_min}m"
            return f"in {hours}h"
        days = hours // 24
        return f"in {days}d"

    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    remaining_min = minutes % 60
    if hours < 24:
        if remaining_min:
            return f"{hours}h {remaining_min}m ago"
        return f"{hours}h ago"
    days = hours // 24
    return f"{days}d ago"


@click.group(invoke_without_command=True)
@click.version_option(version=__version__)
@click.option("--ci-id", default=None, help="Code Interpreter ID")
@click.option("--region", default=None, help="AWS region")
@click.option("--profile", default=None, help="AWS profile name")
@click.option(
    "--config",
    "config_path",
    type=click.Path(path_type=Path),
    default=None,
    help="Path to config file",
)
@click.pass_context
def main(
    ctx: click.Context,
    ci_id: Optional[str],
    region: Optional[str],
    profile: Optional[str],
    config_path: Optional[Path],
) -> None:
    """CI Shell - Interactive shell for AWS Code Interpreter"""
    ctx.ensure_object(dict)
    try:
        cfg = ConfigManager(
            config_path=config_path,
            ci_id=ci_id,
            region=region,
            profile=profile,
        )
    except RuntimeError as e:
        click.echo(f"Configuration error: {e}", err=True)
        ctx.exit(1)
    ctx.obj["config"] = cfg

    # No subcommand → launch interactive shell
    if ctx.invoked_subcommand is None:
        ctx.invoke(shell_command)


@main.command(name="shell")
@click.option("--new", "force_new", is_flag=True, help="Force create new session")
@click.pass_context
def shell_command(ctx: click.Context, force_new: bool = False) -> None:
    """Launch interactive shell (default when no subcommand given)."""
    cfg = ctx.obj["config"]

    # Validate ci_id is set
    if not cfg.ci_id:
        click.echo(
            "Error: Code Interpreter ID not configured.\n"
            "\n"
            "Set via one of:\n"
            "  --ci-id flag:           ci-shell --ci-id CI_ID\n"
            "  Environment variable:   export CI_SHELL_CI_ID=CI_ID\n"
            '  Config file:            ~/.config/ci-shell/config.json -> {"ci_id": "CI_ID"}',
            err=True,
        )
        sys.exit(1)

    try:
        agentcore = AgentCoreClient(region=cfg.region, profile=cfg.profile)
        mgr = _get_session_manager(ctx, agentcore_client=agentcore)
        session, created = mgr.get_or_create(force_new=force_new)

        if created:
            click.echo(f"Creating session {session.name}...", err=True)

        shell = InteractiveShell(
            client=agentcore,
            session_name=session.name,
            session_id=session.session_id,
            region=cfg.region,
            config_dir=get_config_dir(),
            expires_at=session.expires_at,
        )
        shell.run()
    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(2)


@main.command(name="exec")
@click.argument("command")
@click.option("--new", "force_new", is_flag=True, help="Force create new session")
@click.pass_context
def exec_command(ctx: click.Context, command: str, force_new: bool) -> None:
    """Execute a command on Code Interpreter."""
    cfg = ctx.obj["config"]

    # Validate ci_id is set
    if not cfg.ci_id:
        click.echo(
            "Error: Code Interpreter ID not configured.\n"
            "\n"
            "Set via one of:\n"
            "  --ci-id flag:           ci-shell --ci-id CI_ID exec '...'\n"
            "  Environment variable:   export CI_SHELL_CI_ID=CI_ID\n"
            '  Config file:            ~/.config/ci-shell/config.json -> {"ci_id": "CI_ID"}',
            err=True,
        )
        sys.exit(1)

    try:
        # Create AgentCore client and session manager
        agentcore = AgentCoreClient(region=cfg.region, profile=cfg.profile)
        mgr = _get_session_manager(ctx, agentcore_client=agentcore)
        session, created = mgr.get_or_create(force_new=force_new)
        if created:
            click.echo(f"Creating session {session.name}...", err=True)
        else:
            click.echo(f"Resuming session {session.name}...", err=True)

        result = agentcore.execute_command(
            session_id=session.session_id, command=command
        )
    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(2)

    # Display results
    if result.stdout:
        click.echo(result.stdout)
    if result.stderr:
        click.echo(
            click.style(f"[stderr] {result.stderr}", fg="red"), err=True
        )
    if result.content_text and not result.stdout:
        click.echo(result.content_text)

    sys.exit(0 if not result.is_error else 1)


@main.command()
@click.option("--name", default=None, help="Session name (auto-generated if omitted)")
@click.pass_context
def start(ctx: click.Context, name: Optional[str]) -> None:
    """Start a new Code Interpreter session."""
    mgr = _get_session_manager(ctx)
    try:
        session = mgr.create(name=name)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    click.echo(f"Session '{session.name}' started (ID: {session.session_id[:8]})")


@main.command()
@click.argument("name", required=False, default=None)
@click.pass_context
def resume(ctx: click.Context, name: Optional[str]) -> None:
    """Resume an existing session."""
    mgr = _get_session_manager(ctx)

    if name:
        session = mgr.get_by_name(name)
        if session is None:
            click.echo(f"Error: Session '{name}' not found or expired.", err=True)
            sys.exit(1)
    else:
        session = mgr.get_most_recent()
        if session is None:
            click.echo(
                "Error: No active sessions. Run 'ci-shell start' to create one.",
                err=True,
            )
            sys.exit(1)

    click.echo(f"Resuming session '{session.name}' (ID: {session.session_id[:8]})")


@main.command()
@click.argument("name", required=False, default=None)
@click.option("--all", "kill_all", is_flag=True, help="Kill all sessions")
@click.pass_context
def kill(ctx: click.Context, name: Optional[str], kill_all: bool) -> None:
    """Kill a session."""
    mgr = _get_session_manager(ctx)

    if kill_all:
        active = mgr.list_active()
        if not active:
            click.echo("No active sessions.")
            return
        click.confirm(f"Kill {len(active)} session(s)?", abort=True)
        count = mgr.kill_all()
        click.echo(f"Killed {count} session(s).")
        return

    if name:
        session = mgr.kill(name=name)
        if session is None:
            click.echo(f"Error: Session '{name}' not found.", err=True)
            sys.exit(1)
        click.echo(f"Killed session '{session.name}'.")
    else:
        session = mgr.kill()
        if session is None:
            click.echo("No active sessions.", err=True)
            sys.exit(1)
        click.echo(f"Killed session '{session.name}'.")


@main.command(name="sessions")
@click.pass_context
def sessions_list(ctx: click.Context) -> None:
    """List active sessions."""
    mgr = _get_session_manager(ctx)
    active = mgr.list_active()

    if not active:
        click.echo("No active sessions.")
        return

    # Build table data
    headers = ["Name", "ID", "Status", "Created", "Expires", "Region", "Last Used"]
    rows = []
    for i, s in enumerate(active):
        name_display = f"* {s.name}" if i == 0 else f"  {s.name}"
        rows.append([
            name_display,
            s.session_id[:8],
            s.status,
            _format_relative_time(s.created_at),
            _format_relative_time(s.expires_at),
            s.region,
            _format_relative_time(s.last_used_at),
        ])

    # Calculate column widths
    widths = [
        max(len(h), max(len(r[i]) for r in rows))
        for i, h in enumerate(headers)
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)

    # Print table
    click.echo(fmt.format(*headers))
    click.echo("  ".join("-" * w for w in widths))
    for row in rows:
        click.echo(fmt.format(*row))


@main.command()
@click.pass_context
def info(ctx: click.Context) -> None:
    """Show current configuration and credential status."""
    cfg = ctx.obj["config"]
    click.echo(f"CI Shell v{__version__}")
    click.echo(f"Code Interpreter: {cfg.ci_id or '(not set)'}")
    click.echo(f"Region: {cfg.region}")
    click.echo(f"Profile: {cfg.profile}")
    click.echo(f"Config file: {cfg.config_path}")

    # Validate AWS credentials
    try:
        client = AWSClient(region=cfg.region, profile=cfg.profile)
        if client.test_credentials():
            identity = client.get_caller_identity()
            account_id = identity.get("Account", "unknown")
            click.echo(f"AWS Auth: OK (Account: {account_id})")
        else:
            click.echo("AWS Auth: FAILED (run 'aws configure' or check AWS_PROFILE)")
    except Exception:
        click.echo("AWS Auth: FAILED (run 'aws configure' or check AWS_PROFILE)")
