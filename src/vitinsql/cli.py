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


@data_app.command("ood-sql")
def data_ood_sql(
    db_root: Annotated[Path, typer.Option(help="Folder of the custom databases.")] = Path(
        "data/custom_dbs"
    ),
    out: Annotated[Path, typer.Option(help="JSONL file to write.")] = Path(
        "data/processed/test_ood_sql.jsonl"
    ),
    seed: Annotated[int, typer.Option(help="Seed for picking slot values.")] = 0,
    per_template: Annotated[int, typer.Option(help="Max instances per template.")] = 3,
    max_rows: Annotated[int, typer.Option(help="Drop queries returning more rows.")] = 30,
) -> None:
    """Build test_ood candidates from hand-written SQL templates (no LLM, gold SQL by design)."""
    from vitinsql.generate.ood_sql import build_ood_sql

    stats = build_ood_sql(db_root, out, seed=seed, per_template=per_template, max_rows=max_rows)
    by_db = ", ".join(f"{k}={v}" for k, v in stats["by_db"].items())
    typer.echo(f"kept {stats['total']}: {by_db}")
    typer.echo("by sql_class: " + ", ".join(f"{k}={v}" for k, v in stats["by_sql_class"].items()))
    typer.echo(f"dropped: {stats['dropped']}")
    typer.echo(f"Written to {out}")


@data_app.command("ood-rephrase")
def data_ood_rephrase(
    limit: Annotated[int | None, typer.Option(help="Rephrase at most N new questions.")] = None,
    all_: Annotated[bool, typer.Option("--all", help="Rephrase every remaining question.")] = (
        False
    ),
    inp: Annotated[Path, typer.Option("--in", help="Template candidates (JSONL).")] = Path(
        "data/processed/test_ood_sql.jsonl"
    ),
    out: Annotated[Path, typer.Option(help="Rephrased output (JSONL, appended).")] = Path(
        "data/processed/test_ood_rephrased.jsonl"
    ),
    model: Annotated[str, typer.Option(help="Alias or id from configs/providers.yaml.")] = "pro",
    variants: Annotated[int, typer.Option(help="Questions per gold query, each in a style.")] = 2,
    retry_rejected: Annotated[bool, typer.Option(help="Ask again for rejected rows.")] = False,
    config: Annotated[Path, typer.Option(help="Provider settings.")] = Path(
        "configs/providers.yaml"
    ),
    ledger: Annotated[Path, typer.Option(help="Cost ledger (JSONL).")] = Path(
        "data/cost_ledger.jsonl"
    ),
) -> None:
    """Rephrase test_ood questions with DeepSeek (paid; the gold SQL is never changed)."""
    from vitinsql.generate.rephrase import rephrase_file
    from vitinsql.llm.client import CostLedger, DeepSeekClient, load_deepseek_config

    if limit is None and not all_:
        typer.echo("Give --limit N (try 100 first) or --all.", err=True)
        raise typer.Exit(code=2)
    cfg = load_deepseek_config(config)
    client = DeepSeekClient(cfg, model=model, ledger=CostLedger(ledger))
    stats = rephrase_file(inp, out, client, limit=None if all_ else limit, variants=variants,
                          retry_rejected=retry_rejected)
    typer.echo(f"processed {stats['processed']}, accepted {stats['accepted']}, "
               f"rejected {stats['rejected']}, remaining {stats['remaining']}")
    typer.echo(f"cost this run ${stats['run_cost_usd']:.6f}; "
               f"total recorded ${stats['total_spent_usd']:.6f}")
    if stats["stopped"]:
        typer.echo(f"stopped: {stats['stopped']}", err=True)
    typer.echo(f"Written to {out}")


