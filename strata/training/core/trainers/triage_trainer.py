"""Triage family trainers."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Any

from strata.training.core.contracts import TrainingJobSpec, TrainingResult, TrainingSample
from strata.training.core.encoders import build_encoder_for_samples
from strata.training.core.encoders.wrapper import EncoderFeatureAdapter
from strata.training.core.registry import UnifiedModelMetadata, UnifiedModelRegistry
from strata.training.core.samples import detect_modalities
from strata.training.triage.complexity import MLComplexityEstimator
from strata.training.triage.intent import MLIntentClassifier
from strata.training.triage.risk import MLRiskClassifier


def _data_hash(samples: list[TrainingSample]) -> str:
    digest = hashlib.sha256()
    for s in samples[:100]:
        digest.update(s.primary_text().encode())
    return digest.hexdigest()[:16]


def _validation_accuracy(
    clf: Any,
    val_set: list[TrainingSample],
    features: EncoderFeatureAdapter,
    *,
    label_attr: str,
) -> float:
    if not val_set:
        return 0.0
    from sklearn.metrics import accuracy_score

    preds: list[Any] = []
    truths: list[Any] = []
    for item in val_set:
        pred, _ = asyncio.run(clf.classify(item.primary_text(), {}))
        preds.append(pred)
        if label_attr == "complexity":
            truths.append(item.labels.get("complexity"))
        else:
            truths.append(str(item.labels.get(label_attr)))
    return float(accuracy_score(truths, preds))


def train_triage_head(
    samples: list[TrainingSample],
    *,
    head: str,
    registry: UnifiedModelRegistry,
    version: str,
    features: EncoderFeatureAdapter,
    promote: bool,
) -> dict[str, Any]:
    labeled = [s for s in samples if s.labels.get(head) is not None]
    if head == "intent":
        key = "intent"
    elif head == "complexity":
        key = "complexity"
    else:
        key = "risk"
    if len(labeled) < 4:
        raise ValueError(f"Need at least 4 labeled examples for {head}")

    import random

    rng = random.Random(42)
    order = list(range(len(labeled)))
    rng.shuffle(order)
    split_at = max(1, int(len(order) * 0.7))
    train_samples = [labeled[i] for i in order[:split_at]]
    val_samples = [labeled[i] for i in order[split_at:]]

    texts = [s.primary_text() for s in train_samples]
    if head == "complexity":
        labels = [int(s.labels["complexity"]) for s in train_samples]
        artifact = MLComplexityEstimator.train(texts, labels, feature_extractor=features)  # type: ignore[arg-type]
        clf: Any = MLComplexityEstimator(feature_extractor=features, artifact=artifact)  # type: ignore[arg-type]
        label_attr = "complexity"
    elif head == "risk":
        labels = [str(s.labels["risk"]) for s in train_samples]
        artifact = MLRiskClassifier.train(texts, labels, feature_extractor=features)  # type: ignore[arg-type]
        clf = MLRiskClassifier(feature_extractor=features, artifact=artifact)  # type: ignore[arg-type]
        label_attr = "risk"
    else:
        labels = [str(s.labels["intent"]) for s in train_samples]
        artifact = MLIntentClassifier.train(texts, labels, feature_extractor=features)  # type: ignore[arg-type]
        clf = MLIntentClassifier(feature_extractor=features, artifact=artifact)
        label_attr = "intent"

    artifact["encoder_spec"] = features.encoder_spec
    accuracy = _validation_accuracy(clf, val_samples, features, label_attr=label_attr) if val_samples else 0.0

    meta = UnifiedModelMetadata(
        family="triage",
        name=head,
        version=version,
        training_data_hash=_data_hash(samples),
        metrics={"accuracy": accuracy},
        modalities_used=detect_modalities(samples),
        label_schema=[key],
        trainer_backend="sklearn",
    )
    registry.register(meta, artifact)
    if promote:
        registry.promote("triage", head, version)
    return {"name": head, "version": version, "metrics": meta.metrics, "promoted": promote}


def run_triage_training(
    spec: TrainingJobSpec,
    samples: list[TrainingSample],
) -> TrainingResult:
    composite = build_encoder_for_samples(
        samples,
        text_model=str(spec.hyperparams.get("text_model", "sentence-transformers/all-MiniLM-L6-v2")),
    )
    features = EncoderFeatureAdapter(composite)
    registry = UnifiedModelRegistry(spec.output_root)
    target = spec.model_name
    heads = ["intent", "complexity", "risk"] if target == "all" else [target]
    models: dict[str, Any] = {}
    promoted: list[str] = []
    for head in heads:
        info = train_triage_head(
            samples,
            head=head,
            registry=registry,
            version=spec.version,
            features=features,
            promote=spec.promote,
        )
        models[head] = info
        if spec.promote:
            promoted.append(head)
    triage_legacy = registry.family_path("triage")
    triage_legacy.mkdir(parents=True, exist_ok=True)
    from strata.training.triage.registry import ModelMetadata, ModelRegistry

    legacy_reg = ModelRegistry(triage_legacy)
    for head, info in models.items():
        unified_meta, artifact = registry.load("triage", head, spec.version)
        legacy_meta = ModelMetadata(
            name=unified_meta.name,
            version=unified_meta.version,
            training_data_hash=unified_meta.training_data_hash,
            metrics=unified_meta.metrics,
            production=unified_meta.production,
        )
        legacy_reg.register(legacy_meta, artifact)
        if spec.promote:
            legacy_reg.promote(head, spec.version)

    return TrainingResult(
        family="triage",
        model_name=target,
        version=spec.version,
        output_root=spec.output_root,
        metrics={h: m.get("metrics", {}) for h, m in models.items()},
        promoted=promoted,
        modalities_used=detect_modalities(samples),
    )
