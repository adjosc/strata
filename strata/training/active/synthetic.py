"""Synthetic example generation for coverage gaps."""

from __future__ import annotations

import json
from typing import Any

from strata.tiers.tier_1_triage import TriageRouter
from strata.training.active.coverage import CoverageGap


class SyntheticGenerator:
    """Generate synthetic training examples for gap regions."""

    TEMPLATES = {
        "qa.factual": "Generate a user message that asks a factual question about {topic}.",
        "compose.email": "Generate a user request to draft a professional email about {topic}.",
        "analyze.data": "Generate a user request to analyze data about {topic}.",
    }

    def __init__(
        self,
        *,
        max_per_intent: int = 200,
        router: TriageRouter | None = None,
    ) -> None:
        self.max_per_intent = max_per_intent
        self._router = router or TriageRouter()

    def generate_for_gap(
        self,
        gap: CoverageGap,
        *,
        intent: str = "unknown",
        complexity: int = 2,
        risk: str = "low",
        count: int = 5,
    ) -> list[dict[str, Any]]:
        """Produce synthetic examples (template-based when no LLM)."""
        examples: list[dict[str, Any]] = []
        topic = gap.sample_text[:60] or "general topic"
        template = self.TEMPLATES.get(intent, "Generate a user message about {topic}.")
        for idx in range(min(count, self.max_per_intent)):
            text = template.format(topic=f"{topic} variant {idx}")
            examples.append(
                {
                    "input": text,
                    "expected": {
                        "intent": intent,
                        "complexity": complexity,
                        "risk": risk,
                    },
                    "synthetic": True,
                },
            )
        return examples

    async def quality_filter(self, examples: list[dict[str, Any]], memory: Any) -> list[dict[str, Any]]:
        """Reject examples the router cannot classify confidently."""
        from strata.contracts import AgentRequest
        from strata.memory.hierarchy import MemoryStack

        mem = memory if memory is not None else MemoryStack()
        kept: list[dict[str, Any]] = []
        for example in examples:
            request = AgentRequest(content=str(example["input"]))
            routing = await self._router.route(request, mem)
            expected_intent = example.get("expected", {}).get("intent")
            if expected_intent and routing.intent == expected_intent:
                kept.append(example)
        return kept

    @staticmethod
    def load_gaps(path: str) -> list[CoverageGap]:
        from pathlib import Path

        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        gaps_raw = payload.get("gaps", [])
        return [CoverageGap(**g) for g in gaps_raw]