@data_app.command("ood-roundtrip")
def data_ood_roundtrip(
    limit: Annotated[int | None, typer.Option(help="Check at most N new questions.")] = None,
    all_: Annotated[bool, typer.Option("--all", help="Check every remaining question.")] = False,
    inp: Annotated[Path, typer.Option("--in", help="Rephrased questions (JSONL).")] = Path(
        "data/processed/test_ood_rephrased.jsonl"
    ),
    out: Annotated[Path, typer.Option(help="Checked output (JSONL, appended).")] = Path(
        "data/processed/test_ood_checked.jsonl"
    ),
    db_root: Annotated[Path, typer.Option(help="Folder of the custom databases.")] = Path(
        "data/custom_dbs"
    ),
    model: Annotated[str, typer.Option(help="Alias or id from configs/providers.yaml.")] = "pro",
    provider: Annotated[
        str, typer.Option(help="deepseek, or openai for an independent check.")
    ] = "deepseek",
    config: Annotated[Path, typer.Option(help="Provider settings.")] = Path(
        "configs/providers.yaml"
    ),
    ledger: Annotated[Path, typer.Option(help="Cost ledger (JSONL).")] = Path(
        "data/cost_ledger.jsonl"
    ),
) -> None:
    """Flag rephrased questions a strong model cannot turn back into the gold result (paid)."""
    from vitinsql.generate.roundtrip import roundtrip_file
    from vitinsql.llm.client import CostLedger, DeepSeekClient, load_provider_config

    if limit is None and not all_:
        typer.echo("Give --limit N (try 100 first) or --all.", err=True)
        raise typer.Exit(code=2)
    cfg = load_provider_config(provider, config)
    client = DeepSeekClient(cfg, model=model, ledger=CostLedger(ledger))
    stats = roundtrip_file(inp, out, db_root, client, limit=None if all_ else limit)
    typer.echo(f"processed {stats['processed']}, match {stats['match']}, "
               f"mismatch {stats['by_error']}, remaining {stats['remaining']}")
    typer.echo(f"cost this run ${stats['run_cost_usd']:.6f}; "
               f"total recorded ${stats['total_spent_usd']:.6f}")
    if stats["stopped"]:
        typer.echo(f"stopped: {stats['stopped']}", err=True)
    typer.echo(f"Written to {out}")


@data_app.command("translate")
def data_translate(
    model: Annotated[str, typer.Option(help="DeepSeek alias or id (flash, pro).")] = "flash",
    limit: Annotated[int | None, typer.Option(help="Translate at most N new questions.")] = None,
    all_: Annotated[bool, typer.Option("--all", help="Translate every remaining one.")] = False,
    sample: Annotated[
        int | None, typer.Option(help="Only a fixed random subset of N questions.")
    ] = None,
    config: Annotated[Path, typer.Option(help="Dataset settings.")] = Path("configs/data.yaml"),
    raw_out: Annotated[Path, typer.Option(help="Log of every reply (appended).")] = Path(
        "data/processed/translate_raw.jsonl"
    ),
    out: Annotated[Path, typer.Option(help="Accepted train rows (rebuilt).")] = Path(
        "data/processed/train_extra.jsonl"
    ),
) -> None:
    """Vietnamese for the Spider train questions ViSpider had from GPT (paid, DeepSeek)."""
    from vitinsql.data import load_data_config
    from vitinsql.generate.distill import pick_sample
    from vitinsql.generate.translate import load_english, translate_file
    from vitinsql.llm.client import DeepSeekClient, load_provider_config

    if limit is None and not all_:
        typer.echo("Give --limit N (try 100 first) or --all.", err=True)
        raise typer.Exit(code=2)
    cfg = load_data_config(config)
    samples = load_english(cfg.vispider_dir / "vispider_train.json")
    only = pick_sample([s.id for s in samples], sample) if sample is not None else None
    client = DeepSeekClient(load_provider_config("deepseek"), model=model)
    stats = translate_file(samples, raw_out, out, cfg, client, limit=None if all_ else limit,
                           only_ids=only)
    typer.echo(f"usable {stats['usable']} (dropped {stats['dropped']}); processed "
               f"{stats['processed']}, rejected {stats['rejected']}, "
               f"remaining {stats['remaining']}")
    typer.echo(f"cost this run ${stats['run_cost_usd']:.6f}; "
               f"total recorded ${stats['total_spent_usd']:.6f}")
    if stats["stopped"]:
        typer.echo(f"stopped: {stats['stopped']}", err=True)
    typer.echo(f"{stats['written']} rows written to {out}")


