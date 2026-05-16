"""Gather high-quality teacher traces for distillation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from strata.memory.l2_semantic import MockEmbedder, _cosine_similarity


@dataclass
class TeacherTrace:
    """Distillation training triple."""

    input_text: str
    plan: str
    response: str
    metadata: dict[str, Any]


class TraceCollector:
    """Collect and deduplicate teacher traces."""

    def __init__(
        self,
        *,
        confidence_threshold: float = 0.85,
        similarity_threshold: float = 0.92,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.similarity_threshold = similarity_threshold
        self._embedder = MockEmbedder()

    def collect(
        self,
        trace_dir: str | Path,
        *,
        window_days: int | None = None,
    ) -> list[TeacherTrace]:
        """Load traces from JSONL directory and apply quality filters."""
        directory = Path(trace_dir)
        if not directory.exists():
            return []
        corpus: list[TeacherTrace] = []
        for path in directory.glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                entry = json.loads(line)
                if not self._passes_filters(entry):
                    continue
                corpus.append(
                    TeacherTrace(
                        input_text=str(entry.get("input", "")),
                        plan=str(entry.get("plan", "")),
                        response=str(entry.get("response", entry.get("result", ""))),
                        metadata={
                            k: v
                            for k, v in entry.items()
                            if k not in {"input", "plan", "response", "result"}
                        },
                    ),
                )
        import asyncio

        return asyncio.run(self._deduplicate(corpus))

    def _passes_filters(self, entry: dict[str, Any]) -> bool:
        tier = str(entry.get("tier", entry.get("tier_used", "")))
        if tier not in {"FULL_LLM", "REASONING", "4", "5"}:
            return False
        if float(entry.get("confidence", 0)) < self.confidence_threshold:
            return False
        if entry.get("outcome") not in (None, "success"):
            return False
        if int(entry.get("safety_vetoes", 0)) > 0:
            return False
        return entry.get("user_feedback") != "negative"

    async def _deduplicate(self, corpus: list[TeacherTrace]) -> list[TeacherTrace]:
        kept: list[TeacherTrace] = []
        embeddings: list[list[float]] = []
        for trace in corpus:
            emb = await self._embedder.embed(trace.input_text)
            duplicate = False
            for prior in embeddings:
                if _cosine_similarity(emb, prior) >= self.similarity_threshold:
                    duplicate = True
                    break
            if not duplicate:
                kept.append(trace)
                embeddings.append(emb)
        return kept

    def collect_sync(self, trace_dir: str | Path) -> list[TeacherTrace]:
        """Synchronous wrapper for collect."""
        return self.collect(trace_dir)
