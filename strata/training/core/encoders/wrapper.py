"""Wrap CompositeEncoder as FeatureExtractor-compatible interface."""

from __future__ import annotations

from strata.training.core.encoders.base import CompositeEncoder
from strata.training.core.contracts import TrainingSample


class EncoderFeatureAdapter:
    """Adapter so triage sklearn trainers can use CompositeEncoder."""

    def __init__(self, composite: CompositeEncoder) -> None:
        self._composite = composite
        self.encoder_spec = composite.encoder_spec

    @property
    def dimension(self) -> int:
        return self._composite.dimension

    def extract(self, text: str) -> list[float]:
        return self._composite.extract_text(text)

    def extract_sample(self, sample: TrainingSample) -> list[float]:
        return self._composite.extract(sample)
