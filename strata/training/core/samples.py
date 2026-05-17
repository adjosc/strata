"""Sample utilities: merge, dedupe, convert to legacy LabeledExample."""

from __future__ import annotations

import hashlib
from typing import Any

from strata.training.core.contracts import TrainingSample
from strata.training.triage.data import LabeledExample


def merge_samples(
    batches: list[list[TrainingSample]],
    *,
    dedupe: bool = True,
) -> list[TrainingSample]:
    merged: list[TrainingSample] = []
    seen: set[str] = set()
    for batch in batches:
        for sample in batch:
            if dedupe:
                key = _sample_key(sample)
                if key in seen:
                    continue
                seen.add(key)
            merged.append(sample)
    return merged


def _sample_key(sample: TrainingSample) -> str:
    text = sample.primary_text()
    labels = sorted((k, str(v)) for k, v in sample.labels.items())
    digest = hashlib.sha256(f"{text}|{labels}".encode()).hexdigest()
    return digest


def to_labeled_examples(samples: list[TrainingSample]) -> list[LabeledExample]:
    rows: list[LabeledExample] = []
    for sample in samples:
        text = sample.primary_text()
        rows.append(
            LabeledExample(
                text=text,
                intent=sample.labels.get("intent"),
                complexity=sample.labels.get("complexity"),
                risk=sample.labels.get("risk"),
                tier=sample.labels.get("tier"),
            ),
        )
    return rows


def label_coverage(samples: list[TrainingSample]) -> dict[str, float]:
    if not samples:
        return {}
    keys = set()
    for s in samples:
        keys.update(s.labels.keys())
    coverage: dict[str, float] = {}
    total = len(samples)
    for key in keys:
        count = sum(1 for s in samples if s.labels.get(key) is not None)
        coverage[key] = count / total
    return coverage


def detect_modalities(samples: list[TrainingSample]) -> list[str]:
    found: set[str] = set()
    for sample in samples:
        found.update(sample.modalities.keys())
    return sorted(found)
