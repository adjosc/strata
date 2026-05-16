"""Anomaly detection on cost and latency time series."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

Method = Literal["zscore", "ewma", "isolation_forest"]


@dataclass
class Anomaly:
    """Detected anomaly point."""

    metric: str
    value: float
    score: float
    severity: Literal["low", "medium", "high"]
    method: Method


class AnomalyDetector:
    """Detect anomalies in metric time series."""

    def __init__(
        self,
        *,
        method: Method = "ewma",
        sensitivity: float = 3.0,
        min_data_points: int = 10,
    ) -> None:
        self.method = method
        self.sensitivity = sensitivity
        self.min_data_points = min_data_points
        self._ewma: float | None = None
        self._ewvar: float = 0.0

    def detect(self, metric: str, series: list[float]) -> list[Anomaly]:
        if len(series) < self.min_data_points:
            return []
        if self.method == "zscore":
            return self._zscore(metric, series)
        if self.method == "ewma":
            return self._ewma_detect(metric, series)
        return self._isolation_forest(metric, series)

    def _zscore(self, metric: str, series: list[float]) -> list[Anomaly]:
        mean = sum(series) / len(series)
        variance = sum((x - mean) ** 2 for x in series) / len(series)
        std = math.sqrt(variance) or 1e-6
        anomalies: list[Anomaly] = []
        for value in series:
            z = abs(value - mean) / std
            if z > self.sensitivity:
                anomalies.append(
                    Anomaly(
                        metric=metric,
                        value=value,
                        score=z,
                        severity="high" if z > self.sensitivity * 1.5 else "medium",
                        method="zscore",
                    ),
                )
        return anomalies

    def _ewma_detect(self, metric: str, series: list[float]) -> list[Anomaly]:
        alpha = 0.2
        anomalies: list[Anomaly] = []
        ewma = series[0]
        ewvar = 0.0
        for value in series:
            residual = value - ewma
            ewvar = alpha * (residual**2) + (1 - alpha) * ewvar
            std = math.sqrt(ewvar) or 1e-6
            z = abs(residual) / std
            if z > self.sensitivity:
                anomalies.append(
                    Anomaly(
                        metric=metric,
                        value=value,
                        score=z,
                        severity="high" if z > self.sensitivity * 1.5 else "medium",
                        method="ewma",
                    ),
                )
            ewma = alpha * value + (1 - alpha) * ewma
        return anomalies

    def _isolation_forest(self, metric: str, series: list[float]) -> list[Anomaly]:
        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest
        except ImportError:
            return self._zscore(metric, series)
        model = IsolationForest(contamination=0.05, random_state=42)
        values = np.array(series).reshape(-1, 1)
        preds = model.fit_predict(values)
        anomalies: list[Anomaly] = []
        for value, pred in zip(series, preds, strict=True):
            if pred == -1:
                anomalies.append(
                    Anomaly(
                        metric=metric,
                        value=value,
                        score=1.0,
                        severity="medium",
                        method="isolation_forest",
                    ),
                )
        return anomalies
