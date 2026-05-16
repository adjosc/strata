"""Tier C/D → Tier B distillation pipeline."""

from strata.training.distillation.collector import TraceCollector
from strata.training.distillation.deploy import CanaryDeployer
from strata.training.distillation.evaluator import DistillationEvaluator

__all__ = ["CanaryDeployer", "DistillationEvaluator", "TraceCollector"]
