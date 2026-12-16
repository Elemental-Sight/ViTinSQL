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


data_app = typer.Typer(help="Build and inspect the training/eval datasets.", no_args_is_help=True)
app.add_typer(data_app, name="data")


@data_app.command("build")
def data_build(
    config: Annotated[Path, typer.Option(help="YAML settings file.")] = Path("configs/data.yaml"),
    limit: Annotated[int | None, typer.Option(help="Use only the first N samples per split.")] = (
        None
    ),
) -> None:
    """Clean ViSpider, build the train and dev_in_domain splits, and print the statistics."""
    from vitinsql.data import build_dataset, load_data_config, stats_markdown

    cfg = load_data_config(config)
    stats = build_dataset(cfg, limit=limit)
    typer.echo(stats_markdown(stats))
    typer.echo(f"\nWritten to {cfg.output_dir}")


@data_app.command("custom-dbs")
def data_custom_dbs(
    out: Annotated[Path, typer.Option(help="Folder for the databases.")] = Path(
        "data/custom_dbs"
    ),
) -> None:
    """Build the hand-made Vietnamese databases (ban_hang, quan_an, nhan_su) with a fixed seed."""
    from vitinsql.custom_dbs import build_all
    from vitinsql.db import execute_sql, load_schema

    for name, path in build_all(out).items():
        schema = load_schema(path)
        counts = {
            t.name: execute_sql(path, f'SELECT COUNT(*) FROM "{t.name}"').rows[0][0]
            for t in schema.tables
        }
        typer.echo(f"{name}: {path}  " + ", ".join(f"{k}={v}" for k, v in counts.items()))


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
