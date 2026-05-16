"""Tracing, metrics, and structured logging for STRATA."""

from __future__ import annotations

import contextlib
import logging
import sys
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import Any

import structlog

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
tier_var: ContextVar[str | None] = ContextVar("tier", default=None)
span_id_var: ContextVar[str | None] = ContextVar("span_id", default=None)


def _safe_reset(var: ContextVar[Any], token: Token[Any]) -> None:
    """Reset a ContextVar token; ignore cross-task generator finalization."""
    # Async generators may be closed from a different asyncio Task than the one
    # that called set(); the token is then invalid in this context.
    with contextlib.suppress(ValueError):
        var.reset(token)


@asynccontextmanager
async def trace_context(
    trace_id: str,
    *,
    tenant_id: str | None = None,
) -> AsyncIterator[None]:
    """Bind trace_id for the duration of a request/stream in this task."""
    trace_token = trace_id_var.set(trace_id)
    structlog.contextvars.clear_contextvars()
    bind: dict[str, str] = {"trace_id": trace_id}
    if tenant_id is not None:
        bind["tenant_id"] = tenant_id
    structlog.contextvars.bind_contextvars(**bind)
    try:
        yield
    finally:
        _safe_reset(trace_id_var, trace_token)
        structlog.contextvars.clear_contextvars()


@dataclass
class Span:
    """Active span metadata."""

    name: str
    span_id: str
    attributes: dict[str, Any] = field(default_factory=dict)
    start_time: float = field(default_factory=time.perf_counter)
    duration_ms: float = 0.0


class MetricsRegistry:
    """In-memory metrics for MVP (Prometheus-compatible export)."""

    def __init__(self) -> None:
        self.request_count: dict[tuple[str, str, str], int] = defaultdict(int)
        self.latency_sum: dict[str, float] = defaultdict(float)
        self.latency_count: dict[str, int] = defaultdict(int)
        self.cache_hits = 0
        self.cache_misses = 0
        self.escalations: dict[tuple[str, str], int] = defaultdict(int)
        self.safety_vetoes: dict[str, int] = defaultdict(int)
        self.cost_total: dict[str, float] = defaultdict(float)

    def inc_request(self, tier: str, intent: str, outcome: str) -> None:
        self.request_count[(tier, intent, outcome)] += 1

    def observe_latency(self, tier: str, latency_ms: float) -> None:
        self.latency_sum[tier] += latency_ms
        self.latency_count[tier] += 1

    def record_cache(self, *, hit: bool) -> None:
        if hit:
            self.cache_hits += 1
        else:
            self.cache_misses += 1

    def inc_escalation(self, from_tier: str, to_tier: str) -> None:
        self.escalations[(from_tier, to_tier)] += 1

    def inc_safety_veto(self, rule: str) -> None:
        self.safety_vetoes[rule] += 1

    def inc_cost(self, tier: str, dollars: float) -> None:
        self.cost_total[tier] += dollars

    def prometheus_text(self) -> str:
        lines: list[str] = []
        for (tier, intent, outcome), count in self.request_count.items():
            metric = (
                f'strata_request_count{{tier="{tier}",intent="{intent}",'
                f'outcome="{outcome}"}} {count}'
            )
            lines.append(metric)
        for tier, total in self.latency_sum.items():
            count = self.latency_count[tier]
            lines.append(f'strata_latency_ms_sum{{tier="{tier}"}} {total}')
            lines.append(f'strata_latency_ms_count{{tier="{tier}"}} {count}')
        total_cache = self.cache_hits + self.cache_misses
        rate = self.cache_hits / total_cache if total_cache else 0.0
        lines.append(f"strata_cache_hit_rate {rate}")
        for (from_tier, to_tier), count in self.escalations.items():
            lines.append(
                f'strata_escalation_rate{{from_tier="{from_tier}",to_tier="{to_tier}"}} {count}',
            )
        for rule, count in self.safety_vetoes.items():
            lines.append(f'strata_safety_veto_count{{rule="{rule}"}} {count}')
        for tier, total in self.cost_total.items():
            lines.append(f'strata_cost_total{{tier="{tier}"}} {total}')
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
_active_spans: ContextVar[list[Span] | None] = ContextVar("active_spans", default=None)


def configure_logging(*, json_output: bool = False) -> None:
    """Configure structlog for development or production."""
    processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]
    if json_output:
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger."""
    return structlog.get_logger(name)  # type: ignore[no-any-return]


@asynccontextmanager
async def span(name: str, **attributes: Any) -> AsyncIterator[Span]:
    """Time a block and log span entry/exit with attributes."""
    span_id = str(uuid.uuid4())
    span_token: Token[str | None] = span_id_var.set(span_id)
    active = list(_active_spans.get() or [])
    record = Span(name=name, span_id=span_id, attributes=dict(attributes))
    active.append(record)
    spans_token: Token[list[Span] | None] = _active_spans.set(active)

    log = get_logger("strata.span")
    log.info("span_start", span=name, span_id=span_id, **attributes)
    start = time.perf_counter()
    try:
        yield record
    finally:
        record.duration_ms = (time.perf_counter() - start) * 1000
        log.info(
            "span_end",
            span=name,
            span_id=span_id,
            duration_ms=record.duration_ms,
            **attributes,
        )
        updated = list(_active_spans.get() or [])
        if updated:
            updated.pop()
        _safe_reset(_active_spans, spans_token)
        _safe_reset(span_id_var, span_token)


def get_active_spans() -> list[Span]:
    """Return spans active in the current context (for tests)."""
    return list(_active_spans.get() or [])
