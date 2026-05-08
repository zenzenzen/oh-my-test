"""Command-line entrypoint for oh-my-test."""

from __future__ import annotations

import click

from . import __version__
from .config import CATALOG_KINDS, load_config


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("--style", default="default", show_default=True, help="Style name or TOML path.")
@click.version_option(__version__, prog_name="oh-my-test")
@click.pass_context
def main(ctx: click.Context, style: str) -> None:
    """Opinionated terminal formatting for tests, debugging, and agents."""
    ctx.obj = {"style": style}


@main.command()
@click.option("--style", "command_style", default=None, help="Style name or TOML path.")
@click.pass_context
def doctor(ctx: click.Context, command_style: str | None) -> None:
    """Report minimal style resolution status."""
    style_name = command_style or ctx.obj["style"]
    style, theme, _context = load_config(style_name)
    missing = set(theme.missing_catalog_entries())

    click.echo(f"style : {style.name}")
    for key in sorted(CATALOG_KINDS):
        status = "missing" if key in missing else "resolved"
        click.echo(f"{key} : {status}")

    if missing:
        raise click.ClickException(f"{len(missing)} catalog entries missing")
