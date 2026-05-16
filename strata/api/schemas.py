"""Pydantic response models for the dashboard API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedResponse(BaseModel):
    items: list[Any]
    pagination: PaginationMeta


class TraceSummary(BaseModel):
    trace_id: str
    timestamp: str | None = None
    tenant_id: str | None = None
    user_id: str | None = None
    intent: str | None = None
    tier_used: str | None = None
    latency_ms: float = 0.0
    cost_dollars: float = 0.0
    outcome: str | None = None
    confidence: float = 0.0


class TraceDetail(BaseModel):
    trace_id: str
    input: str = ""
    response: str = ""
    history: list[dict[str, Any]] = Field(default_factory=list)
    spans: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, str] = Field(default_factory=dict)
