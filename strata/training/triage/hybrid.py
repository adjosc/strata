"""Hybrid classifier that runs heuristic + ML and logs disagreements."""

from __future__ import annotations

from typing import Any

from strata.observability import get_logger
from strata.tiers.tier_1_triage import Classifier

logger = get_logger(__name__)


class HybridClassifier:
    """Runs two classifiers and returns ML output while logging disagreements."""

    def __init__(self, primary: Classifier, secondary: Classifier, *, name: str = "hybrid") -> None:
        self._primary = primary
        self._secondary = secondary
        self._name = name
        self.disagreements: list[dict[str, Any]] = []

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[Any, float]:
        primary_label, primary_conf = await self._primary.classify(text, context)
        secondary_label, secondary_conf = await self._secondary.classify(text, context)
        if primary_label != secondary_label:
            entry = {
                "classifier": self._name,
                "text_preview": text[:80],
                "heuristic": (secondary_label, secondary_conf),
                "ml": (primary_label, primary_conf),
            }
            self.disagreements.append(entry)
            logger.info("triage_disagreement", **entry)
        return primary_label, primary_conf
