"""Statistical tests for drift detection."""

from __future__ import annotations

import math
from collections.abc import Sequence


def _histogram(values: Sequence[float], n_bins: int = 10) -> list[float]:
    if not values:
        return [0.0] * n_bins
    lo = min(values)
    hi = max(values)
    if lo == hi:
        hist = [0.0] * n_bins
        hist[0] = 1.0
        return hist
    counts = [0.0] * n_bins
    width = (hi - lo) / n_bins
    for value in values:
        index = min(n_bins - 1, int((value - lo) / width))
        counts[index] += 1.0
    total = sum(counts) or 1.0
    return [count / total for count in counts]


def kolmogorov_smirnov(reference: Sequence[float], current: Sequence[float]) -> tuple[float, float]:
    """Two-sample KS statistic and approximate p-value."""
    if not reference or not current:
        return 0.0, 1.0
    ref = sorted(reference)
    cur = sorted(current)
    n = len(ref)
    m = len(cur)
    cdf_r = 0
    cdf_c = 0
    i = 0
    j = 0
    d_max = 0.0
    while i < n and j < m:
        if ref[i] <= cur[j]:
            i += 1
            cdf_r += 1
        else:
            j += 1
            cdf_c += 1
        d = abs(cdf_r / n - cdf_c / m)
        d_max = max(d_max, d)
    d_max = max(d_max, abs(1.0 - cdf_c / m), abs(1.0 - cdf_r / n))
    en = math.sqrt(n * m / (n + m))
    p_value = math.exp(-2 * (en * d_max) ** 2) if en > 0 else 1.0
    return d_max, min(1.0, max(0.0, p_value))


def population_stability_index(
    reference: Sequence[float],
    current: Sequence[float],
    *,
    n_bins: int = 10,
    epsilon: float = 1e-6,
) -> float:
    """PSI between two numeric distributions."""
    ref_hist = _histogram(reference, n_bins)
    cur_hist = _histogram(current, n_bins)
    psi = 0.0
    for expected, actual in zip(ref_hist, cur_hist, strict=True):
        expected = max(expected, epsilon)
        actual = max(actual, epsilon)
        psi += (actual - expected) * math.log(actual / expected)
    return psi


def kl_divergence(p: Sequence[float], q: Sequence[float], *, epsilon: float = 1e-9) -> float:
    """KL(P || Q) for discrete distributions."""
    if len(p) != len(q):
        raise ValueError("distributions must have same length")
    total = 0.0
    for pi, qi in zip(p, q, strict=True):
        pi = max(float(pi), epsilon)
        qi = max(float(qi), epsilon)
        total += pi * math.log(pi / qi)
    return total


def jensen_shannon_divergence(p: Sequence[float], q: Sequence[float]) -> float:
    """Jensen-Shannon divergence."""
    if len(p) != len(q):
        raise ValueError("distributions must have same length")
    m = [(float(a) + float(b)) / 2.0 for a, b in zip(p, q, strict=True)]
    return 0.5 * kl_divergence(p, m) + 0.5 * kl_divergence(q, m)


def chi_square_independence(contingency_table: list[list[float]]) -> tuple[float, float]:
    """Chi-square test of independence on a contingency table."""
    if not contingency_table or not contingency_table[0]:
        return 0.0, 1.0
    rows = len(contingency_table)
    cols = len(contingency_table[0])
    row_sums = [sum(row) for row in contingency_table]
    col_sums = [sum(contingency_table[r][c] for r in range(rows)) for c in range(cols)]
    total = sum(row_sums) or 1.0
    statistic = 0.0
    for r in range(rows):
        for c in range(cols):
            expected = (row_sums[r] * col_sums[c]) / total
            observed = contingency_table[r][c]
            if expected > 0:
                statistic += (observed - expected) ** 2 / expected
    df = max(1, (rows - 1) * (cols - 1))
    # Wilson-Hilferty approximation for p-value
    z = ((statistic / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
    p_value = 1.0 - 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return statistic, min(1.0, max(0.0, 1 - p_value))
