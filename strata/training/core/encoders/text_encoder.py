"""Text modality encoder."""

from __future__ import annotations

from strata.training.core.contracts import TrainingSample
from strata.training.triage.features import FeatureExtractor


class TextEncoder:
    modality_key = "text"

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self._features = FeatureExtractor(model_name=model_name)

    @property
    def output_dim(self) -> int:
        return self._features.dimension

    def encode_sample(self, sample: TrainingSample) -> list[float]:
        text = sample.primary_text()
        return self._features.extract(text)
