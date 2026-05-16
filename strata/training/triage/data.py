"""Training data loading for triage classifiers."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

from strata.contracts import Tier
from strata.reflection import RouterFeedbackStore


@dataclass
class LabeledExample:
    """Single labeled training row."""

    text: str
    intent: str | None = None
    complexity: int | None = None
    risk: str | None = None
    tier: str | None = None


def load_jsonl_labels(path: str | Path) -> list[LabeledExample]:
    """Load labeled examples from eval or bootstrap JSONL."""
    examples: list[LabeledExample] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        expected = raw.get("expected", raw.get("labels", {}))
        if not isinstance(expected, dict):
            expected = {}
        examples.append(
            LabeledExample(
                text=str(raw.get("input", raw.get("text", ""))),
                intent=expected.get("intent"),
                complexity=expected.get("complexity"),
                risk=expected.get("risk"),
                tier=expected.get("tier"),
            ),
        )
    return examples


def load_feedback_as_labels(path: str) -> list[LabeledExample]:
    """Derive proxy labels from router feedback log."""
    store = RouterFeedbackStore(path)
    examples: list[LabeledExample] = []
    for entry in store.read_all():
        label_tier = (
            entry.actual_terminal_tier.name
            if entry.outcome == "success"
            else "unknown"
        )
        examples.append(
            LabeledExample(text=entry.request_content, tier=label_tier),
        )
    return examples


def stratified_split(
    examples: list[LabeledExample],
    *,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> tuple[list[LabeledExample], list[LabeledExample], list[LabeledExample]]:
    """Stratified train/val/test split by tier label."""
    rng = random.Random(seed)
    by_label: dict[str, list[LabeledExample]] = {}
    for example in examples:
        key = example.tier or example.intent or "unknown"
        by_label.setdefault(key, []).append(example)

    train: list[LabeledExample] = []
    val: list[LabeledExample] = []
    test: list[LabeledExample] = []
    for bucket in by_label.values():
        rng.shuffle(bucket)
        n = len(bucket)
        train_end = max(1, int(n * train_ratio)) if n > 2 else max(0, n - 1)
        val_end = train_end + max(0, int(n * val_ratio))
        train.extend(bucket[:train_end])
        val.extend(bucket[train_end:val_end])
        test.extend(bucket[val_end:])
    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)
    return train, val, test


def tier_to_int(tier_name: str | None) -> int:
    """Map tier name to ordinal for regression."""
    if tier_name is None:
        return 2
    try:
        return int(Tier[tier_name.upper()])
    except KeyError:
        return 2
