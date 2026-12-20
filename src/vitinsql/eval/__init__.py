"""Evaluation: Execution Accuracy (EX) grader, dataset loading and reports."""

from vitinsql.eval.compare import has_order_by, results_match
from vitinsql.eval.dataset import Sample, load_processed_samples, load_samples
from vitinsql.eval.grader import ErrorType, GradeResult, grade
from vitinsql.eval.runner import (
    EvalReport,
    SampleResult,
    gold_predictor,
    regrade_report,
    run_eval,
)

__all__ = [
    "ErrorType",
    "EvalReport",
    "GradeResult",
    "Sample",
    "SampleResult",
    "gold_predictor",
    "grade",
    "has_order_by",
    "load_processed_samples",
    "load_samples",
    "regrade_report",
    "results_match",
    "run_eval",
]
