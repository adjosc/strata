"""JSONL data adapter."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from strata.training.core.contracts import ColumnMap, DataSourceSpec, TrainingSample
from strata.training.triage.data import load_jsonl_labels


class JsonlAdapter:
    def load(self, spec: DataSourceSpec) -> list[TrainingSample]:
        if not spec.path:
            return []
        path = Path(spec.path)
        if not path.exists():
            return []
        if spec.column_map != ColumnMap():
            return self._load_with_map(spec)
        examples = load_jsonl_labels(path)
        samples: list[TrainingSample] = []
        for idx, ex in enumerate(examples):
            samples.append(
                TrainingSample(
                    id=f"jsonl-{idx}",
                    modalities={"text": ex.text},
                    labels={
                        k: v
                        for k, v in {
                            "intent": ex.intent,
                            "complexity": ex.complexity,
                            "risk": ex.risk,
                            "tier": ex.tier,
                        }.items()
                        if v is not None
                    },
                    source_uri=str(path),
                ),
            )
        if spec.limit:
            return samples[: spec.limit]
        return samples

    def _load_with_map(self, spec: DataSourceSpec) -> list[TrainingSample]:
        from strata.training.core.adapters.csv_adapter import _apply_column_map

        samples: list[TrainingSample] = []
        for idx, line in enumerate(Path(spec.path).read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            row = json.loads(line)
            sample = _apply_column_map(row, spec.column_map, source_uri=str(spec.path), row_id=f"jsonl-{idx}")
            samples.append(sample)
        if spec.limit:
            return samples[: spec.limit]
        return samples
