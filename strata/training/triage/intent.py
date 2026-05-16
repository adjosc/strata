"""Intent classifier training and inference."""

from __future__ import annotations

from typing import Any

from strata.tiers.tier_1_triage import INTENTS, IntentClassifier
from strata.training.triage.features import FeatureExtractor


class MLIntentClassifier:
    """Logistic regression head on feature vectors."""

    def __init__(
        self,
        *,
        feature_extractor: FeatureExtractor | None = None,
        artifact: dict[str, Any] | None = None,
    ) -> None:
        self._features = feature_extractor or FeatureExtractor()
        self._artifact = artifact
        self._model: Any = None
        self._fallback = IntentClassifier()
        self._calibrator: Any = None

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if self._artifact is None:
            return False
        try:
            from strata.training.serialize import loads_model

            self._model = loads_model(self._artifact["model_hex"])
            cal_hex = self._artifact.get("calibrator_hex")
            if cal_hex:
                self._calibrator = loads_model(cal_hex)
            return True
        except ImportError:
            return False

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[str, float]:
        if not self._ensure_model():
            return await self._fallback.classify(text, context)
        vector = [self._features.extract(text)]
        proba = self._model.predict_proba(vector)[0]
        classes = list(self._model.classes_)
        best_idx = int(proba.argmax())
        intent = str(classes[best_idx])
        confidence = float(proba[best_idx])
        if self._calibrator is not None:
            import numpy as np

            calibrated = self._calibrator.predict_proba(
                np.array([[confidence]]),
            )[0]
            confidence = float(calibrated[-1]) if len(calibrated) else confidence
        return intent, max(0.0, min(1.0, confidence))

    @staticmethod
    def train(
        texts: list[str],
        labels: list[str],
        *,
        feature_extractor: FeatureExtractor | None = None,
    ) -> dict[str, Any]:
        """Train classifier and return serializable artifact."""
        from sklearn.linear_model import LogisticRegression

        from strata.training.serialize import dumps_model

        features = feature_extractor or FeatureExtractor()
        matrix = [features.extract(text) for text in texts]
        model = LogisticRegression(max_iter=2000, class_weight="balanced")
        model.fit(matrix, labels)
        artifact = {
            "model_hex": dumps_model(model),
            "classes": list(INTENTS),
            "feature_dim": features.dimension,
        }
        return artifact
