"""Command line interface of NoiSQL."""

from __future__ import annotations

import typer

from noisql import __version__

app = typer.Typer(
    name="noisql",
    help="NoiSQL: Vietnamese Text-to-SQL (SQLite) with a small language model.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def main() -> None:
    """NoiSQL command group (keeps subcommands such as `eval` addable in later phases)."""


@app.command()
def version() -> None:
    """Print the NoiSQL version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
