"""Shadow traffic sampling strategies."""

from __future__ import annotations

import hashlib
import random
from typing import Literal

from strata.contracts import AgentRequest

Strategy = Literal["random_fraction", "stratified_by_intent", "targeted_complex", "tenant_filter"]


class ShadowSampler:
    """Decides which requests enter shadow execution."""

    def __init__(
        self,
        *,
        strategy: Strategy = "random_fraction",
        fraction: float = 0.10,
        tenant_allowlist: list[str] | None = None,
        seed: int = 42,
    ) -> None:
        self.strategy = strategy
        self.fraction = fraction
        self.tenant_allowlist = set(tenant_allowlist or [])
        self._rng = random.Random(seed)
        self._stratified_counts: dict[str, int] = {}

    def should_shadow(self, request: AgentRequest, *, intent: str | None = None) -> bool:
        if self.strategy == "tenant_filter":
            return request.tenant_id in self.tenant_allowlist
        if self.strategy == "targeted_complex":
            return len(request.content) > 200 or "analyze" in request.content.lower()
        if self.strategy == "stratified_by_intent":
            key = intent or "unknown"
            self._stratified_counts[key] = self._stratified_counts.get(key, 0) + 1
            return self._stratified_counts[key] <= max(1, int(10 * self.fraction))
        digest = hashlib.sha256(f"{request.trace_id}:{request.content}".encode()).hexdigest()
        bucket = int(digest[:8], 16) / 0xFFFFFFFF
        return bucket < self.fraction

    def sample_batch(self, requests: list[tuple[AgentRequest, str | None]]) -> list[AgentRequest]:
        return [req for req, intent in requests if self.should_shadow(req, intent=intent)]
