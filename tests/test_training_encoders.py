"""Modality encoder tests."""

from __future__ import annotations

from strata.training.core.contracts import TrainingSample
from strata.training.core.encoders import CompositeEncoder, TabularEncoder, build_encoder_for_samples
from strata.training.core.encoders.tabular_encoder import TABULAR_DIM


def test_tabular_encoder_vector() -> None:
    enc = TabularEncoder()
    samples = [
        TrainingSample(
            id="1",
            modalities={"tabular": {"tier": "PLAYBOOK", "latency": 10}},
            labels={},
        ),
        TrainingSample(
            id="2",
            modalities={"tabular": {"tier": "FULL_LLM", "latency": 200}},
            labels={},
        ),
    ]
    enc.fit_vocab(samples)
    vec = enc.encode_sample(samples[0])
    assert len(vec) == TABULAR_DIM
    assert any(v != 0.0 for v in vec)


def test_composite_text_and_tabular(monkeypatch) -> None:
    class _StubText:
        modality_key = "text"
        output_dim = 4

        def encode_sample(self, sample: TrainingSample) -> list[float]:
            return [0.1, 0.2, 0.3, 0.4]

    tab = TabularEncoder(dim=8)
    tab.fit_vocab(
        [
            TrainingSample(id="1", modalities={"tabular": {"k": "v"}}, labels={}),
        ],
    )
    composite = CompositeEncoder([_StubText(), tab])
    sample = TrainingSample(
        id="x",
        modalities={"text": "hello", "tabular": {"k": "v"}},
        labels={},
    )
    vec = composite.extract(sample)
    assert len(vec) == 4 + 8
    assert composite.encoder_spec["type"] == "composite"


def test_build_encoder_for_samples_tabular_only() -> None:
    samples = [
        TrainingSample(id="1", modalities={"text": "a", "tabular": {"x": 1}}, labels={}),
    ]
    enc = build_encoder_for_samples(samples)
    assert enc.dimension > 0
