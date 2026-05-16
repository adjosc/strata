"""STRATA interactive CLI."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass, field
from typing import Any

from strata.contracts import AgentRequest, AgentResponse
from strata.factory import build_orchestrator
from strata.paths import STRATA_CONFIG_PATH
from strata.observability import configure_logging, get_active_spans
from strata.tiers.llm_planner_base import AnthropicMessagesClient


@dataclass
class MockUsage:
    input_tokens: int = 10
    output_tokens: int = 20


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


class MockLLMClient:
    """Deterministic mock LLM for local demos without API keys."""

    def __init__(self, response_text: str = "Mock response <confidence>0.88</confidence>") -> None:
        self._response_text = response_text
        self.calls = 0

    async def create(self, **kwargs: Any) -> MockMessage:  # noqa: ANN401
        self.calls += 1
        return MockMessage(content=[MockTextBlock(text=self._response_text)])


def format_trace(response: AgentResponse) -> str:
    """Serialize trace tree for --trace output."""
    tree = {
        "content": response.content,
        "trace": response.trace.model_dump(),
        "history": [step.model_dump() for step in response.history],
        "spans": [
            {
                "name": span.name,
                "span_id": span.span_id,
                "duration_ms": span.duration_ms,
                "attributes": span.attributes,
            }
            for span in get_active_spans()
        ],
    }
    return json.dumps(tree, indent=2, default=str)


async def run_interactive(
    *,
    config_path: str,
    mock_llm: bool,
    show_trace: bool,
    tenant_id: str | None,
) -> None:
    configure_logging(json_output=False)
    client: AnthropicMessagesClient | None = MockLLMClient() if mock_llm else None
    orchestrator = build_orchestrator(config_path=config_path, client=client)

    print("STRATA ready. Enter requests (Ctrl+C to exit).")
    while True:
        try:
            line = await asyncio.to_thread(sys.stdin.readline)
        except (KeyboardInterrupt, EOFError):
            print()
            break
        if not line:
            break
        content = line.strip()
        if not content:
            continue
        request = AgentRequest(content=content, tenant_id=tenant_id)
        response = await orchestrator.handle(request)
        if show_trace:
            print(format_trace(response))
        else:
            print(response.content)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="STRATA CLI")
    parser.add_argument("--config", default=STRATA_CONFIG_PATH)
    parser.add_argument("--mock-llm", action="store_true")
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--tenant-id", default=None)
    parser.add_argument(
        "accept_playbook",
        nargs="?",
        help="Accept playbook candidate path (playbook promotion)",
    )
    args = parser.parse_args(argv)

    if args.accept_playbook and (
        "/" in args.accept_playbook
        or "\\" in args.accept_playbook
        or args.accept_playbook.endswith(".yaml")
    ):
        from strata.jobs.playbook_promotion import accept_candidate

        target = accept_candidate(args.accept_playbook)
        print(f"Accepted playbook: {target}")
        return

    asyncio.run(
        run_interactive(
            config_path=args.config,
            mock_llm=args.mock_llm,
            show_trace=args.trace,
            tenant_id=args.tenant_id,
        ),
    )


if __name__ == "__main__":
    main()
