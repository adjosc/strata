"""Tests for triage classifiers and router."""

from __future__ import annotations

from typing import Any

import pytest

from strata.contracts import AgentRequest, Tier
from strata.memory.hierarchy import MemoryStack
from strata.tiers.tier_1_triage import (
    ComplexityEstimator,
    IntentClassifier,
    RiskClassifier,
    TriageRouter,
    compute_target_tier,
)


@pytest.fixture
def memory() -> MemoryStack:
    return MemoryStack()


@pytest.mark.parametrize(
    ("text", "expected_intent"),
    [
        ("What is the capital of France?", "qa.factual"),
        ("Should I accept this job offer?", "qa.opinion"),
        ("Draft a follow-up email to the recruiter", "compose.email"),
        ("Write a Python function to parse CSV", "compose.code"),
        ("Analyze this dataset and chart trends", "analyze.data"),
        ("First do X then do Y", "plan.short"),
        ("Roadmap for the next year", "plan.long"),
        ("Hello there!", "meta.system"),
        ("Random gibberish xyzzy", "unknown"),
    ],
)
async def test_intent_classifier(text: str, expected_intent: str) -> None:
    classifier = IntentClassifier()
    intent, confidence = await classifier.classify(text, {})
    assert intent == expected_intent
    assert 0.0 < confidence <= 1.0


@pytest.mark.parametrize(
    ("text", "intent", "min_complexity", "max_complexity"),
    [
        ("hi", "meta.system", 1, 2),
        ("Draft email", "compose.email", 2, 4),
        ("First gather data, then analyze, finally report", "plan.short", 2, 5),
    ],
)
async def test_complexity_estimator(
    text: str,
    intent: str,
    min_complexity: int,
    max_complexity: int,
) -> None:
    estimator = ComplexityEstimator()
    complexity, confidence = await estimator.classify(text, {"intent": intent})
    assert min_complexity <= complexity <= max_complexity
    assert confidence >= 0.65


@pytest.mark.parametrize(
    ("text", "expected_risk"),
    [
        ("What is 2+2?", "low"),
        ("Tell me about the weather", "low"),
        ("Send an email to the team", "high"),
        ("Delete all customer records", "irreversible"),
        ("Should I accept this job offer with salary details", "high"),
    ],
)
async def test_risk_classifier(text: str, expected_risk: str) -> None:
    classifier = RiskClassifier()
    risk, confidence = await classifier.classify(text, {"l2_similarity": 0.0})
    assert risk == expected_risk
    assert confidence > 0.5


@pytest.mark.parametrize(
    ("intent", "complexity", "risk", "novelty", "playbook_match", "expected"),
    [
        ("meta.system", 1, "low", 0.2, True, Tier.PLAYBOOK),
        ("qa.factual", 1, "low", 0.2, False, Tier.PLAYBOOK),
        ("compose.email", 2, "medium", 0.4, False, Tier.SMALL_LLM),
        ("compose.code", 3, "medium", 0.5, False, Tier.SMALL_LLM),
        ("analyze.data", 4, "low", 0.3, False, Tier.FULL_LLM),
        ("plan.long", 5, "low", 0.3, False, Tier.REASONING),
        ("compose.email", 3, "irreversible", 0.2, False, Tier.FULL_LLM),
        ("qa.opinion", 5, "high", 0.9, False, Tier.REASONING),
        ("qa.opinion", 4, "high", 0.8, False, Tier.REASONING),
        ("compose.email", 2, "irreversible", 0.1, False, Tier.FULL_LLM),
        ("unknown", 4, "medium", 0.4, False, Tier.FULL_LLM),
        ("meta.system", 2, "low", 0.1, True, Tier.PLAYBOOK),
        ("qa.factual", 3, "low", 0.6, False, Tier.SMALL_LLM),
        ("plan.short", 4, "medium", 0.5, False, Tier.FULL_LLM),
        ("qa.opinion", 3, "medium", 0.7, False, Tier.SMALL_LLM),
        ("compose.code", 5, "high", 0.95, False, Tier.REASONING),
        ("analyze.data", 1, "low", 0.1, False, Tier.PLAYBOOK),
        ("plan.long", 4, "irreversible", 0.2, False, Tier.FULL_LLM),
        ("qa.factual", 5, "low", 0.2, False, Tier.REASONING),
        ("compose.email", 5, "medium", 0.3, False, Tier.REASONING),
        ("meta.system", 1, "high", 0.9, False, Tier.REASONING),
    ],
)
def test_compute_target_tier_matrix(
    intent: str,
    complexity: int,
    risk: str,
    novelty: float,
    playbook_match: bool,
    expected: Tier,
) -> None:
    tier, _reason = compute_target_tier(
        intent=intent,
        complexity=complexity,
        risk=risk,  # type: ignore[arg-type]
        novelty=novelty,
        playbook_match=playbook_match,
    )
    assert tier == expected


async def test_router_routes_greeting_to_playbook(memory: MemoryStack) -> None:
    router = TriageRouter()
    decision = await router.route(AgentRequest(content="Hello!"), memory)
    assert decision.target_tier == Tier.PLAYBOOK


async def test_router_routes_novel_high_stakes_to_reasoning(memory: MemoryStack) -> None:
    router = TriageRouter()
    text = "Should I accept this job offer? Here are salary and contract details."
    decision = await router.route(AgentRequest(content=text), memory)
    assert decision.target_tier == Tier.REASONING
    assert decision.novelty >= 0.5


async def test_router_routes_complex_non_risky_to_full_llm(memory: MemoryStack) -> None:
    router = TriageRouter()

    class FixedComplexity:
        async def classify(self, text: str, context: dict[str, Any]) -> tuple[Any, float]:
            return 4, 0.9

    class FixedRisk:
        async def classify(self, text: str, context: dict[str, Any]) -> tuple[Any, float]:
            return "low", 0.9

    router._complexity = FixedComplexity()
    router._risk = FixedRisk()
    decision = await router.route(
        AgentRequest(content="Summarize this long technical document for executives"),
        memory,
    )
    assert decision.target_tier == Tier.FULL_LLM


async def test_router_confidence_reflects_rule_strength() -> None:
    classifier = IntentClassifier()
    _, factual_conf = await classifier.classify("What is the capital of France?", {})
    _, unknown_conf = await classifier.classify("xyzzy florp", {})
    assert factual_conf > unknown_conf
