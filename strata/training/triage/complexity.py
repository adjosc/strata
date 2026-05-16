"""Complexity estimator training and inference."""

from __future__ import annotations

from typing import Any

from strata.tiers.tier_1_triage import ComplexityEstimator
from strata.training.triage.features import FeatureExtractor


class MLComplexityEstimator:
    """Multi-class complexity classifier (1-5)."""

    def __init__(
        self,
        *,
        feature_extractor: FeatureExtractor | None = None,
        artifact: dict[str, Any] | None = None,
    ) -> None:
        self._features = feature_extractor or FeatureExtractor()
        self._artifact = artifact
        self._model: Any = None
        self._fallback = ComplexityEstimator()

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if self._artifact is None:
            return False
        try:
            from strata.training.serialize import loads_model

            self._model = loads_model(self._artifact["model_hex"])
            return True
        except ImportError:
            return False

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[int, float]:
        if not self._ensure_model():
            return await self._fallback.classify(text, context)
        vector = [self._features.extract(text)]
        proba = self._model.predict_proba(vector)[0]
        classes = [int(c) for c in self._model.classes_]
        best_idx = int(proba.argmax())
        return classes[best_idx], float(proba[best_idx])

    @staticmethod
    def train(texts: list[str], labels: list[int], *, feature_extractor: FeatureExtractor | None = None) -> dict[str, Any]:
        from sklearn.linear_model import LogisticRegression

        from strata.training.serialize import dumps_model

        features = feature_extractor or FeatureExtractor()
        matrix = [features.extract(text) for text in texts]
        model = LogisticRegression(max_iter=2000, class_weight="balanced")
        model.fit(matrix, [str(label) for label in labels])
        model.classes_ = [int(c) for c in model.classes_]
        return {"model_hex": dumps_model(model), "feature_dim": features.dimension}
