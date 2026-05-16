"""Compare production vs shadow outputs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from strata.memory.l2_semantic import MockEmbedder, _cosine_similarity


class ComparisonReport(BaseModel):
    """Per-request prod vs shadow comparison."""

    trace_id: str
    same_tier: bool
    semantic_similarity: float
    length_delta: int
    cost_delta: float
    latency_delta: float
    tool_overlap: float
    divergent: bool


class ShadowEvaluation(BaseModel):
    """Aggregated shadow evaluation over a window."""

    request_count: int
    divergent_count: int
    mean_similarity: float
    mean_cost_delta: float
    reports: list[ComparisonReport] = Field(default_factory=list)


class OutputComparator:
    """Compare production and shadow execution results."""

    def __init__(self, *, similarity_threshold: float = 0.85) -> None:
        self.similarity_threshold = similarity_threshold
        self._embedder = MockEmbedder()

    async def compare(
        self,
        *,
        trace_id: str,
        prod: dict[str, Any],
        shadow: dict[str, Any],
    ) -> ComparisonReport:
        prod_text = str(prod.get("content", ""))
        shadow_text = str(shadow.get("content", ""))
        prod_emb = await self._embedder.embed(prod_text)
        shadow_emb = await self._embedder.embed(shadow_text)
        similarity = _cosine_similarity(prod_emb, shadow_emb)
        prod_tools = set(prod.get("tools_called", []) or [])
        shadow_tools = set(shadow.get("tools_called", []) or [])
        overlap = len(prod_tools & shadow_tools) / max(1, len(prod_tools | shadow_tools))
        divergent = similarity < self.similarity_threshold or prod.get("tier_used") != shadow.get(
            "tier_used",
        )
        return ComparisonReport(
            trace_id=trace_id,
            same_tier=prod.get("tier_used") == shadow.get("tier_used"),
            semantic_similarity=similarity,
            length_delta=len(shadow_text) - len(prod_text),
            cost_delta=float(shadow.get("cost_dollars", 0)) - float(prod.get("cost_dollars", 0)),
            latency_delta=float(shadow.get("latency_ms", 0)) - float(prod.get("latency_ms", 0)),
            tool_overlap=overlap,
            divergent=divergent,
        )

    def aggregate(self, reports: list[ComparisonReport]) -> ShadowEvaluation:
        if not reports:
            return ShadowEvaluation(request_count=0, divergent_count=0, mean_similarity=0.0, mean_cost_delta=0.0)
        return ShadowEvaluation(
            request_count=len(reports),
            divergent_count=sum(1 for r in reports if r.divergent),
            mean_similarity=sum(r.semantic_similarity for r in reports) / len(reports),
            mean_cost_delta=sum(r.cost_delta for r in reports) / len(reports),
            reports=reports,
        )
