"""Canonical training contracts for multi-model STRATA training."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ModelFamily = Literal["triage", "distillation", "embedding"]
SourceType = Literal["jsonl", "csv", "traces", "huggingface", "file_bundle"]


class ColumnMap(BaseModel):
    """Maps source columns/fields to modalities and labels."""

    text: str | None = None
    input: str | None = None
    response: str | None = None
    intent: str | None = None
    complexity: str | None = None
    risk: str | None = None
    tier: str | None = None
    image_path: str | None = None
    tabular: dict[str, str] = Field(default_factory=dict)
    extra_modalities: dict[str, str] = Field(default_factory=dict)
    extra_labels: dict[str, str] = Field(default_factory=dict)


class DataSourceSpec(BaseModel):
    """Declarative training data source."""

    type: SourceType
    path: str | None = None
    dataset_id: str | None = None
    split: str = "train"
    column_map: ColumnMap = Field(default_factory=ColumnMap)
    feedback_path: str | None = None
    limit: int | None = None
    filters: dict[str, str] = Field(default_factory=dict)


class TrainingSample(BaseModel):
    """Unified training row with open modalities and labels."""

    id: str
    modalities: dict[str, Any] = Field(default_factory=dict)
    labels: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_uri: str = ""

    def primary_text(self) -> str:
        if "text" in self.modalities and self.modalities["text"]:
            return str(self.modalities["text"])
        if "messages" in self.modalities:
            msgs = self.modalities["messages"]
            if isinstance(msgs, list) and msgs:
                first = msgs[0]
                if isinstance(first, dict) and first.get("content"):
                    return str(first["content"])
        return str(self.metadata.get("input", ""))


class TrainingJobSpec(BaseModel):
    """Job specification for TrainingPipeline."""

    family: ModelFamily = "triage"
    model_name: str = "all"
    data_sources: list[DataSourceSpec] = Field(default_factory=list)
    version: str = "v1"
    output_root: str = "models"
    promote: bool = True
    dedupe: bool = True
    hyperparams: dict[str, Any] = Field(default_factory=dict)
    feedback_path: str | None = "data/router_feedback.jsonl"


class TrainingValidationReport(BaseModel):
    """Dry-run validation output."""

    sample_count: int = 0
    modalities_detected: list[str] = Field(default_factory=list)
    label_keys: list[str] = Field(default_factory=list)
    label_coverage: dict[str, float] = Field(default_factory=dict)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class TrainingResult(BaseModel):
    """Result of a training pipeline run."""

    family: str
    model_name: str
    version: str
    output_root: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    artifacts: dict[str, str] = Field(default_factory=dict)
    promoted: list[str] = Field(default_factory=list)
    modalities_used: list[str] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()
