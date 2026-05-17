"""Training pipeline validation and merge tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from strata.training.core.contracts import ColumnMap, DataSourceSpec, TrainingJobSpec
from strata.training.core.pipeline import TrainingPipeline

FIXTURES = Path(__file__).parent / "fixtures"
BOOTSTRAP = Path("eval-data/training/triage_bootstrap.jsonl")


def test_validate_csv_source() -> None:
    spec = TrainingJobSpec(
        family="triage",
        model_name="all",
        data_sources=[
            DataSourceSpec(
                type="csv",
                path=str(FIXTURES / "triage_sample.csv"),
                column_map=ColumnMap(text="text", intent="intent"),
            ),
        ],
        feedback_path=None,
    )
    report = TrainingPipeline().validate(spec)
    assert report.sample_count == 8
    assert "intent" in report.label_coverage
    assert not report.errors


def test_validate_merged_jsonl_csv() -> None:
    if not BOOTSTRAP.exists():
        pytest.skip("bootstrap missing")
    spec = TrainingJobSpec(
        family="triage",
        model_name="all",
        data_sources=[
            DataSourceSpec(type="jsonl", path=str(BOOTSTRAP), limit=10),
            DataSourceSpec(
                type="csv",
                path=str(FIXTURES / "triage_sample.csv"),
                column_map=ColumnMap(text="text", intent="intent"),
            ),
        ],
        dedupe=True,
        feedback_path=None,
    )
    report = TrainingPipeline().validate(spec)
    assert report.sample_count >= 10
    assert "text" in report.modalities_detected


@pytest.mark.slow
def test_pipeline_train_intent_from_csv(tmp_path: Path) -> None:
    spec = TrainingJobSpec(
        family="triage",
        model_name="intent",
        data_sources=[
            DataSourceSpec(
                type="csv",
                path=str(FIXTURES / "triage_sample.csv"),
                column_map=ColumnMap(text="text", intent="intent", complexity="complexity", risk="risk"),
            ),
        ],
        version="test-v1",
        output_root=str(tmp_path / "models"),
        promote=False,
        feedback_path=None,
    )
    result = TrainingPipeline().run(spec)
    assert result.family == "triage"
    assert result.metrics.get("intent")
