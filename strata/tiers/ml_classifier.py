"""ML-backed triage classifiers (optional sentence-transformers dependency)."""

from __future__ import annotations

from typing import Any

from strata.tiers.tier_1_triage import INTENTS, IntentClassifier


class MLIntentClassifier:
    """Fine-tuned encoder + logistic head for intent classification."""

    def __init__(
        self,
        *,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        head_weights: dict[str, list[float]] | None = None,
        calibration: dict[str, tuple[float, float]] | None = None,
    ) -> None:
        self._model_name = model_name
        self._head_weights = head_weights
        self._calibration = calibration or {}
        self._model: Any = None
        self._fallback = IntentClassifier()

    def _load_model(self) -> None:
        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._model_name)
        except ImportError:
            self._model = None

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[str, float]:
        self._load_model()
        if self._model is None or self._head_weights is None:
            return await self._fallback.classify(text, context)

        embedding = self._model.encode(text, normalize_embeddings=True)
        best_intent = "unknown"
        best_score = -1.0
        for intent in INTENTS:
            weights = self._head_weights.get(intent)
            if not weights:
                continue
            score = float(sum(float(e) * float(w) for e, w in zip(embedding, weights, strict=False)))
            if score > best_score:
                best_score = score
                best_intent = intent

        confidence = self._calibrate(best_intent, best_score)
        return best_intent, confidence

    def _calibrate(self, intent: str, raw_score: float) -> float:
        params = self._calibration.get(intent)
        if params is None:
            raw = 1.0 / (1.0 + pow(2.718281828, -raw_score))
            return float(max(0.0, min(1.0, raw)))
        scale, bias = params
        calibrated = 1.0 / (1.0 + pow(2.718281828, -((raw_score - bias) * scale)))
        return float(max(0.0, min(1.0, calibrated)))
