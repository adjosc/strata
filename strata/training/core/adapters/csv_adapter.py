"""CSV data adapter."""

from __future__ import annotations

import csv
import uuid
from pathlib import Path
from typing import Any

from strata.training.core.contracts import ColumnMap, DataSourceSpec, TrainingSample


def _coerce_label(key: str, value: Any) -> Any:
    if value is None or value == "":
        return None
    if key == "complexity":
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    return value


def _apply_column_map(
    row: dict[str, Any],
    column_map: ColumnMap,
    *,
    source_uri: str,
    row_id: str,
) -> TrainingSample:
    modalities: dict[str, Any] = {}
    labels: dict[str, Any] = {}

    text_col = column_map.text or column_map.input
    if text_col and text_col in row:
        modalities["text"] = str(row[text_col])
    if column_map.response and column_map.response in row:
        modalities["response"] = str(row[column_map.response])

    for label_key in ("intent", "complexity", "risk", "tier"):
        col = getattr(column_map, label_key, None)
        if col and col in row:
            val = _coerce_label(label_key, row[col])
            if val is not None:
                labels[label_key] = val

    for key, col in column_map.extra_labels.items():
        if col in row:
            labels[key] = row[col]

    for key, col in column_map.extra_modalities.items():
        if col in row:
            modalities[key] = row[col]

    if column_map.tabular:
        tabular: dict[str, Any] = {}
        for key, col in column_map.tabular.items():
            if col in row:
                tabular[key] = row[col]
        if tabular:
            modalities["tabular"] = tabular

    if column_map.image_path and column_map.image_path in row:
        modalities["image_path"] = str(row[column_map.image_path])

    return TrainingSample(
        id=row_id,
        modalities=modalities,
        labels=labels,
        metadata=dict(row),
        source_uri=source_uri,
    )


class CsvAdapter:
    def load(self, spec: DataSourceSpec) -> list[TrainingSample]:
        if not spec.path:
            return []
        path = Path(spec.path)
        if not path.exists():
            return []
        samples: list[TrainingSample] = []
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for idx, row in enumerate(reader):
                sample = _apply_column_map(
                    dict(row),
                    spec.column_map,
                    source_uri=str(path),
                    row_id=f"csv-{idx}",
                )
                if sample.primary_text() or sample.labels:
                    samples.append(sample)
                if spec.limit and len(samples) >= spec.limit:
                    break
        return samples
