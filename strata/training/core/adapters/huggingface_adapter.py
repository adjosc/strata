"""HuggingFace datasets adapter."""

from __future__ import annotations

from typing import Any

from strata.training.core.adapters.csv_adapter import _apply_column_map
from strata.training.core.contracts import DataSourceSpec, TrainingSample


class HuggingFaceAdapter:
    def load(self, spec: DataSourceSpec) -> list[TrainingSample]:
        if not spec.dataset_id:
            return []
        try:
            from datasets import load_dataset
        except ImportError as exc:
            msg = "Install datasets: pip install -e '.[train]'"
            raise ImportError(msg) from exc

        dataset = load_dataset(spec.dataset_id, split=spec.split)
        samples: list[TrainingSample] = []
        for idx, row in enumerate(dataset):
            raw: dict[str, Any] = dict(row)
            if spec.filters:
                if not all(str(raw.get(k, "")) == v for k, v in spec.filters.items()):
                    continue
            sample = _apply_column_map(
                raw,
                spec.column_map,
                source_uri=f"hf://{spec.dataset_id}",
                row_id=f"hf-{idx}",
            )
            if not sample.primary_text() and spec.column_map.input:
                inp = spec.column_map.input
                if inp in raw:
                    sample.modalities["text"] = str(raw[inp])
            if sample.primary_text() or sample.labels:
                samples.append(sample)
            if spec.limit and len(samples) >= spec.limit:
                break
        return samples
