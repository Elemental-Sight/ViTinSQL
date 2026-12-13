"""Command line interface of ViTinSQL."""

from __future__ import annotations

import typer

from vitinsql import __version__

app = typer.Typer(
    name="vitinsql",
    help="ViTinSQL: Vietnamese Text-to-SQL (SQLite) with a small language model.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def main() -> None:
    """ViTinSQL command group (keeps subcommands such as `eval` addable in later phases)."""


@app.command()
def version() -> None:
    """Print the ViTinSQL version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
