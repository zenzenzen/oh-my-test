"""Command-line entrypoint for oh-my-test."""

from __future__ import annotations

import click

from . import __version__


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="oh-my-test")
def main() -> None:
    """Opinionated terminal formatting for tests, debugging, and agents."""

