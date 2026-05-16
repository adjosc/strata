"""Stream event types for SSE/WebSocket agent protocols."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class StreamEventType(StrEnum):
    REQUEST_RECEIVED = "request.received"
    ROUTING_DECISION = "routing.decision"
    TIER_ENTERED = "tier.entered"
    MEMORY_GATHERED = "memory.gathered"
    PLAN_STEP = "plan.step"
    TOOL_CALL_STARTED = "tool.call.started"
    TOOL_CALL_COMPLETED = "tool.call.completed"
    SAFETY_CHECKED = "safety.checked"
    SAFETY_VETOED = "safety.vetoed"
    RESPONSE_TOKEN = "response.token"
    RESPONSE_PARTIAL = "response.partial"
    TIER_ESCALATING = "tier.escalating"
    RESPONSE_COMPLETED = "response.completed"
    ERROR = "error"
    CANCELLED = "cancelled"
    RESILIENCE = "resilience.event"


COARSE_EVENTS = frozenset(
    {
        StreamEventType.REQUEST_RECEIVED,
        StreamEventType.ROUTING_DECISION,
        StreamEventType.TIER_ENTERED,
        StreamEventType.TOOL_CALL_STARTED,
        StreamEventType.TOOL_CALL_COMPLETED,
        StreamEventType.TIER_ESCALATING,
        StreamEventType.RESPONSE_COMPLETED,
        StreamEventType.ERROR,
        StreamEventType.CANCELLED,
        StreamEventType.SAFETY_VETOED,
    },
)


class StreamEvent(BaseModel):
    """Single event in an agent response stream."""

    type: StreamEventType
    trace_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    timestamp_ms: float | None = None

    def is_coarse(self) -> bool:
        return self.type in COARSE_EVENTS

    def to_sse(self) -> str:
        import json

        payload = self.model_dump(mode="json")
        return f"event: {self.type}\ndata: {json.dumps(payload)}\n\n"
