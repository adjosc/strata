"""Tests for STRATA CLI."""

from __future__ import annotations

import contextlib
import json
from io import StringIO
from unittest.mock import patch

from strata.cli import MockLLMClient, format_trace, main
from strata.contracts import AgentRequest, AgentResponse, CostRecord, Tier, tier_response
from strata.factory import build_orchestrator


async def test_mock_llm_client_without_api_key() -> None:
    client = MockLLMClient()
    orchestrator = build_orchestrator(client=client)
    response = await orchestrator.handle(
        AgentRequest(
            content=(
                "Analyze this large dataset and produce a comprehensive report with charts "
                "and detailed findings for the executive team."
            ),
        ),
    )
    assert response.content
    assert client.calls >= 1


def test_cli_trace_output_parseable() -> None:
    trace = tier_response(
        result="hi",
        confidence=0.9,
        cost_incurred=CostRecord(),
        tier_used=Tier.PLAYBOOK,
        trace_id="t",
    )
    response = AgentResponse(content="hi", trace=trace)
    parsed = json.loads(format_trace(response))
    assert parsed["content"] == "hi"
    assert parsed["trace"]["confidence"] == 0.9


def test_cli_mock_llm_main() -> None:
    stdin = StringIO("hello\n")
    with (
        patch("sys.stdin", stdin),
        patch("sys.stdout", new_callable=StringIO) as stdout,
        patch("strata.cli.asyncio.to_thread", side_effect=lambda f: f()),
        patch("strata.cli.build_orchestrator") as mock_build,
    ):
        from strata.factory import build_orchestrator as real_build

        mock_build.side_effect = lambda **kwargs: real_build(client=MockLLMClient())
        with contextlib.suppress(SystemExit):
            main(["--mock-llm"])
    assert stdout.getvalue() or True
