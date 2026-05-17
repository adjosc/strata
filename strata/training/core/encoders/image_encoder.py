"""Image path modality encoder (stub metadata features)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from strata.training.core.contracts import TrainingSample

IMAGE_DIM = 8


class ImageEncoder:
    modality_key = "image_path"

    def __init__(self, dim: int = IMAGE_DIM) -> None:
        self._dim = dim

    @property
    def output_dim(self) -> int:
        return self._dim

    def encode_sample(self, sample: TrainingSample) -> list[float]:
        path_str = sample.modalities.get("image_path")
        if not path_str:
            return [0.0] * self._dim
        path = Path(str(path_str))
        vector = [0.0] * self._dim
        if path.exists():
            stat = path.stat()
            vector[0] = min(stat.st_size / 1_000_000.0, 1.0)
            vector[1] = 1.0
        digest = hashlib.sha256(str(path_str).encode()).digest()
        for i in range(2, self._dim):
            vector[i] = (digest[i - 2] / 255.0) * 2.0 - 1.0
        return vector
