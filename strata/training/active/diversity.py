"""Diversity sampling via embedding clustering."""

from __future__ import annotations

from strata.training.active.uncertainty import Candidate
from strata.training.triage.features import FeatureExtractor


class DiversitySampler:
    """K-means cluster sampling for diverse labeling queue."""

    def __init__(self, *, n_clusters: int = 10) -> None:
        self.n_clusters = n_clusters
        self._features = FeatureExtractor()

    def sample(self, candidates: list[Candidate], n: int) -> list[Candidate]:
        if len(candidates) <= n:
            return candidates
        try:
            import numpy as np
            from sklearn.cluster import KMeans
        except ImportError:
            return candidates[:n]

        matrix = np.array([self._features.extract(c.text) for c in candidates])
        k = min(self.n_clusters, len(candidates))
        labels = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(matrix)
        selected: list[Candidate] = []
        per_cluster = max(1, n // k)
        for cluster_id in range(k):
            cluster_items = [c for c, label in zip(candidates, labels, strict=True) if label == cluster_id]
            cluster_items.sort(key=lambda c: c.score, reverse=True)
            selected.extend(cluster_items[:per_cluster])
        return selected[:n]
