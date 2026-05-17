"""Data adapter tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from strata.training.core.adapters import infer_adapter, load_from_spec
from strata.training.core.contracts import ColumnMap, DataSourceSpec


FIXTURES = Path(__file__).parent / "fixtures"
BOOTSTRAP = Path("eval-data/training/triage_bootstrap.jsonl")


def test_infer_jsonl_and_csv() -> None:
    assert infer_adapter("data.jsonl").type == "jsonl"
    assert infer_adapter("data.csv").type == "csv"
    assert infer_adapter("hf://org/ds").type == "huggingface"
    assert infer_adapter("hf://org/ds").dataset_id == "org/ds"


def test_csv_adapter(tmp_path: Path) -> None:
    src = FIXTURES / "triage_sample.csv"
    spec = DataSourceSpec(
        type="csv",
        path=str(src),
        column_map=ColumnMap(text="text", intent="intent", complexity="complexity", risk="risk"),
    )
    samples = load_from_spec(spec)
    assert len(samples) == 8
    assert samples[0].modalities["text"]
    assert samples[0].labels.get("intent") == "qa.factual"


def test_jsonl_adapter() -> None:
    if not BOOTSTRAP.exists():
        pytest.skip("bootstrap jsonl missing")
    spec = DataSourceSpec(type="jsonl", path=str(BOOTSTRAP), limit=5)
    samples = load_from_spec(spec)
    assert len(samples) == 5
    assert all(s.primary_text() for s in samples)
    assert any(s.labels.get("intent") for s in samples)


def test_file_bundle_adapter(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "note.txt").write_text("hello world", encoding="utf-8")
    (bundle / "readme.md").write_text("# Title", encoding="utf-8")
    spec = DataSourceSpec(type="file_bundle", path=str(bundle), limit=10)
    samples = load_from_spec(spec)
    assert len(samples) >= 2
    assert any("hello" in s.primary_text().lower() for s in samples)


def test_huggingface_adapter_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    from types import SimpleNamespace

    def _fake_load_dataset(dataset_id: str, split: str = "train"):
        return [
            {"question": "What is 2+2?", "label": "math"},
            {"question": "Hi", "label": "greet"},
        ]

    monkeypatch.setitem(sys.modules, "datasets", SimpleNamespace(load_dataset=_fake_load_dataset))
    from strata.training.core.adapters.huggingface_adapter import HuggingFaceAdapter

    spec = DataSourceSpec(
        type="huggingface",
        dataset_id="fake/ds",
        column_map=ColumnMap(text="question", intent="label"),
        limit=10,
    )
    samples = HuggingFaceAdapter().load(spec)
    assert len(samples) == 2
    assert samples[0].labels["intent"] == "math"


def test_merge_dedupe() -> None:
    from strata.training.core.contracts import TrainingSample
    from strata.training.core.samples import merge_samples

    a = TrainingSample(id="1", modalities={"text": "same"}, labels={"intent": "x"})
    b = TrainingSample(id="2", modalities={"text": "same"}, labels={"intent": "x"})
    c = TrainingSample(id="3", modalities={"text": "other"}, labels={"intent": "y"})
    merged = merge_samples([[a, b], [c]], dedupe=True)
    assert len(merged) == 2
