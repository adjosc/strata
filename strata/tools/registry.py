"""Tool registry with metadata for cost, risk, and tier permissions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from strata.contracts import CostRecord, Tier


class SideEffectClass(StrEnum):
    """Classification of side effects for a tool invocation."""

    NONE = "NONE"
    READ = "READ"
    WRITE = "WRITE"
    EXTERNAL = "EXTERNAL"


class RiskClass(StrEnum):
    """Risk classification governing approval and safety rules."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    IRREVERSIBLE = "IRREVERSIBLE"


class RateLimit(BaseModel):
    """Sliding-window rate limit for tool invocations."""

    window_seconds: int
    max_calls: int


class ToolMeta(BaseModel):
    """Declarative metadata describing a registered tool."""

    name: str
    description: str
    cost_estimate: CostRecord
    side_effects: SideEffectClass
    risk_class: RiskClass
    idempotent: bool
    requires_approval: bool = False
    permitted_tiers: set[Tier]
    rate_limit: RateLimit | None = None
    input_schema: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """Outcome of a single tool execution."""

    success: bool
    output: Any
    error: str | None = None
    cost: CostRecord = Field(default_factory=CostRecord)


class Tool(ABC):
    """Abstract tool invoked by planners after permission checks."""

    meta: ToolMeta

    @abstractmethod
    async def execute(self, **kwargs: Any) -> ToolResult:
        """Run the tool with keyword arguments matching input_schema."""


class ToolRegistry:
    """Central registry of tools available to planners."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a tool by its metadata name."""
        self._tools[tool.meta.name] = tool

    def get(self, name: str) -> Tool:
        """Return a tool by name."""
        if name not in self._tools:
            msg = f"Tool not found: {name}"
            raise KeyError(msg)
        return self._tools[name]

    def list_for_tier(self, tier: Tier) -> list[Tool]:
        """Return tools permitted for the given tier."""
        return [tool for tool in self._tools.values() if tier in tool.meta.permitted_tiers]

    def all(self) -> list[Tool]:
        """Return all registered tools."""
        return list(self._tools.values())
