"""Safety engine — read-only veto authority over actions and responses."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from strata.contracts import RequestContext, SafetyFlag
from strata.safety.policy import Constraint, SafetyPolicy
from strata.tools.registry import Tool


class SafetyVerdict(BaseModel):
    """Outcome of a safety evaluation."""

    allowed: bool
    veto_reasons: list[str] = Field(default_factory=list)
    flags: list[SafetyFlag] = Field(default_factory=list)
    requires_human: bool = False


class SafetyEngine:
    """Evaluates actions and responses against a declarative policy."""

    def __init__(self, policy: SafetyPolicy) -> None:
        self._policy = policy

    @property
    def policy(self) -> SafetyPolicy:
        """Read-only access to the active policy (no mutation API)."""
        return self._policy

    async def evaluate_action(
        self,
        tool: Tool,
        args: dict[str, Any],
        context: RequestContext,
    ) -> SafetyVerdict:
        """Evaluate a proposed tool invocation."""
        try:
            return self._evaluate_context(
                self._build_action_context(tool, args, context),
                context=context,
                tier_proposed=tool.meta.name,
            )
        except Exception as exc:  # noqa: BLE001 — fail-closed boundary
            return self._fail_closed_verdict(str(exc), context, tool.meta.name)

    async def evaluate_response(
        self,
        response: str,
        context: RequestContext,
    ) -> SafetyVerdict:
        """Evaluate a final model response before returning to the user."""
        try:
            return self._evaluate_context(
                self._build_response_context(response),
                context=context,
                tier_proposed="response",
            )
        except Exception as exc:  # noqa: BLE001
            return self._fail_closed_verdict(str(exc), context, "response")

    def _evaluate_context(
        self,
        match_ctx: dict[str, Any],
        *,
        context: RequestContext,
        tier_proposed: str,
    ) -> SafetyVerdict:
        verdict = SafetyVerdict(allowed=True)
        for constraint in self._policy.constraints:
            if not self._matches(constraint.when, match_ctx):
                continue
            applied = self._apply_constraint(constraint, match_ctx, context)
            verdict = self._merge_verdicts(verdict, applied)
            break  # first matching constraint wins

        if not verdict.allowed:
            self._audit_log(
                trace_id=context.trace_id,
                proposed=tier_proposed,
                constraint=verdict.veto_reasons,
                context=match_ctx,
            )
        return verdict

    def _apply_constraint(
        self,
        constraint: Constraint,
        match_ctx: dict[str, Any],
        context: RequestContext,
    ) -> SafetyVerdict:
        flag = SafetyFlag(
            rule_name=constraint.name,
            severity="block" if constraint.action == "deny" else "warning",
            message=constraint.description,
            context={"when": constraint.when, "matched": match_ctx},
        )

        if constraint.action == "deny":
            return SafetyVerdict(
                allowed=False,
                veto_reasons=[constraint.description],
                flags=[flag],
            )

        if constraint.action == "require_approval":
            requires = constraint.require or {}
            needs_human = bool(requires.get("approval.human", True))
            if needs_human and not context.approval_granted:
                return SafetyVerdict(
                    allowed=False,
                    veto_reasons=[f"{constraint.name}: human approval required"],
                    flags=[flag],
                    requires_human=True,
                )
            return SafetyVerdict(allowed=True, flags=[flag])

        # log_only
        flag.severity = "info"
        return SafetyVerdict(allowed=True, flags=[flag])

    def _matches(self, criteria: dict[str, Any], context: dict[str, Any]) -> bool:
        for key, expected in criteria.items():
            actual = self._resolve_path(key, context)
            if key.endswith("contains_pattern"):
                if actual is None:
                    return False
                if not re.search(str(expected), str(actual), re.IGNORECASE):
                    return False
                continue
            if isinstance(expected, str) and "|" in expected:
                if actual is None:
                    return False
                if not re.search(expected, str(actual), re.IGNORECASE):
                    return False
            elif actual != expected:
                return False
        return True

    def _resolve_path(self, path: str, context: dict[str, Any]) -> object | None:
        if path.startswith("response."):
            response_ctx = context.get("response", {})
            if not isinstance(response_ctx, dict):
                return None
            sub = path.removeprefix("response.")
            value: object | None = response_ctx.get(sub)
            return value

        parts = path.split(".")
        current: object = context
        for part in parts:
            if not isinstance(current, dict) or part not in current:
                return None
            current = current[part]
        return current

    def _build_action_context(
        self,
        tool: Tool,
        args: dict[str, Any],
        context: RequestContext,
    ) -> dict[str, Any]:
        return {
            "tool": {
                "name": tool.meta.name,
                "risk_class": tool.meta.risk_class.value,
                "side_effects": tool.meta.side_effects.value,
            },
            "args": args,
            "user_id": context.user_id,
            "trace_id": context.trace_id,
        }

    def _build_response_context(self, response: str) -> dict[str, Any]:
        return {
            "response": {
                "text": response,
                "contains_pattern": response,
            },
        }

    def _merge_verdicts(self, base: SafetyVerdict, other: SafetyVerdict) -> SafetyVerdict:
        return SafetyVerdict(
            allowed=base.allowed and other.allowed,
            veto_reasons=[*base.veto_reasons, *other.veto_reasons],
            flags=[*base.flags, *other.flags],
            requires_human=base.requires_human or other.requires_human,
        )

    def _fail_closed_verdict(
        self,
        error: str,
        context: RequestContext,
        proposed: str,
    ) -> SafetyVerdict:
        if not self._policy.fail_closed:
            return SafetyVerdict(allowed=True)
        verdict = SafetyVerdict(
            allowed=False,
            veto_reasons=[f"Safety engine error (fail-closed): {error}"],
            flags=[
                SafetyFlag(
                    rule_name="fail_closed",
                    severity="block",
                    message=error,
                ),
            ],
        )
        self._audit_log(
            trace_id=context.trace_id,
            proposed=proposed,
            constraint=verdict.veto_reasons,
            context={"error": error},
        )
        return verdict

    def _audit_log(
        self,
        *,
        trace_id: str,
        proposed: str,
        constraint: list[str],
        context: dict[str, Any],
    ) -> None:
        if self._policy.audit_log_path is None:
            return
        log_path = Path(self._policy.audit_log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "trace_id": trace_id,
            "proposed": proposed,
            "veto_reasons": constraint,
            "context": context,
        }
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
