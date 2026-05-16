"""CLI for triage classifier training: python -m strata.training.triage.train"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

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
    if feedback:
        examples.extend(load_feedback_as_labels(feedback))
    return examples


def train_all(data_paths: list[str], output: str, version: str, feedback: str | None) -> None:
    examples = _load_examples(data_paths, feedback)
    if len(examples) < 4:
        raise SystemExit("Need at least 4 labeled examples to train")
    registry = ModelRegistry(output)
    features = FeatureExtractor()
    data_hash = _data_hash([Path(p) for p in data_paths])

    intent_pairs = [(e.text, e.intent) for e in examples if e.intent]
    if len(intent_pairs) >= 4:
        texts, labels = zip(*intent_pairs, strict=True)
        artifact = MLIntentClassifier.train(list(texts), list(labels), feature_extractor=features)
        registry.register(
            ModelMetadata(name="intent", version=version, training_data_hash=data_hash, metrics={}),
            artifact,
        )

    complexity_pairs = [(e.text, e.complexity) for e in examples if e.complexity is not None]
    if len(complexity_pairs) >= 4:
        texts, labels = zip(*complexity_pairs, strict=True)
        artifact = MLComplexityEstimator.train(list(texts), list(labels), feature_extractor=features)
        registry.register(
            ModelMetadata(name="complexity", version=version, training_data_hash=data_hash, metrics={}),
            artifact,
        )

    risk_pairs = [(e.text, e.risk) for e in examples if e.risk]
    if len(risk_pairs) >= 4:
        texts, labels = zip(*risk_pairs, strict=True)
        artifact = MLRiskClassifier.train(list(texts), list(labels), feature_extractor=features)
        registry.register(
            ModelMetadata(name="risk", version=version, training_data_hash=data_hash, metrics={}),
            artifact,
        )
    registry.promote("intent", version)
    registry.promote("complexity", version)
    registry.promote("risk", version)
    print(f"Trained models under {output} version {version}")


def train_intent(examples: list[LabeledExample], output: str, version: str, data_paths: list[str]) -> None:
    labeled = [e for e in examples if e.intent]
    if len(labeled) < 4:
        raise SystemExit("Need at least 4 intent-labeled examples")
    train_set, val_set, _ = stratified_split(labeled)
    texts = [e.text for e in train_set]
    labels = [str(e.intent) for e in train_set]
    features = FeatureExtractor()
    artifact = MLIntentClassifier.train(texts, labels, feature_extractor=features)
    accuracy = 0.0
    if val_set:
        import asyncio

        from sklearn.metrics import accuracy_score

        clf = MLIntentClassifier(feature_extractor=features, artifact=artifact)
        preds, truths = [], []
        for item in val_set:
            intent, _ = asyncio.run(clf.classify(item.text, {}))
            preds.append(intent)
            truths.append(str(item.intent))
        accuracy = float(accuracy_score(truths, preds))
    registry = ModelRegistry(output)
    meta = ModelMetadata(
        name="intent",
        version=version,
        training_data_hash=_data_hash([Path(p) for p in data_paths]),
        metrics={"accuracy": accuracy},
    )
    registry.register(meta, artifact)
    registry.promote("intent", version)
    print(f"Intent model accuracy (val): {accuracy:.3f}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.training.triage.train")
    parser.add_argument("target", choices=["intent", "complexity", "risk", "all"])
    parser.add_argument("--data", nargs="*", default=["eval-data/training/triage_bootstrap.jsonl"])
    parser.add_argument("--bootstrap", default=None)
    parser.add_argument("--feedback", default="data/router_feedback.jsonl")
    parser.add_argument("--output", default="models/triage")
    parser.add_argument("--version", default="v1")
    args = parser.parse_args(argv)

    data_paths = list(args.data)
    if args.bootstrap:
        data_paths.append(args.bootstrap)
    examples = _load_examples(data_paths, args.feedback)

    if args.target == "all":
        train_all(data_paths, args.output, args.version, args.feedback)
    elif args.target == "intent":
        train_intent(examples, args.output, args.version, data_paths)


if __name__ == "__main__":
    main()
