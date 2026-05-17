"""Distillation trainer backends."""

from __future__ import annotations

import hashlib
import json
import os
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
            "status": "completed",
        }
        (target / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata


class LoRATrainer(Trainer):
    """Open-weight student via HuggingFace LoRA (optional deps)."""

    def train(self, examples: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        target = Path(output_dir)
        target.mkdir(parents=True, exist_ok=True)
        stub = os.environ.get("STRATA_LORA_STUB", "").lower() in ("1", "true", "yes")
        enable = os.environ.get("STRATA_LORA_ENABLE", "").lower() in ("1", "true", "yes")
        if stub or not enable:
            corpus_path = target / "training_corpus.jsonl"
            with corpus_path.open("w", encoding="utf-8") as handle:
                for example in examples:
                    handle.write(json.dumps(example) + "\n")
            status = "stub_env" if stub else "enable_with_STRATA_LORA_ENABLE"
            return self._write_stub_metadata(target, examples, status=status)
        try:
            return self._train_lora(examples, target)
        except ImportError:
            return self._write_stub_metadata(target, examples, status="missing_deps")

    def _write_stub_metadata(
        self,
        target: Path,
        examples: list[dict[str, Any]],
        *,
        status: str,
    ) -> dict[str, Any]:
        metadata = {
            "backend": "lora",
            "example_count": len(examples),
            "status": status,
        }
        (target / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata

    def _train_lora(self, examples: list[dict[str, Any]], target: Path) -> dict[str, Any]:
        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments
        from transformers import Trainer as HfTrainer

        model_name = os.environ.get("STRATA_LORA_BASE_MODEL", "sshleifer/tiny-gpt2")
        texts = [
            f"{ex.get('input', ex.get('input_text', ''))}\n{ex.get('response', ex.get('output', ''))}"
            for ex in examples
        ]
        if not texts:
            return self._write_stub_metadata(target, examples, status="empty_corpus")

        tokenizer = AutoTokenizer.from_pretrained(model_name)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        def tokenize(batch: dict[str, list[str]]) -> dict[str, Any]:
            return tokenizer(
                batch["text"],
                truncation=True,
                max_length=128,
                padding="max_length",
            )

        from datasets import Dataset

        dataset = Dataset.from_dict({"text": texts}).map(
            lambda row: tokenize({"text": [row["text"]]}),
            remove_columns=["text"],
        )

        base = AutoModelForCausalLM.from_pretrained(model_name)
        lora_config = LoraConfig(
            r=4,
            lora_alpha=8,
            target_modules=["c_attn"] if hasattr(base, "transformer") else ["q_proj", "v_proj"],
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
        )
        model = get_peft_model(base, lora_config)
        training_args = TrainingArguments(
            output_dir=str(target / "checkpoints"),
            num_train_epochs=1,
            per_device_train_batch_size=2,
            logging_steps=5,
            save_strategy="no",
            report_to=[],
            use_cpu=not torch.cuda.is_available(),
        )
        trainer = HfTrainer(model=model, args=training_args, train_dataset=dataset)
        trainer.train()
        adapter_path = target / "adapter"
        model.save_pretrained(adapter_path)
        tokenizer.save_pretrained(adapter_path)
        metadata = {
            "backend": "lora",
            "example_count": len(examples),
            "status": "completed",
            "base_model": model_name,
            "adapter_path": str(adapter_path),
        }
        (target / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata
