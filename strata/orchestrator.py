"""Main control loop wiring ingress, triage, planners, memory, and safety."""

from __future__ import annotations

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
from strata.observability import get_logger, metrics, span, tier_var, trace_id_var
from strata.reflection import ReflectionEngine, schedule_reflection
from strata.safety.engine import SafetyEngine
from strata.tiers.tier_0_ingress import Ingress
from strata.tiers.tier_1_triage import TriageRouter
from strata.tiers.tier_a_playbook import PlaybookExecutor
from strata.tiers.tier_b_small import TierBPlanner
from strata.tiers.tier_c_full import TierCPlanner
from strata.tiers.tier_d_reasoning import TierDPlanner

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

    async def handle(self, request: AgentRequest) -> AgentResponse:
        """Process a single agent request through the STRATA cascade."""
        trace_token = trace_id_var.set(request.trace_id)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            trace_id=request.trace_id,
            tenant_id=request.tenant_id,
        )
        bound_logger = logger.bind(trace_id=request.trace_id, tenant_id=request.tenant_id)
        predicted_tier: Tier | None = None

        async with span("orchestrator.handle", trace_id=request.trace_id):
            try:
                ingress_result = await self._ingress.process(request)
                if ingress_result.status == "rejected":
                    return self._error_response(
                        request,
                        ingress_result.rejection_reason or "rejected at ingress",
                        ingress_result.cost_incurred,
                    )
                if ingress_result.status == "cache_hit" and ingress_result.cached_response:
                    metrics.record_cache(hit=True)
                    bound_logger.info("ingress_cache_hit")
                    return ingress_result.cached_response
                metrics.record_cache(hit=False)

                routing = await self._triage.route(request, self._memory)
                predicted_tier = routing.target_tier
                request.metadata["intent"] = routing.intent
                bound_logger.info(
                    "triage_complete",
                    target_tier=routing.target_tier.name,
                    intent=routing.intent,
                )

                history: list[TierResponse[Any]] = []
                total_cost = ingress_result.cost_incurred
                current_tier = routing.target_tier
                escalations = 0

                while True:
                    scope = list(MEMORY_SCOPE_BY_TIER.get(current_tier, ["l0", "l1", "l2"]))
                    if routing.novelty >= 0.7 and "l3" not in scope:
                        scope.append("l3")
                    memory_context = await self._memory.gather_context(request, scope)
                    tier_resp = await self._invoke_tier(current_tier, request, memory_context)
                    history.append(tier_resp)
                    total_cost += tier_resp.cost_incurred

                    threshold = TIER_CONFIDENCE_THRESHOLDS.get(current_tier, 0.5)
                    should_escalate = tier_resp.escalate or tier_resp.confidence < threshold

                    if not should_escalate:
                        break

                    if escalations >= self._max_escalations:
                        tier_resp.escalate = True
                        tier_resp.escalation_reason = (
                            tier_resp.escalation_reason or "Escalation budget exhausted"
                        )
                        bound_logger.warning("escalation_budget_exhausted")
                        break

                    next_tier = self._next_tier(current_tier)
                    if next_tier is None:
                        break

                    metrics.inc_escalation(current_tier.name, next_tier.name)
                    bound_logger.info(
                        "tier_escalation",
                        from_tier=current_tier.name,
                        to_tier=next_tier.name,
                        reason=tier_resp.escalation_reason,
                    )
                    current_tier = next_tier
                    escalations += 1

                terminal = history[-1]
                content = str(terminal.result)

                async with span("safety.check", phase="final_response"):
                    safety = await self._safety_engine.evaluate_response(
                        content,
                        RequestContext.from_request(request),
                    )
                if not safety.allowed:
                    for flag in safety.flags:
                        metrics.inc_safety_veto(flag.rule_name)
                    bound_logger.warning("final_response_veto", reasons=safety.veto_reasons)
                    if escalations < self._max_escalations and current_tier != Tier.REASONING:
                        next_tier = self._next_tier(current_tier)
                        if next_tier is not None:
                            scope = MEMORY_SCOPE_BY_TIER.get(next_tier, ["l0", "l1", "l2"])
                            memory_context = await self._memory.gather_context(request, scope)
                            retry = await self._invoke_tier(next_tier, request, memory_context)
                            history.append(retry)
                            total_cost += retry.cost_incurred
                            terminal = retry
                            content = str(terminal.result)

                await self._memory.write(
                    request,
                    content,
                    {
                        "confidence": terminal.confidence,
                        "success": terminal.confidence >= 0.7 and not terminal.escalate,
                        "tier": terminal.tier_used.name,
                    },
                )

                terminal.cost_incurred = total_cost
                response = AgentResponse(
                    content=content,
                    trace=terminal,
                    history=history,
                )
                self._ingress.cache.set(request, response)

                outcome = "success" if terminal.confidence >= 0.7 else "partial"
                if terminal.escalate:
                    outcome = "failure"
                metrics.inc_request(
                    terminal.tier_used.name,
                    routing.intent,
                    outcome,
                )

                bound_logger.info("request_complete", tier=terminal.tier_used.name)
                schedule_reflection(
                    self._reflection,
                    request,
                    response,
                    history,
                    predicted_tier=predicted_tier,
                )
                return response
            finally:
                trace_id_var.reset(trace_token)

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