@data_app.command("distill")
def data_distill(
    model: Annotated[str, typer.Option(help="Teacher alias or id (flash, pro).")],
    limit: Annotated[int | None, typer.Option(help="Ask at most N new questions.")] = None,
    all_: Annotated[bool, typer.Option("--all", help="Ask every remaining question.")] = False,
    sample: Annotated[
        int | None, typer.Option(help="Only a fixed random subset of N train questions.")
    ] = None,
    seed: Annotated[int, typer.Option(help="Seed of --sample.")] = 0,
    redo_from: Annotated[
        Path | None,
        typer.Option(help="Only the questions whose answer in this distill file is not "
                          "acceptable (wrong result or a dropped INTERSECT)."),
    ] = None,
    dropped_only: Annotated[
        bool, typer.Option(help="With --redo-from: only right results that dropped INTERSECT.")
    ] = False,
    inp: Annotated[Path, typer.Option("--in", help="Train file (never eval data).")] = Path(
        "data/processed/train.jsonl"
    ),
    out: Annotated[Path | None, typer.Option(help="Output JSONL (appended).")] = None,
    db_root: Annotated[Path, typer.Option(help="Folder holding <db_id>/<db_id>.sqlite.")] = Path(
        "data/spider/spider_data/database"
    ),
    config: Annotated[Path, typer.Option(help="Provider settings.")] = Path(
        "configs/providers.yaml"
    ),
    ledger: Annotated[Path, typer.Option(help="Cost ledger (JSONL).")] = Path(
        "data/cost_ledger.jsonl"
    ),
) -> None:
    """Teacher SQL for train questions, graded against the gold result (paid, DeepSeek)."""
    import json

    from vitinsql.generate.distill import distill_file, pick_sample, redo_ids
    from vitinsql.llm.client import CostLedger, DeepSeekClient, load_provider_config

    if limit is None and not all_:
        typer.echo("Give --limit N (try 100 first) or --all.", err=True)
        raise typer.Exit(code=2)
    if "test_ood" in inp.name or "dev" in inp.name:
        typer.echo("Distillation reads train data only.", err=True)
        raise typer.Exit(code=2)
    cfg = load_provider_config("deepseek", config)
    client = DeepSeekClient(cfg, model=model, ledger=CostLedger(ledger))
    only_ids = None
    if sample is not None:
        ids = [json.loads(x)["id"] for x in inp.read_text(encoding="utf-8").splitlines() if x]
        only_ids = pick_sample(ids, sample, seed)
    if redo_from is not None:
        redo = redo_ids(redo_from, dropped_only)
        only_ids = redo if only_ids is None else sorted(set(only_ids) & set(redo))
        typer.echo(f"{len(only_ids)} questions to ask again from {redo_from}")
    out = out or Path(f"data/processed/distill_{client.model}.jsonl")
    stats = distill_file(inp, out, db_root, client, limit=None if all_ else limit,
                         only_ids=only_ids)
    typer.echo(f"processed {stats['processed']}, match {stats['match']}, "
               f"acceptable {stats['acceptable']}, "
               f"mismatch {stats['by_error']}, remaining {stats['remaining']}")
    typer.echo(f"cost this run ${stats['run_cost_usd']:.6f}; "
               f"total recorded ${stats['total_spent_usd']:.6f}")
    if stats["stopped"]:
        typer.echo(f"stopped: {stats['stopped']}", err=True)
    typer.echo(f"Written to {out}")


@data_app.command("build-distill")
def data_build_distill(
    distill: Annotated[
        list[Path],
        typer.Option(help="Output(s) of `vitinsql data distill`; repeat it, the first "
                          "acceptable answer wins."),
    ],
    train: Annotated[Path, typer.Option(help="Train file the teacher answered.")] = Path(
        "data/processed/train.jsonl"
    ),
    out: Annotated[Path, typer.Option(help="SFT v2 train file.")] = Path(
        "data/processed/train_distill.jsonl"
    ),
) -> None:
    """SFT v2 train file: teacher SQL where it matched the gold result, gold SQL elsewhere."""
    from vitinsql.generate.distill import build_distilled

    stats = build_distilled(train, distill, out)
    typer.echo(f"{stats['rows']} rows: teacher {stats['teacher']}, gold {stats['gold']} "
               f"(not asked {stats['not_asked']})")
    typer.echo(f"Written to {out}")


