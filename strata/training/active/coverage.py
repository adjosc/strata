"""Coverage gap analysis between training and production traffic."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from strata.training.triage.features import FeatureExtractor


@dataclass
class CoverageGap:
    """Region underrepresented in training data."""

    cluster_id: int
    production_count: int
    training_count: int
    gap_score: float
    sample_text: str


class CoverageAnalyzer:
    """Identify feature-space regions missing from training."""

    def __init__(self) -> None:
        self._features = FeatureExtractor()

    def analyze(
        self,
        training_texts: list[str],
        production_texts: list[str],
        *,
        n_bins: int = 8,
    ) -> list[CoverageGap]:
        try:
            import numpy as np
            from sklearn.cluster import KMeans
        except ImportError:
            return []

        if not production_texts:
            return []
        prod_matrix = np.array([self._features.extract(t) for t in production_texts])
        k = min(n_bins, len(production_texts))
        kmeans = KMeans(n_clusters=k, n_init=10, random_state=42)
        prod_labels = kmeans.fit_predict(prod_matrix)
        train_labels = kmeans.predict(
            np.array([self._features.extract(t) for t in training_texts]) if training_texts else prod_matrix[:1],
        )

        gaps: list[CoverageGap] = []
        for cluster_id in range(k):
            prod_count = int((prod_labels == cluster_id).sum())
            train_count = int((train_labels == cluster_id).sum()) if training_texts else 0
            gap_score = prod_count / max(1, train_count + 1)
            if gap_score <= 1.5:
                continue
            sample_idx = int(np.where(prod_labels == cluster_id)[0][0])
            gaps.append(
                CoverageGap(
                    cluster_id=cluster_id,
                    production_count=prod_count,
                    training_count=train_count,
                    gap_score=float(gap_score),
                    sample_text=production_texts[sample_idx],
                ),
            )
        gaps.sort(key=lambda g: g.gap_score, reverse=True)
        return gaps

    def to_report(self, gaps: list[CoverageGap]) -> dict[str, Any]:
        return {
            "gaps": [g.__dict__ for g in gaps],
            "gap_count": len(gaps),
        }
