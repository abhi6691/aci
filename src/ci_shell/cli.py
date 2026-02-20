"""Click CLI entry point for ci-shell."""

import sys
import uuid

import click
from pathlib import Path
from typing import Optional

from . import __version__
from .client import AWSClient
from .config import ConfigManager
from .executor import Executor


@click.group()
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


@main.command(name="exec")
@click.argument("command")
@click.pass_context
def exec_command(ctx: click.Context, command: str) -> None:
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
        client = AWSClient(region=cfg.region, profile=cfg.profile)
        executor = Executor(client=client)
        session_id = str(uuid.uuid4())
        result = executor.invoke(input_text=command, session_id=session_id)
    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(2)

    # Display results
    if result.output:
        click.echo(result.output)
    if result.error:
        click.echo(f"Error: {result.error}", err=True)
    if result.timed_out:
        click.echo("Warning: Execution timed out", err=True)
    if result.agent_text and not result.output:
        click.echo(result.agent_text)
    if result.files:
        click.echo(f"\n[{len(result.files)} file(s) generated]", err=True)

    sys.exit(0 if not result.is_error else 1)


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
