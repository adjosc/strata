"""Tier 1 — triage router with intent, complexity, and risk classifiers."""

from __future__ import annotations

import re
from typing import Any, Literal, Protocol, runtime_checkable

from strata.contracts import AgentRequest, RoutingDecision, Tier
from strata.memory.hierarchy import MemoryStack

INTENTS = (
    "qa.factual",
    "qa.opinion",
    "compose.email",
    "compose.code",
    "analyze.data",
    "plan.short",
    "plan.long",
    "meta.system",
    "unknown",
)

RiskLevel = Literal["low", "medium", "high", "irreversible"]


@runtime_checkable
class Classifier(Protocol):
    """Protocol for swappable triage classifiers."""

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[Any, float]:
        """Return (label, confidence)."""


def base_tier_for_complexity(complexity: int) -> Tier:
    """Map complexity 1–5 to a base planner tier."""
    mapping = {
        1: Tier.PLAYBOOK,
        2: Tier.SMALL_LLM,
        3: Tier.SMALL_LLM,
        4: Tier.FULL_LLM,
        5: Tier.REASONING,
    }
    return mapping[max(1, min(5, complexity))]


def compute_target_tier(
    *,
    intent: str,
    complexity: int,
    risk: RiskLevel,
    novelty: float,
    playbook_match: bool,
) -> tuple[Tier, str]:
    """Deterministic routing function from architecture section 5.4."""
    if playbook_match:
        return Tier.PLAYBOOK, "playbook match"

    if risk == "irreversible":
        tier = max(Tier.FULL_LLM, base_tier_for_complexity(complexity), key=int)
        return Tier(tier), "irreversible risk requires at least FULL_LLM"

    high_stakes = risk in ("high", "irreversible")
    if novelty >= 0.7 and high_stakes:
        return Tier.REASONING, "novel high-stakes request routed to REASONING"

    return base_tier_for_complexity(complexity), f"base tier for complexity {complexity}"


def _contains_word(text: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE) is not None


class IntentClassifier:
    """Heuristic intent classifier."""

    _RULES: list[tuple[str, list[str], float]] = [
        ("compose.email", ["email", "draft", "write to", "follow-up", "outreach"], 0.85),
        ("compose.code", ["code", "function", "implement", "refactor", "python", "typescript"], 0.88),
        ("analyze.data", ["analyze", "chart", "dataset", "csv", "metrics", "summarize data", "chart trends"], 0.84),
        ("plan.long", ["roadmap", "quarter", "long-term", "over the next year"], 0.82),
        ("plan.short", ["steps", "first", "then", "plan", "outline"], 0.8),
        ("qa.opinion", ["should i", "recommend", "opinion", "best option", "job offer", "accept this"], 0.86),
        ("qa.factual", ["what is", "who is", "when did", "capital of", "define"], 0.9),
        ("meta.system", ["hello", "hi", "hey", "help", "status", "greetings"], 0.92),
    ]

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[str, float]:
        lowered = text.lower()
        best_intent = "unknown"
        best_confidence = 0.35
        for intent, keywords, confidence in self._RULES:
            if any(_contains_word(lowered, keyword) for keyword in keywords) and confidence > best_confidence:
                best_intent = intent
                best_confidence = confidence
        if len(text) > 400 and best_intent == "unknown":
            best_intent = "plan.long"
            best_confidence = 0.55
        return best_intent, best_confidence

class ComplexityEstimator:
    """Heuristic complexity estimator on a 1–5 scale."""

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[int, float]:
        intent = str(context.get("intent", "unknown"))
        score = 1
        if len(text) > 120:
            score += 1
        if len(text) > 400:
            score += 1
        multi_step = sum(
            1
            for marker in ("first", "then", "after", "next", "finally")
            if marker in text.lower()
        )
        if multi_step:
            score += 1
        if re.search(r"\n\s*\d+[\).\]]", text):
            score += 1
        entities = re.findall(r"(?<![.\w])[A-Z][a-z]+", text)
        if len(entities) >= 3:
            score += 1
        intent_prior = {
            "meta.system": -1,
            "qa.factual": 0,
            "compose.email": 1,
            "compose.code": 2,
            "plan.long": 2,
            "qa.opinion": 2,
            "analyze.data": 2,
            "unknown": 1,
        }.get(intent, 0)
        score += intent_prior
        complexity = max(1, min(5, score))
        confidence = 0.65 + 0.05 * min(multi_step + len(entities), 4)
        return complexity, min(confidence, 0.95)

class RiskClassifier:
    """Heuristic risk classifier."""

    _ACTION_WORDS = ("send", "delete", "post", "transfer", "publish", "email all", "broadcast")
    _STAKES_WORDS = ("job", "money", "contract", "offer", "legal", "medical", "salary")

    async def classify(self, text: str, context: dict[str, Any]) -> tuple[RiskLevel, float]:
        lowered = text.lower()
        l2_similarity = float(context.get("l2_similarity", 0.0))
        novelty = max(0.0, 1.0 - l2_similarity)

        if any(word in lowered for word in ("delete all", "irreversible", "cannot undo", "mass email")):
            return "irreversible", 0.95
        if any(word in lowered for word in self._ACTION_WORDS):
            if any(word in lowered for word in self._STAKES_WORDS):
                return "high", 0.9
            return "irreversible" if "all customers" in lowered else "high", 0.85
        if any(word in lowered for word in self._STAKES_WORDS):
            return "high", 0.82 if novelty > 0.5 else 0.75
        if novelty >= 0.7 and any(word in lowered for word in self._STAKES_WORDS):
            return "medium", 0.7
        return "low", 0.8

class TriageRouter:
    """Composes classifiers and produces a routing decision."""

    def __init__(
        self,
        *,
        intent_classifier: Classifier | None = None,
        complexity_estimator: Classifier | None = None,
        risk_classifier: Classifier | None = None,
    ) -> None:
        self._intent = intent_classifier or IntentClassifier()
        self._complexity = complexity_estimator or ComplexityEstimator()
        self._risk = risk_classifier or RiskClassifier()

    async def route(self, request: AgentRequest, memory: MemoryStack) -> RoutingDecision:
        """Route a request to the appropriate tier."""
        l2_similarity = await memory.l2_hit_rate(request.content)
        novelty = max(0.0, 1.0 - l2_similarity)
        ctx: dict[str, Any] = {"l2_similarity": l2_similarity}

        intent, intent_conf = await self._intent.classify(request.content, ctx)
        ctx["intent"] = intent
        complexity, complexity_conf = await self._complexity.classify(request.content, ctx)
        risk, risk_conf = await self._risk.classify(request.content, ctx)

        lowered = request.content.lower()
        playbook_match = intent == "meta.system" and any(
            _contains_word(lowered, word) for word in ("hello", "hi", "hey", "greetings")
        )

        target_tier, route_reason = compute_target_tier(
            intent=intent,
            complexity=complexity,
            risk=risk,
            novelty=novelty,
            playbook_match=playbook_match,
        )

        rationale = (
            f"intent={intent} ({intent_conf:.2f}), complexity={complexity} ({complexity_conf:.2f}), "
            f"risk={risk} ({risk_conf:.2f}), novelty={novelty:.2f}; {route_reason}"
        )

        return RoutingDecision(
            target_tier=target_tier,
            intent=intent,
            complexity=complexity,
            risk=risk,
            novelty=novelty,
            rationale=rationale,
        )
