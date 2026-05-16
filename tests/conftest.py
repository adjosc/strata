"""Shared pytest fixtures."""

from __future__ import annotations

import pytest

from strata.tools.examples import EchoTool, MockEmailTool
from strata.tools.registry import ToolRegistry


@pytest.fixture
def tool_registry() -> ToolRegistry:
    """Registry pre-loaded with example tools."""
    registry = ToolRegistry()
    registry.register(EchoTool())
    registry.register(MockEmailTool())
    return registry
