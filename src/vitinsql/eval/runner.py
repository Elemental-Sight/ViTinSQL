"""Run a model over samples, grade every answer and build a report."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from vitinsql.eval.dataset import Sample
from vitinsql.eval.grader import grade

# A "predictor" maps a sample to the SQL a model produced (None = no SQL could be extracted).
Predictor = Callable[[Sample], str | None]


def gold_predictor(sample: Sample) -> str | None:
    """A fake model that returns the gold SQL. EX must be 100%: it tests the grader itself."""
    return sample.gold_sql


@dataclass(frozen=True)
class SampleResult:
    id: str
    db_id: str
    sql_class: str | None
    translation_method: str | None
    pred_sql: str | None
    gold_sql: str
    correct: bool
    error_type: str | None
    error_message: str | None


@dataclass
class EvalReport:
    model: str
    results: list[SampleResult] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.results)

    @property
    def n_correct(self) -> int:
        return sum(r.correct for r in self.results)

    @property
    def ex(self) -> float:
        """Execution accuracy over all samples (gold errors count as wrong, so they are visible)."""
        return self.n_correct / self.n if self.n else 0.0

    def error_counts(self) -> dict[str, int]:
        counts = Counter(r.error_type for r in self.results if r.error_type)
        return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))

    def breakdown(self, key: str) -> dict[str, tuple[int, int]]:
        """Group by `db_id`, `sql_class` or `translation_method`: group -> (samples, correct)."""
        groups: dict[str, list[int]] = {}
        for r in self.results:
            name = getattr(r, key)
            g = groups.setdefault(str(name) if name is not None else "(none)", [0, 0])
            g[0] += 1
            g[1] += r.correct
        return {k: (v[0], v[1]) for k, v in sorted(groups.items())}

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "n": self.n,
            "n_correct": self.n_correct,
            "ex": self.ex,
            "error_counts": self.error_counts(),
            "by_sql_class": self.breakdown("sql_class"),
            "by_translation_method": self.breakdown("translation_method"),
            "by_db_id": self.breakdown("db_id"),
            "results": [asdict(r) for r in self.results],
        }

    def save_json(self, path: str | Path) -> None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")

    def to_markdown(self) -> str:
        """Tables for `docs/results.md`: overall, then by SQL class, translation method, errors."""
        lines = [
            f"**{self.model}**: EX = {self.ex:.1%} ({self.n_correct}/{self.n})",
            "",
        ]

        def table(title: str, key: str) -> None:
            data = self.breakdown(key)
            if list(data) == ["(none)"]:
                return
            lines.extend([f"| {title} | n | correct | EX |", "|---|---:|---:|---:|"])
            for name, (n, c) in data.items():
                lines.append(f"| {name} | {n} | {c} | {c / n:.1%} |")
            lines.append("")

        table("SQL class", "sql_class")
        table("Translation method", "translation_method")
        errors = self.error_counts()
        if errors:
            lines.extend(["| Error type | count |", "|---|---:|"])
            lines.extend(f"| {k} | {v} |" for k, v in errors.items())
            lines.append("")
        return "\n".join(lines)


def regrade_report(path: str | Path, db_root: str | Path, timeout_s: float = 5.0) -> EvalReport:
    """Grade the SQL stored in a saved report again (e.g. after a grader change), no model run."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    report = EvalReport(model=data["model"])
    for r in data["results"]:
        db = Path(db_root) / r["db_id"] / f"{r['db_id']}.sqlite"
        g = grade(r["pred_sql"], r["gold_sql"], db, timeout_s=timeout_s)
        report.results.append(
            SampleResult(
                **{**r, "correct": g.correct,
                   "error_type": g.error_type.value if g.error_type else None,
                   "error_message": g.error_message}
            )
        )
    return report


def run_eval(
    samples: Sequence[Sample],
    predict: Predictor,
    db_root: str | Path,
    model: str,
    timeout_s: float = 5.0,
) -> EvalReport:
    """Ask `predict` for SQL on every sample, grade it, and collect the results."""
    report = EvalReport(model=model)
    for s in samples:
        pred = predict(s)
        g = grade(pred, s.gold_sql, s.db_path(db_root), timeout_s=timeout_s)
        report.results.append(
            SampleResult(
                id=s.id,
                db_id=s.db_id,
                sql_class=s.sql_class,
                translation_method=s.translation_method,
                pred_sql=pred,
                gold_sql=s.gold_sql,
                correct=g.correct,
                error_type=g.error_type.value if g.error_type else None,
                error_message=g.error_message,
            )
        )
    return report
