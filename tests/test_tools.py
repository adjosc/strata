"""Tests for tool registry and permission gate."""

from __future__ import annotations

import time

from strata.contracts import RequestContext, Tier
from strata.tools.examples import EchoTool, MockEmailTool
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import RateLimit, ToolRegistry


def test_registry_register_get_list_for_tier(tool_registry: ToolRegistry) -> None:
    echo = tool_registry.get("echo")
    assert echo.meta.name == "echo"
    playbook_tools = tool_registry.list_for_tier(Tier.PLAYBOOK)
    assert {t.meta.name for t in playbook_tools} == {"echo"}


def test_permission_gate_denies_unauthorized_tier() -> None:
    gate = PermissionGate()
    tool = MockEmailTool()
    context = RequestContext(trace_id="t1", approval_granted=True)
    result = gate.check(
        tool,
        {"to": "a@b.com", "subject": "hi", "body": "hello"},
        Tier.PLAYBOOK,
        context,
    )
    assert not result.allowed
    assert result.reason is not None
    assert "not permitted" in result.reason


def test_permission_gate_requires_approval() -> None:
    gate = PermissionGate()
    tool = MockEmailTool()
    context = RequestContext(trace_id="t1", approval_granted=False)
    result = gate.check(
        tool,
        {"to": "a@b.com", "subject": "hi", "body": "hello"},
        Tier.FULL_LLM,
        context,
    )
    assert not result.allowed
    assert "approval" in (result.reason or "").lower()


def test_permission_gate_schema_validation() -> None:
    gate = PermissionGate()
    tool = EchoTool()
    context = RequestContext(trace_id="t1")
    result = gate.check(tool, {}, Tier.PLAYBOOK, context)
    assert not result.allowed
    assert "schema" in (result.reason or "").lower()


def test_permission_gate_rate_limit_enforcement() -> None:
    gate = PermissionGate()
    tool = MockEmailTool()
    context = RequestContext(trace_id="t1", approval_granted=True)

    for _ in range(5):
        result = gate.check(
            tool,
            {"to": "a@b.com", "subject": "hi", "body": "hello"},
            Tier.FULL_LLM,
            context,
        )
        assert result.allowed
        gate.record_call(tool.meta.name)

    sixth = gate.check(
        tool,
        {"to": "a@b.com", "subject": "hi", "body": "hello"},
        Tier.FULL_LLM,
        context,
    )
    assert not sixth.allowed
    assert "Rate limit" in (sixth.reason or "")


def test_rate_limit_window_slides() -> None:
    gate = PermissionGate()
    tool = EchoTool()
    tool.meta.rate_limit = RateLimit(window_seconds=1, max_calls=2)
    context = RequestContext(trace_id="t1")

    stale = time.monotonic() - 10.0
    gate._call_history["echo"].extend([stale, stale])
    blocked = gate.check(tool, {"message": "x"}, Tier.PLAYBOOK, context)
    assert blocked.allowed

    now = time.monotonic()
    gate._call_history["echo"].clear()
    gate._call_history["echo"].extend([now, now])
    denied = gate.check(tool, {"message": "x"}, Tier.PLAYBOOK, context)
    assert not denied.allowed
