"""Dataset loading and management for the eval harness."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from strata.contracts import Tier


class EvalExpected(BaseModel):
    """Expected outcomes for a single eval example."""

    intent: str | None = None
    complexity: int | None = None
    risk: str | None = None
    tier: str | None = None
    response_contains: list[str] = Field(default_factory=list)
    max_cost_dollars: float | None = None
    max_latency_ms: float | None = None


class EvalExample(BaseModel):
    """One line from a golden eval JSONL file."""

    id: str
    input: str
    user_id: str = "test-user"
    session_id: str | None = None
    tenant_id: str | None = None
    expected: EvalExpected
    tags: list[str] = Field(default_factory=list)


class EvalDataset(BaseModel):
    """Collection of eval examples."""

    name: str
    examples: list[EvalExample]


def tier_from_name(name: str) -> Tier | None:
    """Map tier string from datasets to Tier enum."""
    normalized = name.strip().upper()
    for tier in Tier:
        if tier.name == normalized:
            return tier
    aliases = {
        "TIER_A": Tier.PLAYBOOK,
        "TIER_B": Tier.SMALL_LLM,
        "TIER_C": Tier.FULL_LLM,
        "TIER_D": Tier.REASONING,
    }
    return aliases.get(normalized)


def load_jsonl(path: Path) -> list[EvalExample]:
    """Load examples from a single JSONL file."""
    examples: list[EvalExample] = []
    if not path.exists():
        return examples
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        examples.append(EvalExample.model_validate(raw))
    return examples


def load_dataset(path: str | Path) -> EvalDataset:
    """Load all JSONL files from a directory or a single file."""
    target = Path(path)
    examples: list[EvalExample] = []
    name = target.name
    if target.is_file():
        examples = load_jsonl(target)
    elif target.is_dir():
        for jsonl in sorted(target.glob("*.jsonl")):
            examples.extend(load_jsonl(jsonl))
    return EvalDataset(name=name, examples=examples)


def filter_by_tags(
    dataset: EvalDataset,
    tags: list[str],
    *,
    mode: Literal["any", "all"] = "any",
) -> EvalDataset:
    """Return a subset of examples matching tags."""
    if not tags:
        return dataset
    tag_set = set(tags)

    def matches(example: EvalExample) -> bool:
        example_tags = set(example.tags)
        if mode == "all":
            return tag_set <= example_tags
        return bool(example_tags & tag_set)

    filtered = [example for example in dataset.examples if matches(example)]
    return EvalDataset(name=f"{dataset.name}:filtered", examples=filtered)


def dataset_stats(dataset: EvalDataset) -> dict[str, Any]:
    """Summarize dataset composition."""
    tag_counts: dict[str, int] = {}
    for example in dataset.examples:
        for tag in example.tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    return {
        "name": dataset.name,
        "count": len(dataset.examples),
        "tags": tag_counts,
    }
