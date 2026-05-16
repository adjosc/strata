"""Tests for active learning pipeline."""

from __future__ import annotations

from pathlib import Path

import pytest

from strata.training.active.coverage import CoverageAnalyzer
from strata.training.active.diversity import DiversitySampler
from strata.training.active.queue import LabelingQueue
from strata.training.active.uncertainty import Candidate, UncertaintySampler


def test_uncertainty_sampling_orders_by_score() -> None:
    traces = [
        {"trace_id": "a", "input": "low", "router_confidence": 0.95},
        {"trace_id": "b", "input": "high", "router_confidence": 0.2, "escalated": True},
    ]
    sampler = UncertaintySampler()
    result = sampler.sample(traces, n=1)
    assert result[0].trace_id == "b"


def test_diversity_sampling_spreads(tmp_path: Path) -> None:
    pytest.importorskip("sklearn")
    candidates = [
        Candidate(trace_id=f"c{i}", text=f"topic {i % 3} question {i}", router_confidence=0.5, predicted_tier="SMALL_LLM")
        for i in range(12)
    ]
    selected = DiversitySampler(n_clusters=3).sample(candidates, n=6)
    assert len(selected) == 6


def test_coverage_analyzer_finds_gap() -> None:
    pytest.importorskip("sklearn")
    training = ["hello greeting"] * 5
    production = ["analyze dataset metrics report"] * 20 + ["hello"] * 2
    gaps = CoverageAnalyzer().analyze(training, production, n_bins=3)
    assert gaps


def test_labeling_queue_persists(tmp_path: Path) -> None:
    queue_path = tmp_path / "queue.jsonl"
    queue = LabelingQueue(str(queue_path))
    queue.enqueue(
        [
            Candidate(
                trace_id="t1",
                text="label me",
                router_confidence=0.3,
                predicted_tier="SMALL_LLM",
            ),
        ],
    )
    assert len(queue.pending()) == 1
    queue.label_next({"intent": "qa.factual", "complexity": 1, "risk": "low"})
    assert queue.pending() == []
    out = tmp_path / "export.jsonl"
    assert queue.export(str(out)) == 1


@pytest.mark.asyncio
async def test_synthetic_quality_filter_rejects_mismatch() -> None:
    from strata.training.active.synthetic import SyntheticGenerator

    generator = SyntheticGenerator()
    examples = [
        {
            "input": "Hello!",
            "expected": {"intent": "analyze.data"},
            "synthetic": True,
        },
    ]
    filtered = await generator.quality_filter(examples, None)
    assert not filtered
