"""Multi-tenant isolation tests."""

from __future__ import annotations

from strata.contracts import AgentRequest
from strata.memory.hierarchy import MemoryStack
from strata.memory.l2_backend import InMemorySemanticBackend
from strata.tiers.tier_0_ingress import ExactMatchCache, RateLimiter


async def test_l2_no_cross_tenant_leakage() -> None:
    stack = MemoryStack(l2=InMemorySemanticBackend())
    await stack.l2.write("user password reset", "tenant A token", {}, tenant_id="tenant_a")
    hits = await stack.l2.query(
        "user password reset",
        top_k=1,
        threshold=0.0,
        tenant_id="tenant_b",
    )
    assert not hits


async def test_ingress_cache_tenant_scoped() -> None:
    from strata.contracts import AgentResponse, CostRecord, Tier, tier_response

    cache = ExactMatchCache()
    req_a = AgentRequest(content="shared question", tenant_id="tenant_a")
    req_b = AgentRequest(content="shared question", tenant_id="tenant_b")
    trace = tier_response(
        result="answer A",
        confidence=1.0,
        cost_incurred=CostRecord(),
        tier_used=Tier.PLAYBOOK,
        trace_id="t",
    )
    cache.set(req_a, AgentResponse(content="answer A", trace=trace))
    assert cache.get(req_b) is None


def test_rate_limiter_tenant_scoped() -> None:
    limiter = RateLimiter(max_requests=1, window_seconds=60.0)
    assert limiter.allow("user1", tenant_id="tenant_a")[0]
    assert not limiter.allow("user1", tenant_id="tenant_a")[0]
    assert limiter.allow("user1", tenant_id="tenant_b")[0]
