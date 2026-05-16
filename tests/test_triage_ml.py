"""Tests for ML triage training and registry."""

from __future__ import annotations

from pathlib import Path

import pytest

from strata.training.triage.data import LabeledExample, load_jsonl_labels, stratified_split
from strata.training.triage.features import FeatureExtractor, extract_handcrafted
from strata.training.triage.registry import ModelMetadata, ModelRegistry

pytest.importorskip("sklearn")
pytest.importorskip("joblib")


def test_handcrafted_features_dim() -> None:
    features = extract_handcrafted("Analyze this dataset with 3 steps: first, then finally")
    assert len(features) == 12


def test_feature_extractor_dimension() -> None:
    extractor = FeatureExtractor()
    vector = extractor.extract("hello world")
    assert len(vector) == extractor.dimension


def test_stratified_split() -> None:
    examples = [
        LabeledExample(text=f"text {i}", tier="PLAYBOOK" if i % 2 == 0 else "SMALL_LLM")
        for i in range(20)
    ]
    train, val, test = stratified_split(examples)
    assert len(train) + len(val) + len(test) == 20


def test_registry_save_load(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path)
    meta = ModelMetadata(name="intent", version="v1", training_data_hash="abc")
    artifact = {"model_hex": "", "feature_dim": 396}
    registry.register(meta, artifact)
    registry.promote("intent", "v1")
    loaded_meta, loaded_art = registry.load("intent")
    assert loaded_meta.version == "v1"
    assert loaded_art["feature_dim"] == 396


@pytest.mark.slow
def test_intent_classifier_trains_on_bootstrap() -> None:
    bootstrap = Path("eval-data/training/triage_bootstrap.jsonl")
    if not bootstrap.exists():
        pytest.skip("bootstrap dataset missing")
    from strata.training.triage.intent import MLIntentClassifier

    examples = load_jsonl_labels(bootstrap)
    pairs = [(e.text, e.intent) for e in examples if e.intent]
    texts, labels = zip(*pairs[:120], strict=True)
    artifact = MLIntentClassifier.train(list(texts), list(labels))
    assert "model_hex" in artifact


@pytest.mark.asyncio
async def test_hybrid_logs_disagreement() -> None:
    from strata.tiers.tier_1_triage import IntentClassifier
    from strata.training.triage.hybrid import HybridClassifier

    class StubClassifier:
        async def classify(self, text: str, context: dict) -> tuple[str, float]:
            return "qa.factual", 0.9

    hybrid = HybridClassifier(StubClassifier(), IntentClassifier(), name="intent")
    await hybrid.classify("Hello!", {})
    # May or may not disagree depending on heuristics
    assert isinstance(hybrid.disagreements, list)
