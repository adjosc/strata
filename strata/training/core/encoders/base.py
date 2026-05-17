"""Modality encoder protocol and composite fusion."""

from __future__ import annotations

from typing import Any, Protocol

from strata.training.core.contracts import TrainingSample


class ModalityEncoder(Protocol):
    modality_key: str
    output_dim: int

    def encode_sample(self, sample: TrainingSample) -> list[float]: ...


class CompositeEncoder:
    """Concatenate vectors from multiple modality encoders."""

    def __init__(self, encoders: list[ModalityEncoder]) -> None:
        self._encoders = encoders
        self._dims = [e.output_dim for e in encoders]
        self.encoder_spec = {
            "type": "composite",
            "encoders": [
                {"key": e.modality_key, "dim": e.output_dim, "class": type(e).__name__}
                for e in encoders
            ],
        }

    @property
    def dimension(self) -> int:
        return sum(self._dims)

    def extract(self, sample: TrainingSample) -> list[float]:
        parts: list[float] = []
        for encoder in self._encoders:
            parts.extend(encoder.encode_sample(sample))
        return parts

    def extract_text(self, text: str) -> list[float]:
        sample = TrainingSample(id="inline", modalities={"text": text})
        return self.extract(sample)
