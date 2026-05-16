"""Shared pytest fixtures and mock LLM clients."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from strata.tools.examples import EchoTool, MockEmailTool
from strata.tools.registry import ToolRegistry


@dataclass
class MockUsage:
    input_tokens: int = 5
    output_tokens: int = 10


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockToolUse:
    type: str = "tool_use"
    id: str = "toolu_1"
    name: str = "echo"
    input: dict[str, Any] = field(default_factory=dict)


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


class MockAnthropicClient:
    """Shared mock Anthropic client for orchestrator and tier tests."""

    def __init__(
        self,
        responses: list[MockMessage] | None = None,
        *,
        default_text: str = "Mock response <confidence>0.88</confidence>",
    ) -> None:
        self._responses = responses or [MockMessage(content=[MockTextBlock(text=default_text)])]
        self.calls = 0

    async def create(self, **kwargs: Any) -> MockMessage:  # noqa: ANN401
        message = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        return message


@pytest.fixture
def tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(EchoTool())
    registry.register(MockEmailTool())
    return registry


@pytest.fixture
def mock_llm_client() -> MockAnthropicClient:
    return MockAnthropicClient()


@pytest.fixture
def mock_orchestrator(mock_llm_client: MockAnthropicClient):
    from strata.factory import build_orchestrator

    return build_orchestrator(client=mock_llm_client)
