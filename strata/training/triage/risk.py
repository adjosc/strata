"""Risk classifier training and inference."""

from __future__ import annotations

from typing import Any

from strata.tiers.tier_1_triage import RiskClassifier, RiskLevel
from strata.training.triage.features import FeatureExtractor

RISK_LEVELS: tuple[RiskLevel, ...] = ("low", "medium", "high", "irreversible")


class MLRiskClassifier:
    """4-class risk classifier with class weights."""

    def __init__(
        self,
        *,
        feature_extractor: FeatureExtractor | None = None,
        artifact: dict[str, Any] | None = None,
    ) -> None:
        self._features = feature_extractor or FeatureExtractor()
        self._artifact = artifact
        self._model: Any = None
        self._fallback = RiskClassifier()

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

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[RiskLevel, float]:
        if not self._ensure_model():
            return await self._fallback.classify(text, context)
        vector = [self._features.extract(text)]
        proba = self._model.predict_proba(vector)[0]
        classes = list(self._model.classes_)
        best_idx = int(proba.argmax())
        return str(classes[best_idx]), float(proba[best_idx])  # type: ignore[return-value]

    @staticmethod
    def train(texts: list[str], labels: list[str], *, feature_extractor: FeatureExtractor | None = None) -> dict[str, Any]:
        from sklearn.linear_model import LogisticRegression

        from strata.training.serialize import dumps_model

        features = feature_extractor or FeatureExtractor()
        matrix = [features.extract(text) for text in texts]
        model = LogisticRegression(max_iter=2000, class_weight="balanced")
        model.fit(matrix, labels)
        return {"model_hex": dumps_model(model), "feature_dim": features.dimension}
