"""Tests for eval harness and metrics."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from strata.contracts import Tier
from strata.eval.datasets import (
    EvalDataset,
    EvalExample,
    EvalExpected,
    filter_by_tags,
    load_dataset,
)
from strata.eval.fixtures import DeterministicMockLLM, SeededMockLLM
from strata.eval.harness import EvalHarness
from strata.eval.metrics import ece, response_correctness, routing_accuracy, routing_efficiency
from strata.eval.regression import RegressionDetector
from strata.factory import build_orchestrator


def test_routing_accuracy() -> None:
    assert routing_accuracy(Tier.PLAYBOOK, Tier.PLAYBOOK) == 1.0
    assert routing_accuracy(Tier.SMALL_LLM, Tier.FULL_LLM) == 0.0


def test_routing_efficiency_sign() -> None:
    assert routing_efficiency(Tier.SMALL_LLM, Tier.FULL_LLM) < 0
    assert routing_efficiency(Tier.REASONING, Tier.PLAYBOOK) > 0


def test_response_correctness() -> None:
    assert response_correctness("Paris is the capital", ["Paris"])
    assert not response_correctness("London", ["Paris"])


def test_ece_perfect_calibration() -> None:
    confidences = [0.1, 0.3, 0.5, 0.7, 0.9] * 4
    correctness = [0.1, 0.3, 0.5, 0.7, 0.9] * 4
    assert ece(confidences, correctness, n_bins=5) < 0.05


def test_ece_miscalibrated() -> None:
    confidences = [0.9] * 20
    correctness = [0.1] * 20
    assert ece(confidences, correctness) > 0.5


def test_regression_detector_flags_accuracy_drop() -> None:
    detector = RegressionDetector(accuracy_pp=0.02)
    report = detector.compare(
        {"routing_accuracy": 0.80, "ece": 0.03, "mean_cost_ratio": 1.0, "mean_latency_ratio": 1.0},
        {"routing_accuracy": 0.90, "ece": 0.02, "mean_cost_ratio": 1.0, "mean_latency_ratio": 1.0},
    )
    assert not report.passed
    assert any(r.metric == "routing_accuracy" for r in report.regressions)


def test_filter_by_tags() -> None:
    dataset = EvalDataset(
        name="t",
        examples=[
            EvalExample(id="1", input="a", expected=EvalExpected(), tags=["routing"]),
            EvalExample(id="2", input="b", expected=EvalExpected(), tags=["safety"]),
        ],
    )
    filtered = filter_by_tags(dataset, ["routing"])
    assert len(filtered.examples) == 1


def test_load_dataset_from_dir(tmp_path: Path) -> None:
    path = tmp_path / "sample.jsonl"
    path.write_text(
        json.dumps(
            {
                "id": "x",
                "input": "hello",
                "expected": {"tier": "PLAYBOOK"},
                "tags": ["routing"],
            },
        )
        + "\n",
        encoding="utf-8",
    )
    dataset = load_dataset(tmp_path)
    assert len(dataset.examples) == 1


@pytest.mark.asyncio
async def test_eval_harness_filtered_run(tmp_path: Path) -> None:
    golden = tmp_path / "golden.jsonl"
    golden.write_text(
        json.dumps(
            {
                "id": "greet-1",
                "input": "Hello!",
                "expected": {"tier": "PLAYBOOK", "response_contains": ["Hello"]},
                "tags": ["routing", "greeting"],
            },
        )
        + "\n",
        encoding="utf-8",
    )
    orchestrator = build_orchestrator(client=DeterministicMockLLM())
    harness = EvalHarness(orchestrator, str(tmp_path))
    report = await harness.run_filtered(["greeting"])
    assert report.example_count == 1


@pytest.mark.asyncio
async def test_baseline_comparison_zero_regression() -> None:
    if not Path("eval-data/golden").exists():
        pytest.skip("golden dataset not generated")
    orchestrator = build_orchestrator(client=DeterministicMockLLM())
    harness = EvalHarness(orchestrator, "eval-data/golden")
    report = await harness.run()
    regression = harness.compare(report, report)
    assert regression.passed


def test_deterministic_mock_llm() -> None:
    client = DeterministicMockLLM({"hello": "Hi <confidence>0.9</confidence>"})
    import asyncio

    msg = asyncio.run(client.create(messages=[{"role": "user", "content": "hello"}]))
    assert "Hi" in msg.content[0].text


def test_seeded_mock_llm_reproducible() -> None:
    import asyncio

    client = SeededMockLLM()
    a = asyncio.run(client.create(messages=[{"role": "user", "content": "test input"}]))
    b = asyncio.run(client.create(messages=[{"role": "user", "content": "test input"}]))
    assert a.content[0].text == b.content[0].text
