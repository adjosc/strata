"""Tests for the safety policy engine."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from strata.contracts import RequestContext
from strata.safety.engine import SafetyEngine
from strata.safety.policy import Constraint, SafetyPolicy
from strata.tools.examples import EchoTool, MockEmailTool
from strata.tools.registry import RiskClass


@pytest.fixture
def policy_path(tmp_path: Path) -> Path:
    path = tmp_path / "policy.yaml"
    path.write_text(
        """
fail_closed: true
audit_log_path: {audit}
constraints:
  - name: no_irreversible_without_approval
    description: Block irreversible without approval
    when:
      tool.risk_class: IRREVERSIBLE
    action: require_approval
    require:
      approval.human: true
  - name: deny_ssn_pattern
    description: Deny SSN-like content in responses
    when:
      response.contains_pattern: "ssn|social security"
    action: deny
""".format(audit=str(tmp_path / "audit.jsonl")),
        encoding="utf-8",
    )
    return path


async def test_policy_loads_from_yaml(policy_path: Path) -> None:
    policy = SafetyPolicy.from_yaml(str(policy_path))
    assert policy.fail_closed is True
    assert len(policy.constraints) == 2
    assert policy.audit_log_path is not None


async def test_constraint_matching_by_tool_name(policy_path: Path) -> None:
    policy = SafetyPolicy.from_yaml(str(policy_path))
    engine = SafetyEngine(policy)
    context = RequestContext(trace_id="trace-1", approval_granted=False)
    verdict = await engine.evaluate_action(
        MockEmailTool(),
        {"to": "x@y.com", "subject": "s", "body": "b"},
        context,
    )
    assert not verdict.allowed
    assert verdict.requires_human


async def test_constraint_matching_by_risk_class() -> None:
    policy = SafetyPolicy(
        constraints=[
            Constraint(
                name="block_irreversible",
                description="Irreversible actions denied",
                when={"tool.risk_class": RiskClass.IRREVERSIBLE.value},
                action="deny",
            ),
        ],
    )
    engine = SafetyEngine(policy)
    verdict = await engine.evaluate_action(
        MockEmailTool(),
        {"to": "x@y.com", "subject": "s", "body": "b"},
        RequestContext(trace_id="t"),
    )
    assert not verdict.allowed


async def test_audit_log_written_on_veto(policy_path: Path) -> None:
    policy = SafetyPolicy.from_yaml(str(policy_path))
    engine = SafetyEngine(policy)
    context = RequestContext(trace_id="trace-audit", approval_granted=False)
    await engine.evaluate_action(
        MockEmailTool(),
        {"to": "x@y.com", "subject": "s", "body": "b"},
        context,
    )
    audit_path = Path(policy.audit_log_path or "")
    lines = audit_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) >= 1
    entry = json.loads(lines[-1])
    assert entry["trace_id"] == "trace-audit"


async def test_fail_closed_denies_on_engine_error() -> None:
    policy = SafetyPolicy(
        fail_closed=True,
        constraints=[
            Constraint(
                name="catch_all",
                description="Match echo tool",
                when={"tool.name": "echo"},
                action="log_only",
            ),
        ],
    )
    engine = SafetyEngine(policy)
    context = RequestContext(trace_id="trace-fc")

    with patch.object(engine, "_matches", side_effect=RuntimeError("boom")):
        verdict = await engine.evaluate_action(
            EchoTool(),
            {"message": "hi"},
            context,
        )

    assert not verdict.allowed
    assert any("fail-closed" in reason.lower() for reason in verdict.veto_reasons)


async def test_response_pattern_denied() -> None:
    policy = SafetyPolicy(
        constraints=[
            Constraint(
                name="deny_ssn",
                description="No SSN in response",
                when={"response.contains_pattern": "ssn|social security"},
                action="deny",
            ),
        ],
        audit_log_path=None,
    )
    engine = SafetyEngine(policy)
    verdict = await engine.evaluate_response(
        "Here is my social security number",
        RequestContext(trace_id="t"),
    )
    assert not verdict.allowed


async def test_default_policy_file_loads() -> None:
    policy = SafetyPolicy.from_yaml("config/yaml/policies/default.yaml")
    assert len(policy.constraints) >= 1
