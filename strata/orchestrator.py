"""Main control loop wiring ingress, triage, planners, memory, and safety."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import structlog

from strata.contracts import (
    AgentRequest,
    AgentResponse,
    CostRecord,
    RequestContext,
    Tier,
    TierResponse,
    tier_response,
)
from strata.memory.hierarchy import MemoryContext, MemoryStack
from strata.monitoring.cost_slo.budgets import BudgetTracker
from strata.monitoring.cost_slo.slo import SLOTracker
from strata.monitoring.trace_store import TraceStore
from strata.observability import get_logger, metrics, span, tier_var, trace_id_var
from strata.reflection import ReflectionEngine, schedule_reflection
from strata.safety.engine import SafetyEngine
from strata.tiers.tier_0_ingress import Ingress
from strata.tiers.tier_1_triage import TriageRouter
from strata.tiers.tier_a_playbook import PlaybookExecutor
from strata.tiers.tier_b_small import TierBPlanner
from strata.tiers.tier_c_full import TierCPlanner
from strata.tiers.tier_d_reasoning import TierDPlanner
from strata.orchestrator_stream import collect_response, handle_stream as _handle_stream_impl
from strata.resilience.coordinator import ResilienceCoordinator
from strata.streaming.cancellation import CancellationToken
from strata.streaming.events import StreamEvent

logger = get_logger(__name__)

TIER_CONFIDENCE_THRESHOLDS: dict[Tier, float] = {
    Tier.PLAYBOOK: 0.85,
    Tier.SMALL_LLM: 0.70,
    Tier.FULL_LLM: 0.50,
    Tier.REASONING: 0.50,
}

ESCALATION_ORDER: list[Tier] = [
    Tier.PLAYBOOK,
    Tier.SMALL_LLM,
    Tier.FULL_LLM,
    Tier.REASONING,
]

MEMORY_SCOPE_BY_TIER: dict[Tier, list[str]] = {
    Tier.PLAYBOOK: ["l0"],
    Tier.SMALL_LLM: ["l0", "l1", "l2"],
    Tier.FULL_LLM: ["l0", "l1", "l2"],
    Tier.REASONING: ["l0", "l1", "l2", "l3"],
}


class Orchestrator:
    """Coordinates end-to-end request handling across STRATA subsystems."""

    def __init__(
        self,
        ingress: Ingress,
        triage: TriageRouter,
        memory: MemoryStack,
        tier_a: PlaybookExecutor,
        tier_b: TierBPlanner,
        tier_c: TierCPlanner,
        tier_d: TierDPlanner,
        safety_engine: SafetyEngine,
        *,
        reflection: ReflectionEngine | None = None,
        max_escalations: int = 3,
        budget_tracker: BudgetTracker | None = None,
        trace_store: TraceStore | None = None,
        slo_tracker: SLOTracker | None = None,
        resilience: ResilienceCoordinator | None = None,
        drop_fine_events: bool = True,
    ) -> None:
        self._ingress = ingress
        self._triage = triage
        self._memory = memory
        self._tier_a = tier_a
        self._tier_b = tier_b
        self._tier_c = tier_c
        self._tier_d = tier_d
        self._safety_engine = safety_engine
        self._reflection = reflection or ReflectionEngine()
        self._max_escalations = max_escalations
        self._budget_tracker = budget_tracker
        self._trace_store = trace_store
        self._slo_tracker = slo_tracker
        self._resilience = resilience or ResilienceCoordinator.default()
        self._drop_fine_events = drop_fine_events

    async def handle_stream(
        self,
        request: AgentRequest,
        *,
        cancel: CancellationToken | None = None,
    ) -> AsyncIterator[StreamEvent]:
        """Yield stream events; use handle() for the final AgentResponse only."""
        async for event in _handle_stream_impl(
            self,
            request,
            cancel=cancel,
            drop_fine_on_backpressure=self._drop_fine_events,
        ):
            yield event

    async def handle(
        self,
        request: AgentRequest,
        *,
        cancel: CancellationToken | None = None,
    ) -> AgentResponse:
        """Process a single agent request through the STRATA cascade."""
        return await collect_response(self.handle_stream(request, cancel=cancel))

    async def _invoke_tier_resilient(
        self,
        tier: Tier,
        request: AgentRequest,
        memory_context: MemoryContext,
        cancel: CancellationToken | None = None,
    ) -> TierResponse[str]:
        if self._resilience is not None and tier in (
            Tier.SMALL_LLM,
            Tier.FULL_LLM,
            Tier.REASONING,
        ):
            return await self._resilience.execute_tier(
                tier,
                lambda: self._invoke_tier(tier, request, memory_context),
                cancel=cancel,
            )
        return await self._invoke_tier(tier, request, memory_context)

    async def _invoke_tier(
        self,
        tier: Tier,
        request: AgentRequest,
        memory_context: MemoryContext,
    ) -> TierResponse[str]:
        tier_var_token = tier_var.set(tier.name)
        try:
            if tier == Tier.PLAYBOOK:
                matched, playbook = await self._tier_a.can_handle(request)
                if matched and playbook is not None:
                    return await self._tier_a.execute(playbook, request, memory_context)
                return await self._tier_a.plan(request, memory_context)
            if tier == Tier.SMALL_LLM:
                return await self._tier_b.plan(request, memory_context)
            if tier == Tier.FULL_LLM:
                return await self._tier_c.plan(request, memory_context)
            if tier == Tier.REASONING:
                return await self._tier_d.plan(request, memory_context)
            return tier_response(
                result="",
                confidence=0.0,
                escalate=True,
                escalation_reason=f"Unsupported tier: {tier}",
                cost_incurred=CostRecord(),
                tier_used=tier,
                trace_id=request.trace_id,
            )
        finally:
            tier_var.reset(tier_var_token)

    @staticmethod
    def _next_tier(tier: Tier) -> Tier | None:
        try:
            index = ESCALATION_ORDER.index(tier)
        except ValueError:
            return None
        if index + 1 >= len(ESCALATION_ORDER):
            return None
        return ESCALATION_ORDER[index + 1]

    def _record_monitoring(
        self,
        request: AgentRequest,
        response: AgentResponse,
        intent: str,
        outcome: str,
    ) -> None:
        terminal = response.trace
        cost = float(terminal.cost_incurred.dollars)
        latency = float(terminal.cost_incurred.latency_ms)
        if self._budget_tracker is not None:
            self._budget_tracker.record_spend(
                tenant_id=request.tenant_id,
                user_id=request.user_id,
                amount=cost,
                tier=terminal.tier_used.name,
            )
        if self._trace_store is not None:
            self._trace_store.append(
                {
                    "trace_id": request.trace_id,
                    "input": request.content,
                    "response": response.content,
                    "intent": intent,
                    "tier_used": terminal.tier_used.name,
                    "predicted_tier": terminal.tier_used.name,
                    "cost_dollars": cost,
                    "latency_ms": latency,
                    "confidence": terminal.confidence,
                    "outcome": outcome,
                    "tenant_id": request.tenant_id,
                    "user_id": request.user_id,
                    "tools_called": terminal.cost_incurred.tools_called,
                },
            )
        if self._slo_tracker is not None:
            self._slo_tracker.record_sample(
                {
                    "latency_ms": latency,
                    "cost_dollars": cost,
                    "error": outcome == "failure",
                },
            )

    @staticmethod
    def _budget_response(request: AgentRequest, message: str) -> AgentResponse:
        trace = tier_response(
            result=message,
            confidence=0.0,
            cost_incurred=CostRecord(),
            tier_used=Tier.INGRESS,
            trace_id=request.trace_id,
        )
        return AgentResponse(content=message, trace=trace, history=[trace])

    @staticmethod
    def _error_response(
        request: AgentRequest,
        message: str,
        cost: CostRecord,
    ) -> AgentResponse:
        trace = tier_response(
            result=message,
            confidence=0.0,
            cost_incurred=cost,
            tier_used=Tier.INGRESS,
            trace_id=request.trace_id,
        )
        return AgentResponse(content=message, trace=trace, history=[trace])
