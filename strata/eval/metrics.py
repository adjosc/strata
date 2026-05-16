"""Metric calculations for the eval harness."""

from __future__ import annotations

from typing import Any

from strata.contracts import Tier


def routing_accuracy(predicted_tier: Tier, expected_tier: Tier) -> float:
    """1.0 if tiers match, else 0.0."""
    return 1.0 if predicted_tier == expected_tier else 0.0


def routing_efficiency(predicted_tier: Tier, expected_tier: Tier) -> float:
    """Signed distance from optimal tier (negative = under-routed)."""
    return float(int(predicted_tier) - int(expected_tier))


def response_correctness(response: str, expected_patterns: list[str]) -> bool:
    """True when every expected substring appears in the response."""
    if not expected_patterns:
        return True
    lowered = response.lower()
    return all(pattern.lower() in lowered for pattern in expected_patterns)


def cost_regression(actual: float, baseline: float) -> float:
    """Ratio of actual cost to baseline (1.0 = no change)."""
    if baseline <= 0:
        return actual
    return actual / baseline


def latency_regression(actual: float, baseline: float) -> float:
    """Ratio of actual latency to baseline."""
    if baseline <= 0:
        return actual
    return actual / baseline


def ece(confidences: list[float], correctness: list[float], n_bins: int = 10) -> float:
    """Expected calibration error."""
    if not confidences or len(confidences) != len(correctness):
        return 0.0
    n = len(confidences)
    bucket_size = max(1, n // n_bins)
    total = 0.0
    for start in range(0, n, bucket_size):
        chunk_conf = confidences[start : start + bucket_size]
        chunk_corr = correctness[start : start + bucket_size]
        if not chunk_conf:
            continue
        avg_conf = sum(chunk_conf) / len(chunk_conf)
        avg_acc = sum(chunk_corr) / len(chunk_corr)
        total += abs(avg_conf - avg_acc) * len(chunk_conf) / n
    return total


def mce(confidences: list[float], correctness: list[float], n_bins: int = 10) -> float:
    """Maximum calibration error across bins."""
    if not confidences:
        return 0.0
    n = len(confidences)
    bucket_size = max(1, n // n_bins)
    worst = 0.0
    for start in range(0, n, bucket_size):
        chunk_conf = confidences[start : start + bucket_size]
        chunk_corr = correctness[start : start + bucket_size]
        if not chunk_conf:
            continue
        avg_conf = sum(chunk_conf) / len(chunk_conf)
        avg_acc = sum(chunk_corr) / len(chunk_corr)
        worst = max(worst, abs(avg_conf - avg_acc))
    return worst


def brier_score(confidences: list[float], correctness: list[float]) -> float:
    """Mean squared error between confidence and binary correctness."""
    if not confidences:
        return 0.0
    return sum((c - y) ** 2 for c, y in zip(confidences, correctness, strict=True)) / len(
        confidences,
    )


def per_tier_quality(
    traces: list[dict[str, Any]],
    tier: Tier,
) -> dict[str, float]:
    """Accuracy metrics conditional on a tier being chosen."""
    subset = [trace for trace in traces if trace.get("predicted_tier") == tier.name]
    if not subset:
        return {"count": 0.0, "accuracy": 0.0, "mean_confidence": 0.0}
    correct = [float(trace.get("routing_correct", 0.0)) for trace in subset]
    confidences = [float(trace.get("confidence", 0.0)) for trace in subset]
    return {
        "count": float(len(subset)),
        "accuracy": sum(correct) / len(correct),
        "mean_confidence": sum(confidences) / len(confidences),
    }
