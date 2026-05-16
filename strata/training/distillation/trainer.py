"""Distillation trainer backends."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class Trainer(ABC):
    """Train a student model from formatted examples."""

    @abstractmethod
    def train(self, examples: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        """Run training and return metadata."""


class PromptDistillationTrainer(Trainer):
    """Closed-weight student via prompt-based few-shot bundle."""

    def train(self, examples: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        target = Path(output_dir)
        target.mkdir(parents=True, exist_ok=True)
        corpus_path = target / "few_shot_corpus.jsonl"
        with corpus_path.open("w", encoding="utf-8") as handle:
            for example in examples:
                handle.write(json.dumps(example) + "\n")
        corpus_hash = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
        metadata = {
            "backend": "prompt_distillation",
            "example_count": len(examples),
            "corpus_hash": corpus_hash,
        }
        (target / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata


class LoRATrainer(Trainer):
    """Open-weight student via HuggingFace LoRA (stub)."""

    def train(self, examples: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        target = Path(output_dir)
        target.mkdir(parents=True, exist_ok=True)
        metadata = {
            "backend": "lora",
            "example_count": len(examples),
            "status": "stub",
        }
        (target / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata
