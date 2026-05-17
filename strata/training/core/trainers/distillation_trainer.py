"""Distillation family trainers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from strata.training.core.contracts import TrainingJobSpec, TrainingResult, TrainingSample
from strata.training.core.registry import UnifiedModelMetadata, UnifiedModelRegistry
from strata.training.core.samples import detect_modalities
from strata.training.distillation.trainer import LoRATrainer, PromptDistillationTrainer


def _samples_to_distill_examples(samples: list[TrainingSample]) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for sample in samples:
        if "messages" in sample.modalities:
            examples.append({"messages": sample.modalities["messages"], "metadata": sample.metadata})
            continue
        text = sample.primary_text()
        response = sample.modalities.get("response", sample.labels.get("response", ""))
        if text and response:
            examples.append(
                {
                    "input": text,
                    "response": str(response),
                    "messages": [
                        {"role": "user", "content": text},
                        {"role": "assistant", "content": str(response)},
                    ],
                },
            )
    return examples


def run_distillation_training(
    spec: TrainingJobSpec,
    samples: list[TrainingSample],
) -> TrainingResult:
    examples = _samples_to_distill_examples(samples)
    if not examples:
        raise ValueError("No distillation examples (need text+response or messages)")
    backend = str(spec.hyperparams.get("backend", "prompt"))
    out_dir = str(Path(spec.output_root) / "distillation" / spec.model_name / spec.version)
    trainer = PromptDistillationTrainer() if backend == "prompt" else LoRATrainer()
    meta = trainer.train(examples, out_dir)
    registry = UnifiedModelRegistry(spec.output_root)
    unified = UnifiedModelMetadata(
        family="distillation",
        name=spec.model_name,
        version=spec.version,
        training_data_hash="",
        metrics={"example_count": float(len(examples))},
        modalities_used=detect_modalities(samples),
        label_schema=["messages"],
        trainer_backend=backend,
        production=spec.promote,
    )
    registry.register(unified, {"metadata": meta, "output_dir": out_dir})
    if spec.promote:
        registry.promote("distillation", spec.model_name, spec.version)
    return TrainingResult(
        family="distillation",
        model_name=spec.model_name,
        version=spec.version,
        output_root=spec.output_root,
        metrics=meta,
        artifacts={"output_dir": out_dir},
        promoted=[spec.model_name] if spec.promote else [],
        modalities_used=detect_modalities(samples),
    )
