"""Build triage router from configuration."""

from __future__ import annotations

from strata.config import StrataConfig
from strata.tiers.tier_1_triage import (
    ComplexityEstimator,
    IntentClassifier,
    RiskClassifier,
    TriageRouter,
)
from strata.training.triage.complexity import MLComplexityEstimator
from strata.training.core.encoders.loader import build_features_from_artifact
from strata.training.triage.features import FeatureExtractor
from strata.training.triage.hybrid import HybridClassifier
from strata.training.triage.intent import MLIntentClassifier
from strata.training.triage.registry import ModelRegistry
from strata.training.triage.risk import MLRiskClassifier


def build_triage_router(config: StrataConfig) -> TriageRouter:
    """Construct triage router with heuristic, ML, or hybrid backends."""
    backend = config.triage_classifier_backend
    model_dir = config.triage_model_dir
    registry = ModelRegistry(model_dir)
    features = FeatureExtractor(model_name=config.triage_embed_model)

    heuristic_intent = IntentClassifier()
    heuristic_complexity = ComplexityEstimator()
    heuristic_risk = RiskClassifier()

    if backend == "heuristic":
        return TriageRouter(
            intent_classifier=heuristic_intent,
            complexity_estimator=heuristic_complexity,
            risk_classifier=heuristic_risk,
        )

    intent_clf: IntentClassifier | MLIntentClassifier | HybridClassifier = heuristic_intent
    complexity_clf: ComplexityEstimator | MLComplexityEstimator | HybridClassifier = heuristic_complexity
    risk_clf: RiskClassifier | MLRiskClassifier | HybridClassifier = heuristic_risk

    try:
        _, intent_art = registry.load("intent")
        intent_features = build_features_from_artifact(intent_art, default_embed_model=config.triage_embed_model)
        ml_intent = MLIntentClassifier(feature_extractor=intent_features, artifact=intent_art)  # type: ignore[arg-type]
        intent_clf = ml_intent
    except FileNotFoundError:
        pass

    try:
        _, complexity_art = registry.load("complexity")
        complexity_features = build_features_from_artifact(
            complexity_art,
            default_embed_model=config.triage_embed_model,
        )
        ml_complexity = MLComplexityEstimator(feature_extractor=complexity_features, artifact=complexity_art)  # type: ignore[arg-type]
        complexity_clf = ml_complexity
    except FileNotFoundError:
        pass

    try:
        _, risk_art = registry.load("risk")
        risk_features = build_features_from_artifact(risk_art, default_embed_model=config.triage_embed_model)
        ml_risk = MLRiskClassifier(feature_extractor=risk_features, artifact=risk_art)  # type: ignore[arg-type]
        risk_clf = ml_risk
    except FileNotFoundError:
        pass

    if backend == "hybrid":
        if isinstance(intent_clf, MLIntentClassifier):
            intent_clf = HybridClassifier(intent_clf, heuristic_intent, name="intent")
        if isinstance(complexity_clf, MLComplexityEstimator):
            complexity_clf = HybridClassifier(complexity_clf, heuristic_complexity, name="complexity")
        if isinstance(risk_clf, MLRiskClassifier):
            risk_clf = HybridClassifier(risk_clf, heuristic_risk, name="risk")

    return TriageRouter(
        intent_classifier=intent_clf,
        complexity_estimator=complexity_clf,
        risk_classifier=risk_clf,
    )
