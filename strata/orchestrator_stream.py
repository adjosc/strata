"""Streaming handle implementation for Orchestrator."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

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
from strata.memory.hierarchy import MemoryContext
from strata.observability import metrics, span, trace_context
from strata.reflection import schedule_reflection
from strata.resilience.circuit_breaker import CircuitOpenError
from strata.streaming.cancellation import CancellationToken, CancelledError
from strata.streaming.events import StreamEvent, StreamEventType

MEMORY_SCOPE_BY_TIER: dict[Tier, list[str]] = {
    Tier.PLAYBOOK: ["l0"],
    Tier.SMALL_LLM: ["l0", "l1", "l2"],
    Tier.FULL_LLM: ["l0", "l1", "l2"],
    Tier.REASONING: ["l0", "l1", "l2", "l3"],
}

TIER_CONFIDENCE_THRESHOLDS: dict[Tier, float] = {
    Tier.PLAYBOOK: 0.85,
    Tier.SMALL_LLM: 0.70,
    Tier.FULL_LLM: 0.50,
    Tier.REASONING: 0.50,
}

if TYPE_CHECKING:
    from strata.orchestrator import Orchestrator

logger = structlog.get_logger(__name__)


def _event(trace_id: str, event_type: StreamEventType, **data: Any) -> StreamEvent:
    return StreamEvent(type=event_type, trace_id=trace_id, data=data, timestamp_ms=time.time() * 1000)


async def handle_stream(
    orch: Orchestrator,
    request: AgentRequest,
    *,
    cancel: CancellationToken | None = None,
    drop_fine_on_backpressure: bool = True,
) -> AsyncIterator[StreamEvent]:
    """Yield stream events for a request."""
    token = cancel or CancellationToken()
    bound_logger = logger.bind(trace_id=request.trace_id, tenant_id=request.tenant_id)
    dropped_fine: list[bool] = [False]

    async def emit(event: StreamEvent) -> StreamEvent:
        if drop_fine_on_backpressure and dropped_fine[0] and not event.is_coarse():
            return event
        token.check()
        return event

    async with trace_context(request.trace_id, tenant_id=request.tenant_id):
        async for event in _handle_stream_body(
            orch,
            request,
            token=token,
            emit=emit,
            bound_logger=bound_logger,
            drop_fine_on_backpressure=drop_fine_on_backpressure,
            dropped_fine=dropped_fine,
        ):
            yield event


async def _handle_stream_body(
    orch: Orchestrator,
    request: AgentRequest,
    *,
    token: CancellationToken,
    emit: Any,
    bound_logger: Any,
    drop_fine_on_backpressure: bool,
    dropped_fine: list[bool],
) -> AsyncIterator[StreamEvent]:
    try:
        yield await emit(_event(request.trace_id, StreamEventType.REQUEST_RECEIVED, content=request.content))
        token.check()

        if orch._budget_tracker is not None:
            budget_check = orch._budget_tracker.check(
                tenant_id=request.tenant_id,
                user_id=request.user_id,
            )
            if not budget_check.allowed:
                resp = orch._budget_response(request, budget_check.message)
                yield await emit(
                    _event(
                        request.trace_id,
                        StreamEventType.RESPONSE_COMPLETED,
                        response=resp.model_dump(),
                    ),
                )
                return

        ingress_result = await orch._ingress.process(request)
        if ingress_result.status == "rejected":
            resp = orch._error_response(
                request,
                ingress_result.rejection_reason or "rejected",
                ingress_result.cost_incurred,
            )
            yield await emit(_event(request.trace_id, StreamEventType.ERROR, message=resp.content))
            yield await emit(
                _event(request.trace_id, StreamEventType.RESPONSE_COMPLETED, response=resp.model_dump()),
            )
            return

        if ingress_result.status == "cache_hit" and ingress_result.cached_response:
            metrics.record_cache(hit=True)
            yield await emit(
                _event(
                    request.trace_id,
                    StreamEventType.RESPONSE_COMPLETED,
                    response=ingress_result.cached_response.model_dump(),
                    cache_hit=True,
                ),
            )
            return
        metrics.record_cache(hit=False)

        routing = await orch._triage.route(request, orch._memory)
        request.metadata["intent"] = routing.intent
        yield await emit(
            _event(
                request.trace_id,
                StreamEventType.ROUTING_DECISION,
                target_tier=routing.target_tier.name,
                intent=routing.intent,
            ),
        )

        history: list[TierResponse[Any]] = []
        total_cost = ingress_result.cost_incurred
        current_tier = routing.target_tier
        escalations = 0

        while True:
            token.check()
            yield await emit(
                _event(request.trace_id, StreamEventType.TIER_ENTERED, tier=current_tier.name),
            )
            scope = list(MEMORY_SCOPE_BY_TIER.get(current_tier, ["l0", "l1", "l2"]))
            if routing.novelty >= 0.7 and "l3" not in scope:
                scope.append("l3")
            memory_context = await orch._memory.gather_context(request, scope)
            yield await emit(
                _event(request.trace_id, StreamEventType.MEMORY_GATHERED, scopes=scope),
            )

            tier_resp: TierResponse[str] | None = None
            async for sub in _invoke_tier_stream(orch, current_tier, request, memory_context, token):
                if sub.type == StreamEventType.RESPONSE_TOKEN and drop_fine_on_backpressure:
                    dropped_fine[0] = True
                yield await emit(sub)
                if sub.type == StreamEventType.RESPONSE_PARTIAL:
                    tier_resp = TierResponse.model_validate(sub.data["tier_response"])
            if tier_resp is None:
                tier_resp = await orch._invoke_tier_resilient(current_tier, request, memory_context, token)

            history.append(tier_resp)
            total_cost += tier_resp.cost_incurred
            token.record_cost(float(tier_resp.cost_incurred.dollars))

            threshold = TIER_CONFIDENCE_THRESHOLDS.get(current_tier, 0.5)
            should_escalate = tier_resp.escalate or tier_resp.confidence < threshold
            if not should_escalate:
                break

            if escalations >= orch._max_escalations:
                break

            next_tier = orch._next_tier(current_tier)
            if next_tier is None and orch._resilience is not None:
                next_tier = orch._resilience.fallback.next_tier(
                    current_tier,
                    budget_allows_escalation=orch._budget_tracker is None
                    or orch._budget_tracker.can_escalate(
                        tenant_id=request.tenant_id,
                        user_id=request.user_id,
                        extra_cost=float(tier_resp.cost_incurred.dollars),
                    ),
                )
            if (
                next_tier is not None
                and orch._budget_tracker is not None
                and not orch._budget_tracker.can_escalate(
                    tenant_id=request.tenant_id,
                    user_id=request.user_id,
                    extra_cost=float(tier_resp.cost_incurred.dollars),
                )
            ):
                bound_logger.warning("escalation_blocked_by_budget")
                break
            if next_tier is None:
                break

            yield await emit(
                _event(
                    request.trace_id,
                    StreamEventType.TIER_ESCALATING,
                    from_tier=current_tier.name,
                    to_tier=next_tier.name,
                    reason=tier_resp.escalation_reason,
                ),
            )
            metrics.inc_escalation(current_tier.name, next_tier.name)
            current_tier = next_tier
            escalations += 1

        terminal = history[-1]
        content = str(terminal.result)

        async with span("safety.check", phase="final_response"):
            safety = await orch._safety_engine.evaluate_response(
                content,
                RequestContext.from_request(request),
            )
        yield await emit(
            _event(
                request.trace_id,
                StreamEventType.SAFETY_CHECKED,
                allowed=safety.allowed,
            ),
        )
        if not safety.allowed:
            yield await emit(
                _event(
                    request.trace_id,
                    StreamEventType.SAFETY_VETOED,
                    reasons=safety.veto_reasons,
                ),
            )
            if escalations < orch._max_escalations and current_tier != Tier.REASONING:
                next_tier = orch._next_tier(current_tier)
                if next_tier is not None:
                    scope = MEMORY_SCOPE_BY_TIER.get(next_tier, ["l0", "l1", "l2"])
                    memory_context = await orch._memory.gather_context(request, scope)
                    retry = await orch._invoke_tier_resilient(
                        next_tier,
                        request,
                        memory_context,
                        token,
                    )
                    history.append(retry)
                    total_cost += retry.cost_incurred
                    terminal = retry
                    content = str(terminal.result)

        await orch._memory.write(
            request,
            content,
            {
                "confidence": terminal.confidence,
                "success": terminal.confidence >= 0.7 and not terminal.escalate,
                "tier": terminal.tier_used.name,
            },
        )

        terminal.cost_incurred = total_cost
        response = AgentResponse(content=content, trace=terminal, history=history)
        orch._ingress.cache.set(request, response)
        outcome = "success" if terminal.confidence >= 0.7 else "partial"
        metrics.inc_request(terminal.tier_used.name, routing.intent, outcome)
        bound_logger.info("request_complete", tier=terminal.tier_used.name)
        orch._record_monitoring(request, response, routing.intent, outcome)
        schedule_reflection(orch._reflection, request, response, history, predicted_tier=routing.target_tier)

        yield await emit(
            _event(
                request.trace_id,
                StreamEventType.RESPONSE_COMPLETED,
                response=response.model_dump(),
            ),
        )
    except CancelledError:
        yield _event(
            request.trace_id,
            StreamEventType.CANCELLED,
            partial_cost=token.partial_cost_dollars,
        )
    except CircuitOpenError as exc:
        yield _event(request.trace_id, StreamEventType.ERROR, message=str(exc))
        resp = orch._error_response(request, str(exc), CostRecord())
        yield _event(request.trace_id, StreamEventType.RESPONSE_COMPLETED, response=resp.model_dump())


async def _invoke_tier_stream(
    orch: Orchestrator,
    tier: Tier,
    request: AgentRequest,
    memory_context: MemoryContext,
    token: CancellationToken,
) -> AsyncIterator[StreamEvent]:
    from strata.tiers.tier_b_small import TierBPlanner
    from strata.tiers.tier_c_full import TierCPlanner
    from strata.tiers.tier_d_reasoning import TierDPlanner

    planner: TierBPlanner | TierCPlanner | TierDPlanner | None = None
    if tier == Tier.SMALL_LLM:
        planner = orch._tier_b
    elif tier == Tier.FULL_LLM:
        planner = orch._tier_c
    elif tier == Tier.REASONING:
        planner = orch._tier_d
    if planner is not None and hasattr(planner, "plan_stream"):
        async for event in planner.plan_stream(request, memory_context, cancel=token):
            yield event
        return


async def collect_response(stream: AsyncIterator[StreamEvent]) -> AgentResponse:
    """Consume stream and return final AgentResponse."""
    response: AgentResponse | None = None
    async for event in stream:
        if event.type == StreamEventType.RESPONSE_COMPLETED:
            response = AgentResponse.model_validate(event.data["response"])
        elif event.type == StreamEventType.CANCELLED:
            trace = tier_response(
                result="Cancelled",
                confidence=0.0,
                cost_incurred=CostRecord(dollars=float(event.data.get("partial_cost", 0))),
                tier_used=Tier.INGRESS,
                trace_id=event.trace_id,
            )
            return AgentResponse(content="Cancelled", trace=trace, history=[trace])
        elif event.type == StreamEventType.ERROR:
            trace = tier_response(
                result=str(event.data.get("message", "error")),
                confidence=0.0,
                cost_incurred=CostRecord(),
                tier_used=Tier.INGRESS,
                trace_id=event.trace_id,
            )
            return AgentResponse(content=str(event.data.get("message", "error")), trace=trace)
    if response is None:
        msg = "Stream ended without response"
        raise RuntimeError(msg)
    return response
