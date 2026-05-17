"""Tabular modality encoder from CSV-mapped columns."""

from __future__ import annotations

import hashlib
from typing import Any

from strata.training.core.contracts import TrainingSample

TABULAR_DIM = 16


class TabularEncoder:
    modality_key = "tabular"

    def __init__(self, dim: int = TABULAR_DIM) -> None:
        self._dim = dim
        self._vocab: dict[str, dict[str, int]] = {}

    @property
    def output_dim(self) -> int:
        return self._dim

    def fit_vocab(self, samples: list[TrainingSample]) -> None:
        for sample in samples:
            tab = sample.modalities.get("tabular")
            if not isinstance(tab, dict):
                continue
            for key, value in tab.items():
                bucket = self._vocab.setdefault(key, {})
                token = str(value)
                bucket[token] = bucket.get(token, 0) + 1

    def encode_sample(self, sample: TrainingSample) -> list[float]:
        tab = sample.modalities.get("tabular")
        if not isinstance(tab, dict) or not tab:
            return [0.0] * self._dim
        vector = [0.0] * self._dim
        for idx, (key, value) in enumerate(sorted(tab.items())):
            if idx >= self._dim:
                break
            if isinstance(value, (int, float)):
                vector[idx] = float(value)
            else:
                digest = hashlib.sha256(f"{key}:{value}".encode()).digest()
                vector[idx] = (digest[0] / 255.0) * 2.0 - 1.0
        return vector
