"""Shared data contracts for inter-tier communication."""

from __future__ import annotations

import uuid
from enum import IntEnum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field, field_validator

T = TypeVar("T")


class Tier(IntEnum):
    """Processing tiers in the STRATA cascade."""

    INGRESS = 0
    TRIAGE = 1
    PLAYBOOK = 2
    SMALL_LLM = 3
    FULL_LLM = 4
    REASONING = 5


class CostRecord(BaseModel):
    """Aggregated cost ledger for a tier invocation or tool call."""

    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    tools_called: list[str] = Field(default_factory=list)
    dollars: float = 0.0

    def __add__(self, other: object) -> CostRecord:
        if not isinstance(other, CostRecord):
            return NotImplemented
        return CostRecord(
            tokens_in=self.tokens_in + other.tokens_in,
            tokens_out=self.tokens_out + other.tokens_out,
            latency_ms=self.latency_ms + other.latency_ms,
            tools_called=[*self.tools_called, *other.tools_called],
            dollars=self.dollars + other.dollars,
        )

    def __radd__(self, other: object) -> CostRecord:
        if other == 0:  # supports sum()
            return self
        return NotImplemented


class SafetyFlag(BaseModel):
    """A safety concern raised during processing."""

    rule_name: str
    severity: Literal["info", "warning", "block"]
    message: str
    context: dict[str, Any] = Field(default_factory=dict)


class TierResponse(BaseModel, Generic[T]):
    """Uniform response envelope returned by every tier."""

    result: T
    confidence: float
    escalate: bool = False
    escalation_reason: str | None = None
    cost_incurred: CostRecord
    cache_key: str | None = None
    safety_flags: list[SafetyFlag] = Field(default_factory=list)
    tier_used: Tier
    trace_id: str

    @field_validator("confidence")
    @classmethod
    def confidence_in_range(cls, value: float) -> float:
        if not 0.0 <= value <= 1.0:
            msg = "confidence must be between 0.0 and 1.0"
            raise ValueError(msg)
        return value


class AgentRequest(BaseModel):
    """Inbound user request to the orchestrator."""

    content: str
    user_id: str | None = None
    session_id: str | None = None
    tenant_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class AgentResponse(BaseModel):
    """Final response returned to the caller."""

    content: str
    trace: TierResponse[Any]
    history: list[TierResponse[Any]] = Field(default_factory=list)


class RoutingDecision(BaseModel):
    """Output of the triage router."""

    target_tier: Tier
    intent: str
    complexity: int
    risk: Literal["low", "medium", "high", "irreversible"]
    novelty: float
    rationale: str

    @field_validator("complexity")
    @classmethod
    def complexity_in_range(cls, value: int) -> int:
        if not 1 <= value <= 5:
            msg = "complexity must be between 1 and 5"
            raise ValueError(msg)
        return value

    @field_validator("novelty")
    @classmethod
    def novelty_in_range(cls, value: float) -> float:
        if not 0.0 <= value <= 1.0:
            msg = "novelty must be between 0.0 and 1.0"
            raise ValueError(msg)
        return value


class RequestContext(BaseModel):
    """Per-request context passed to tools and safety checks."""

    trace_id: str
    user_id: str | None = None
    session_id: str | None = None
    tenant_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    approval_granted: bool = False

    @classmethod
    def from_request(cls, request: AgentRequest) -> RequestContext:
        return cls(
            trace_id=request.trace_id,
            user_id=request.user_id,
            session_id=request.session_id,
            tenant_id=request.tenant_id,
            metadata=dict(request.metadata),
        )


def tier_response(**kwargs: Any) -> TierResponse[Any]:
    """Construct a TierResponse[Any] for use in AgentResponse."""
    return TierResponse[Any](**kwargs)


TierResponse.model_rebuild()
AgentResponse.model_rebuild()
