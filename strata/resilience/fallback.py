"""Tier and dependency fallback chains."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from strata.contracts import Tier


def _default_tier_fallbacks() -> dict[str, list[str]]:
    return {
        "tier_b": ["tier_c"],
        "tier_c": ["tier_d", "tier_b"],
        "tier_d": ["tier_c"],
    }


@dataclass
class FallbackChain:
    """Maps failed components to fallback targets."""

    tier_fallbacks: dict[str, list[str]] = field(default_factory=_default_tier_fallbacks)
    memory_l2_failed: str = "skip"

    @classmethod
    def from_config(cls, raw: dict[str, Any] | None) -> FallbackChain:
        if not raw:
            return cls(
                tier_fallbacks={
                    "tier_b": ["tier_c"],
                    "tier_c": ["tier_d", "tier_b"],
                    "tier_d": ["tier_c"],
                },
            )
        tier_map: dict[str, list[str]] = {}
        for key in ("tier_b_failed", "tier_c_failed", "tier_d_failed"):
            if key in raw:
                tier_map[key.replace("_failed", "")] = list(raw[key])
        return cls(
            tier_fallbacks=tier_map or cls().tier_fallbacks,
            memory_l2_failed=str(raw.get("memory_l2_failed", "skip")),
        )

    def next_tier(self, failed: Tier, *, budget_allows_escalation: bool = True) -> Tier | None:
        key = self._tier_key(failed)
        targets = self.tier_fallbacks.get(key, [])
        for target in targets:
            tier = self._parse_tier(target)
            if tier is None:
                continue
            if tier in (Tier.FULL_LLM, Tier.REASONING) and not budget_allows_escalation:
                continue
            return tier
        return None

    @staticmethod
    def _tier_key(tier: Tier) -> str:
        mapping = {
            Tier.SMALL_LLM: "tier_b",
            Tier.FULL_LLM: "tier_c",
            Tier.REASONING: "tier_d",
        }
        return mapping.get(tier, tier.name.lower())

    @staticmethod
    def _parse_tier(name: str) -> Tier | None:
        normalized = name.lower().replace("tier_", "")
        aliases = {
            "b": Tier.SMALL_LLM,
            "c": Tier.FULL_LLM,
            "d": Tier.REASONING,
            "small_llm": Tier.SMALL_LLM,
            "full_llm": Tier.FULL_LLM,
            "reasoning": Tier.REASONING,
        }
        return aliases.get(normalized)
