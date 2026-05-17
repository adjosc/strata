"""Multi-model training core."""

from strata.training.core.contracts import (
    ColumnMap,
    DataSourceSpec,
    TrainingJobSpec,
    TrainingResult,
    TrainingSample,
    TrainingValidationReport,
)
from strata.training.core.pipeline import TrainingPipeline, run_training_job, spec_from_legacy_triage
from strata.training.core.registry import UnifiedModelRegistry

__all__ = [
    "ColumnMap",
    "DataSourceSpec",
    "TrainingJobSpec",
    "TrainingPipeline",
    "TrainingResult",
    "TrainingSample",
    "TrainingValidationReport",
    "UnifiedModelRegistry",
    "run_training_job",
    "spec_from_legacy_triage",
]