@data_app.command("synth")
def data_synth(
    model: Annotated[str, typer.Option(help="DeepSeek alias or id (flash, pro).")],
    calls: Annotated[int, typer.Option(help="Total calls of the plan (5 questions each).")],
    train: Annotated[Path, typer.Option(help="Train file: its databases, no repeats.")] = Path(
        "data/processed/train_distill_v3.jsonl"
    ),
    config: Annotated[Path, typer.Option(help="Dataset settings.")] = Path("configs/data.yaml"),
    raw_out: Annotated[Path, typer.Option(help="Log of every pair (appended).")] = Path(
        "data/processed/synth_raw.jsonl"
    ),
    out: Annotated[Path, typer.Option(help="Kept train rows (rebuilt).")] = Path(
        "data/processed/train_synth.jsonl"
    ),
) -> None:
    """New join questions with SQL on the train databases (paid, DeepSeek)."""
    from vitinsql.data import load_data_config
    from vitinsql.generate.synth import synth_file
    from vitinsql.llm.client import DeepSeekClient, load_provider_config

    if "test_ood" in train.name or "dev" in train.name:
        typer.echo("New questions are written on train databases only.", err=True)
        raise typer.Exit(code=2)
    client = DeepSeekClient(load_provider_config("deepseek"), model=model)
    stats = synth_file(train, raw_out, out, load_data_config(config), client, calls)
    typer.echo(f"calls {stats['calls']}, pairs {stats['pairs']}, kept {stats['kept']}, "
               f"rejected {stats['rejected']}")
    typer.echo(f"cost this run ${stats['run_cost_usd']:.6f}; "
               f"total recorded ${stats['total_spent_usd']:.6f}")
    if stats["stopped"]:
        typer.echo(f"stopped: {stats['stopped']}", err=True)
    typer.echo(f"{stats['written']} rows written to {out}")


@data_app.command("add-extra")
def data_add_extra(
    extra: Annotated[Path, typer.Option(help="New train rows (`data translate`).")],
    distill: Annotated[Path, typer.Option(help="`data distill` output for those rows.")],
    out: Annotated[Path, typer.Option(help="Larger SFT train file.")],
    base: Annotated[Path, typer.Option(help="SFT train file to extend.")] = Path(
        "data/processed/train_distill_v2_1.jsonl"
    ),
) -> None:
    """Extend an SFT train file with new questions the teacher answered right."""
    from vitinsql.generate.distill import add_verified

    stats = add_verified(base, extra, distill, out)
    typer.echo(", ".join(f"{k} {v}" for k, v in stats.items()))
    typer.echo(f"Written to {out}")


@data_app.command("build-rl")
def data_build_rl(
    train: Annotated[Path, typer.Option(help="Train file (questions and gold SQL).")] = Path(
        "data/processed/train.jsonl"
    ),
    db_root: Annotated[Path, typer.Option(help="Folder of the Spider databases.")] = Path(
        "data/spider/spider_data/database"
    ),
    out: Annotated[Path, typer.Option(help="GRPO question file.")] = Path(
        "data/processed/train_rl.jsonl"
    ),
) -> None:
    """GRPO questions: train questions whose gold result is hard to hit by luck."""
    from vitinsql.data.rl import build_rl

    stats = build_rl(train, db_root, out)
    typer.echo(", ".join(f"{k} {v}" for k, v in stats.items()))
    typer.echo(f"Written to {out}")


_CHECKED = Path("data/processed/test_ood_checked.jsonl")
_OOD_SQL = Path("data/processed/test_ood_sql.jsonl")
_DECISIONS = Path("configs/test_ood_review.yaml")


