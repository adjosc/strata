"""Triage classifier training CLI and programmatic API."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from strata.training.triage.complexity import MLComplexityEstimator
from strata.training.triage.data import (
    LabeledExample,
    load_feedback_as_labels,
    load_jsonl_labels,
    stratified_split,
)
from strata.training.triage.features import FeatureExtractor
from strata.training.triage.intent import MLIntentClassifier
from strata.training.triage.registry import ModelMetadata, ModelRegistry
from strata.training.triage.risk import MLRiskClassifier

TargetName = Literal["intent", "complexity", "risk", "all"]


@dataclass
class TrainingRunResult:
    """Result of a triage training run."""

    target: str
    version: str
    output: str
    models: dict[str, dict[str, Any]] = field(default_factory=dict)
    promoted: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "version": self.version,
            "output": self.output,
            "models": self.models,
            "promoted": self.promoted,
        }


def _data_hash(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        if path.exists():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _load_examples(data_paths: list[str], feedback: str | None) -> list[LabeledExample]:
    examples: list[LabeledExample] = []
    for path in data_paths:
        examples.extend(load_jsonl_labels(path))
    if feedback and Path(feedback).exists():
        examples.extend(load_feedback_as_labels(feedback))
    return examples


def _validation_accuracy(
    clf: MLIntentClassifier | MLComplexityEstimator | MLRiskClassifier,
    val_set: list[LabeledExample],
    *,
    label_attr: str,
) -> float:
    if not val_set:
        return 0.0
    from sklearn.metrics import accuracy_score

    preds: list[Any] = []
    truths: list[Any] = []
    for item in val_set:
        if label_attr == "intent":
            pred, _ = asyncio.run(clf.classify(item.text, {}))  # type: ignore[union-attr]
            preds.append(pred)
            truths.append(str(item.intent))
        elif label_attr == "complexity":
            pred, _ = asyncio.run(clf.classify(item.text, {}))  # type: ignore[union-attr]
            preds.append(pred)
            truths.append(item.complexity)
        else:
            pred, _ = asyncio.run(clf.classify(item.text, {}))  # type: ignore[union-attr]
            preds.append(pred)
            truths.append(str(item.risk))
    return float(accuracy_score(truths, preds))


def train_intent(
    examples: list[LabeledExample],
    output: str,
    version: str,
    data_paths: list[str],
    *,
    promote: bool = True,
) -> dict[str, Any]:
    labeled = [e for e in examples if e.intent]
    if len(labeled) < 4:
        raise ValueError("Need at least 4 intent-labeled examples")
    train_set, val_set, _ = stratified_split(labeled)
    texts = [e.text for e in train_set]
    labels = [str(e.intent) for e in train_set]
    features = FeatureExtractor()
    artifact = MLIntentClassifier.train(texts, labels, feature_extractor=features)
    accuracy = 0.0
    if val_set:
        clf = MLIntentClassifier(feature_extractor=features, artifact=artifact)
        accuracy = _validation_accuracy(clf, val_set, label_attr="intent")
    registry = ModelRegistry(output)
    meta = ModelMetadata(
        name="intent",
        version=version,
        training_data_hash=_data_hash([Path(p) for p in data_paths]),
        metrics={"accuracy": accuracy, "train_size": float(len(train_set)), "val_size": float(len(val_set))},
    )
    registry.register(meta, artifact)
    if promote:
        registry.promote("intent", version)
    return {"name": "intent", "version": version, "metrics": meta.metrics, "promoted": promote}


def train_complexity(
    examples: list[LabeledExample],
    output: str,
    version: str,
    data_paths: list[str],
    *,
    promote: bool = True,
) -> dict[str, Any]:
    labeled = [e for e in examples if e.complexity is not None]
    if len(labeled) < 4:
        raise ValueError("Need at least 4 complexity-labeled examples")
    train_set, val_set, _ = stratified_split(labeled)
    texts = [e.text for e in train_set]
    labels = [int(e.complexity) for e in train_set if e.complexity is not None]
    features = FeatureExtractor()
    artifact = MLComplexityEstimator.train(texts, labels, feature_extractor=features)
    accuracy = 0.0
    if val_set:
        clf = MLComplexityEstimator(feature_extractor=features, artifact=artifact)
        accuracy = _validation_accuracy(clf, val_set, label_attr="complexity")
    registry = ModelRegistry(output)
    meta = ModelMetadata(
        name="complexity",
        version=version,
        training_data_hash=_data_hash([Path(p) for p in data_paths]),
        metrics={"accuracy": accuracy, "train_size": float(len(train_set)), "val_size": float(len(val_set))},
    )
    registry.register(meta, artifact)
    if promote:
        registry.promote("complexity", version)
    return {"name": "complexity", "version": version, "metrics": meta.metrics, "promoted": promote}


def train_risk(
    examples: list[LabeledExample],
    output: str,
    version: str,
    data_paths: list[str],
    *,
    promote: bool = True,
) -> dict[str, Any]:
    labeled = [e for e in examples if e.risk]
    if len(labeled) < 4:
        raise ValueError("Need at least 4 risk-labeled examples")
    train_set, val_set, _ = stratified_split(labeled)
    texts = [e.text for e in train_set]
    labels = [str(e.risk) for e in train_set]
    features = FeatureExtractor()
    artifact = MLRiskClassifier.train(texts, labels, feature_extractor=features)
    accuracy = 0.0
    if val_set:
        clf = MLRiskClassifier(feature_extractor=features, artifact=artifact)
        accuracy = _validation_accuracy(clf, val_set, label_attr="risk")
    registry = ModelRegistry(output)
    meta = ModelMetadata(
        name="risk",
        version=version,
        training_data_hash=_data_hash([Path(p) for p in data_paths]),
        metrics={"accuracy": accuracy, "train_size": float(len(train_set)), "val_size": float(len(val_set))},
    )
    registry.register(meta, artifact)
    if promote:
        registry.promote("risk", version)
    return {"name": "risk", "version": version, "metrics": meta.metrics, "promoted": promote}


def train_all(
    data_paths: list[str],
    output: str,
    version: str,
    feedback: str | None,
    *,
    promote: bool = True,
) -> dict[str, dict[str, Any]]:
    examples = _load_examples(data_paths, feedback)
    if len(examples) < 4:
        raise ValueError("Need at least 4 labeled examples to train")
    models: dict[str, dict[str, Any]] = {}
    intent_pairs = [e for e in examples if e.intent]
    if len(intent_pairs) >= 4:
        models["intent"] = train_intent(examples, output, version, data_paths, promote=promote)
    complexity_pairs = [e for e in examples if e.complexity is not None]
    if len(complexity_pairs) >= 4:
        models["complexity"] = train_complexity(examples, output, version, data_paths, promote=promote)
    risk_pairs = [e for e in examples if e.risk]
    if len(risk_pairs) >= 4:
        models["risk"] = train_risk(examples, output, version, data_paths, promote=promote)
    if not models:
        raise ValueError("Insufficient labeled data for any classifier head")
    return models


def run_triage_training(
    target: TargetName,
    *,
    data_paths: list[str] | None = None,
    output: str = "models/triage",
    version: str = "v1",
    feedback: str | None = "data/router_feedback.jsonl",
    promote: bool = True,
) -> TrainingRunResult:
    """Programmatic entrypoint for CLI, jobs, and Colab."""
    paths = list(data_paths or ["eval-data/training/triage_bootstrap.jsonl"])
    examples = _load_examples(paths, feedback)
    result = TrainingRunResult(target=target, version=version, output=output)

    if target == "all":
        result.models = train_all(paths, output, version, feedback, promote=promote)
        result.promoted = list(result.models.keys()) if promote else []
    elif target == "intent":
        result.models["intent"] = train_intent(examples, output, version, paths, promote=promote)
        if promote:
            result.promoted.append("intent")
    elif target == "complexity":
        result.models["complexity"] = train_complexity(examples, output, version, paths, promote=promote)
        if promote:
            result.promoted.append("complexity")
    elif target == "risk":
        result.models["risk"] = train_risk(examples, output, version, paths, promote=promote)
        if promote:
            result.promoted.append("risk")
    else:
        msg = f"Unknown target: {target}"
        raise ValueError(msg)
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.training.triage.train")
    parser.add_argument("target", choices=["intent", "complexity", "risk", "all"])
    parser.add_argument("--data", nargs="*", default=["eval-data/training/triage_bootstrap.jsonl"])
    parser.add_argument("--bootstrap", default=None)
    parser.add_argument("--feedback", default="data/router_feedback.jsonl")
    parser.add_argument("--output", default="models/triage")
    parser.add_argument("--version", default="v1")
    parser.add_argument("--no-promote", action="store_true")
    args = parser.parse_args(argv)

    data_paths = list(args.data)
    if args.bootstrap:
        data_paths.append(args.bootstrap)

    run = run_triage_training(
        args.target,  # type: ignore[arg-type]
        data_paths=data_paths,
        output=args.output,
        version=args.version,
        feedback=args.feedback,
        promote=not args.no_promote,
    )
    for name, info in run.models.items():
        metrics = info.get("metrics", {})
        acc = metrics.get("accuracy")
        if acc is not None:
            print(f"{name} accuracy (val): {acc:.3f}")
    print(f"Trained models under {run.output} version {run.version}")


if __name__ == "__main__":
    main()
