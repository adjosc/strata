"""STRATA evaluation harness and golden datasets."""

from strata.eval.harness import EvalHarness, EvalReport
from strata.eval.metrics import ece, routing_accuracy, routing_efficiency
from strata.eval.regression import RegressionDetector, RegressionReport

__all__ = [
    "EvalHarness",
    "EvalReport",
    "RegressionDetector",
    "RegressionReport",
    "ece",
    "routing_accuracy",
    "routing_efficiency",
]