@data_app.command("ood-review")
def data_ood_review(
    out: Annotated[Path, typer.Option(help="Markdown review sheet.")] = Path(
        "data/processed/test_ood_review.md"
    ),
    per_db: Annotated[int, typer.Option(help="Random accepted items shown per database.")] = 8,
    decisions: Annotated[Path, typer.Option(help="Review decisions (YAML).")] = _DECISIONS,
) -> None:
    """Write the review sheet: flagged items with Claude's notes, then a random sample."""
    from vitinsql.generate.review import load_decisions, write_review

    stats = write_review(_CHECKED, _OOD_SQL, load_decisions(decisions), out, sample_per_db=per_db)
    typer.echo(f"{stats['flagged']} flagged + {stats['sampled']} sampled -> {out}")


@data_app.command("ood-build")
def data_ood_build(
    out: Annotated[Path, typer.Option(help="Final eval file.")] = Path(
        "data/processed/test_ood.jsonl"
    ),
    db_root: Annotated[Path, typer.Option(help="Folder of the custom databases.")] = Path(
        "data/custom_dbs"
    ),
    decisions: Annotated[Path, typer.Option(help="Review decisions (YAML).")] = _DECISIONS,
) -> None:
    """Build test_ood.jsonl (eval format) once the owner has reviewed the questions."""
    from vitinsql.generate.review import build_test_ood, load_decisions

    try:
        stats = build_test_ood(_CHECKED, _OOD_SQL, load_decisions(decisions), db_root, out)
    except PermissionError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"{stats['total']} questions on {stats['queries']} gold queries: {stats['by_db']}")
    typer.echo(f"by translation_method: {stats['by_translation_method']}")
    typer.echo(f"Written to {out}")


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


@app.command("regrade")
def regrade_cmd(
    report: Annotated[Path, typer.Option(help="Saved report JSON (EvalReport.save_json).")],
    db_root: Annotated[Path, typer.Option(help="Folder holding <db_id>/<db_id>.sqlite.")],
    out: Annotated[Path | None, typer.Option(help="Write the new report here.")] = None,
    timeout: Annotated[float, typer.Option(help="Seconds allowed per SQL statement.")] = 5.0,
) -> None:
    """Grade the SQL stored in a report again with the current grader (no model run)."""
    import json

    from vitinsql.eval import regrade_report

    before = json.loads(report.read_text(encoding="utf-8"))["n_correct"]
    new = regrade_report(report, db_root, timeout_s=timeout)
    typer.echo(f"{new.model}: {before} -> {new.n_correct} / {new.n} ({new.ex:.1%})")
    if out is not None:
        new.save_json(out)
        typer.echo(f"Report written to {out}")


@app.command("demo")
def demo_cmd(
    llama_server: Annotated[
        Path,
        typer.Option(help="llama.cpp's llama-server program.", envvar="VITINSQL_LLAMA_SERVER"),
    ],
    gguf: Annotated[Path, typer.Option(help="Model file (.gguf).", envvar="VITINSQL_GGUF")],
    db_root: Annotated[Path, typer.Option(help="Folder with the .sqlite databases.")] = Path(
        "data/custom_dbs"
    ),
    port: Annotated[int, typer.Option(help="Port of the page on this machine.")] = 7860,
    gpu_layers: Annotated[int, typer.Option(help="Model layers on the GPU; 0 = CPU only.")] = 99,
    open_browser: Annotated[bool, typer.Option(help="Open the page in the browser.")] = True,
) -> None:
    """Open the offline chat page: ask in Vietnamese, see the SQL and its result."""
    import webbrowser

    from vitinsql.demo.engine import LlamaServer, find_databases
    from vitinsql.demo.server import make_server

    for path in (llama_server, gguf):
        if not path.is_file():
            raise typer.BadParameter(f"file not found: {path}")
    if not find_databases(db_root):
        raise typer.BadParameter(
            f"no .sqlite file in {db_root}; run `vitinsql data custom-dbs` to build the samples"
        )
    model = LlamaServer(llama_server, gguf, gpu_layers)
    try:
        server = make_server(model, db_root, port)
        url = f"http://127.0.0.1:{server.server_port}"
        typer.echo(f"Demo: {url} (Ctrl+C to stop; model log: {model.log_path})")
        if open_browser:
            webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("Stopped.")
    finally:
        model.close()


if __name__ == "__main__":
    app()
