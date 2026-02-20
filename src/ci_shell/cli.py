"""Click CLI entry point for ci-shell."""

import click
from pathlib import Path
from typing import Optional

from . import __version__
from .config import ConfigManager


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


@main.command()
@click.pass_context
def info(ctx: click.Context) -> None:
    """Show current configuration."""
    cfg = ctx.obj["config"]
    click.echo(f"CI Shell v{__version__}")
    click.echo(f"Code Interpreter: {cfg.ci_id or '(not set)'}")
    click.echo(f"Region: {cfg.region}")
    click.echo(f"Profile: {cfg.profile}")
