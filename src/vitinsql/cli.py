"""Command line interface of ViTinSQL."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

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


@app.command("eval")
def eval_cmd(
    model: Annotated[
        str,
        typer.Option(help="Model to grade. Only `gold` (answers with the gold SQL) exists so far."),
    ],
    samples: Annotated[Path, typer.Option(help="Spider-style JSON file (e.g. Spider dev.json).")],
    db_root: Annotated[Path, typer.Option(help="Folder holding <db_id>/<db_id>.sqlite.")],
    limit: Annotated[int | None, typer.Option(help="Only grade the first N samples.")] = None,
    exclude_method: Annotated[
        list[str] | None,
        typer.Option(help="Drop samples with this translation_method (repeatable), e.g. gpt."),
    ] = None,
    timeout: Annotated[float, typer.Option(help="Seconds allowed per SQL statement.")] = 5.0,
    out: Annotated[Path | None, typer.Option(help="Write the full report as JSON here.")] = None,
) -> None:
    """Grade a model by Execution Accuracy and print a Markdown report."""
    from vitinsql.eval import gold_predictor, load_samples, run_eval

    if model != "gold":
        typer.echo(
            f"Model '{model}' is not available yet: real models are added in later phases.",
            err=True,
        )
        raise typer.Exit(code=2)
    items = load_samples(samples, exclude_translation_methods=exclude_method or ())
    if limit is not None:
        items = items[:limit]
    report = run_eval(items, gold_predictor, db_root, model=model, timeout_s=timeout)
    typer.echo(report.to_markdown())
    if out is not None:
        report.save_json(out)
        typer.echo(f"Report written to {out}")


if __name__ == "__main__":
    app()
