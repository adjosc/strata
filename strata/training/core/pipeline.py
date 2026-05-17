"""Training pipeline orchestration."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from strata.training.core.adapters import load_from_spec
from strata.training.core.contracts import (
    DataSourceSpec,
    TrainingJobSpec,
    TrainingResult,
    TrainingSample,
    TrainingValidationReport,
)
from strata.training.core.samples import detect_modalities, label_coverage, merge_samples
from strata.training.core.trainers import run_distillation_training, run_triage_training
from strata.training.triage.data import load_feedback_as_labels
from strata.training.core.contracts import TrainingSample as TS


class TrainingPipeline:
    """Load data from multiple sources, validate, and train."""

    def load_samples(self, spec: TrainingJobSpec) -> list[TrainingSample]:
        batches: list[list[TrainingSample]] = []
        for source in spec.data_sources:
            batches.append(load_from_spec(source))
        if spec.feedback_path and Path(spec.feedback_path).exists():
            feedback_samples = []
            for idx, ex in enumerate(load_feedback_as_labels(spec.feedback_path)):
                feedback_samples.append(
                    TS(
                        id=f"fb-{idx}",
                        modalities={"text": ex.text},
                        labels={"tier": ex.tier} if ex.tier else {},
                        source_uri=spec.feedback_path or "",
                    ),
                )
            batches.append(feedback_samples)
        return merge_samples(batches, dedupe=spec.dedupe)

    def validate(self, spec: TrainingJobSpec) -> TrainingValidationReport:
        errors: list[str] = []
        sources_info: list[dict[str, Any]] = []
        try:
            samples = self.load_samples(spec)
        except Exception as exc:
            return TrainingValidationReport(errors=[str(exc)])
        for source in spec.data_sources:
            sources_info.append({"type": source.type, "path": source.path, "dataset_id": source.dataset_id})
        modalities = detect_modalities(samples)
        labels = label_coverage(samples)
        if spec.family == "triage":
            if not any(labels.get(k, 0) > 0 for k in ("intent", "complexity", "risk")):
                errors.append("triage requires at least one of intent/complexity/risk labels")
        if spec.family == "distillation":
            has_pairs = any(
                s.modalities.get("response") or s.modalities.get("messages") for s in samples
            )
            if not has_pairs:
                errors.append("distillation requires response or messages modality")
        return TrainingValidationReport(
            sample_count=len(samples),
            modalities_detected=modalities,
            label_keys=list(labels.keys()),
            label_coverage=labels,
            sources=sources_info,
            errors=errors,
        )

    def run(self, spec: TrainingJobSpec) -> TrainingResult:
        report = self.validate(spec)
        if report.errors:
            msg = "; ".join(report.errors)
            raise ValueError(msg)
        samples = self.load_samples(spec)
        if len(samples) < 4 and spec.family == "triage":
            raise ValueError("Need at least 4 training samples")
        if spec.family == "triage":
            return run_triage_training(spec, samples)
        if spec.family == "distillation":
            return run_distillation_training(spec, samples)
        msg = f"Unsupported family: {spec.family}"
        raise ValueError(msg)


def run_training_job(spec: TrainingJobSpec) -> TrainingResult:
    return TrainingPipeline().run(spec)


def spec_from_legacy_triage(
    *,
    target: str,
    data_paths: list[str],
    output: str,
    version: str,
    feedback: str | None,
    promote: bool,
) -> TrainingJobSpec:
    sources = [DataSourceSpec(type="jsonl", path=p) for p in data_paths]
    return TrainingJobSpec(
        family="triage",
        model_name=target,
        data_sources=sources,
        version=version,
        output_root=output,
        promote=promote,
        feedback_path=feedback,
    )
