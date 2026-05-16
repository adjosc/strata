"""Tests for L3 episodic memory."""

from __future__ import annotations

from strata.memory.l3_episodic import EpisodicMemory


async def test_episode_write_and_query() -> None:
    memory = EpisodicMemory()
    await memory.write_episode(
        user_id="user1",
        content="Meeting with Acme Corp about contract",
        response="We discussed terms at length.",
        l2_similarity=0.2,
    )
    episodes = await memory.query(
        "Acme contract meeting",
        user_id="user1",
        top_k=1,
        threshold=0.3,
    )
    assert episodes


async def test_tenant_isolation_episodic() -> None:
    memory = EpisodicMemory()
    await memory.write_episode(
        user_id="user1",
        content="tenant a secret",
        response="a response",
        tenant_id="tenant_a",
    )
    await memory.write_episode(
        user_id="user1",
        content="tenant b secret",
        response="b response",
        tenant_id="tenant_b",
    )
    hits = await memory.query("secret", user_id="user1", threshold=0.0, tenant_id="tenant_a")
    assert all("a response" in ep.summary for ep in hits)
