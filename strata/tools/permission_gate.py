"""Single authorization point for all tool invocations."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Any

from jsonschema import Draft202012Validator, ValidationError
from pydantic import BaseModel

from strata.contracts import RequestContext, Tier
from strata.tools.registry import RateLimit, Tool


class GateResult(BaseModel):
    """Result of a permission gate check."""

    allowed: bool
    reason: str | None = None


class PermissionGate:
    """Enforces tier permissions, rate limits, approval, and input schema."""

    def __init__(self) -> None:
        self._call_history: dict[str, deque[float]] = defaultdict(deque)

    def check(
        self,
        tool: Tool,
        args: dict[str, Any],
        tier: Tier,
        context: RequestContext,
    ) -> GateResult:
        """Authorize a proposed tool invocation."""
        meta = tool.meta

        if tier not in meta.permitted_tiers:
            return GateResult(
                allowed=False,
                reason=f"Tier {tier.name} is not permitted to call {meta.name}",
            )

        if meta.requires_approval and not context.approval_granted:
            return GateResult(
                allowed=False,
                reason=f"Tool {meta.name} requires human approval",
            )

        schema_error = self._validate_schema(args, meta.input_schema)
        if schema_error is not None:
            return GateResult(allowed=False, reason=schema_error)

        if meta.rate_limit is not None:
            rate_error = self._check_rate_limit(meta.name, meta.rate_limit)
            if rate_error is not None:
                return GateResult(allowed=False, reason=rate_error)

        return GateResult(allowed=True)

    def record_call(self, tool_name: str) -> None:
        """Record a successful tool invocation for rate limiting."""
        self._call_history[tool_name].append(time.monotonic())

    def _validate_schema(self, args: dict[str, Any], schema: dict[str, Any]) -> str | None:
        if not schema:
            return None
        try:
            Draft202012Validator(schema).validate(args)
        except ValidationError as exc:
            return f"Input schema validation failed: {exc.message}"
        return None

    def _check_rate_limit(self, tool_name: str, rate_limit: RateLimit) -> str | None:
        now = time.monotonic()
        window = float(rate_limit.window_seconds)
        max_calls = rate_limit.max_calls
        history = self._call_history[tool_name]

        while history and now - history[0] > window:
            history.popleft()

        if len(history) >= max_calls:
            return (
                f"Rate limit exceeded for {tool_name}: "
                f"{max_calls} calls per {rate_limit.window_seconds}s"
            )
        return None
