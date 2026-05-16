"""Real-time budget tracking and enforcement."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

WindowKind = Literal["daily", "weekly", "monthly"]


@dataclass
class BudgetLimit:
    """Budget limit for a scope."""

    amount: float
    window: WindowKind = "daily"
    soft_limit_pct: float = 0.80
    hard_limit_pct: float = 1.00


@dataclass
class BudgetCheckResult:
    """Result of a budget pre-check."""

    allowed: bool
    soft_exceeded: bool = False
    hard_exceeded: bool = False
    spent: float = 0.0
    limit: float = 0.0
    message: str = ""


@dataclass
class BudgetState:
    """Persistent spend accumulator."""

    key: str
    spent: float = 0.0
    window_start: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    audit_log: list[dict[str, Any]] = field(default_factory=list)


class BudgetTracker:
    """Tracks and enforces budgets per tenant, user, tier, etc."""

    def __init__(
        self,
        *,
        state_path: str = "data/monitoring/budgets/state.json",
        audit_path: str = "data/monitoring/budgets/audit.jsonl",
        defaults: dict[str, float] | None = None,
        soft_limit_pct: float = 0.80,
        hard_limit_pct: float = 1.00,
    ) -> None:
        self.state_path = Path(state_path)
        self.audit_path = Path(audit_path)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        self.defaults = defaults or {"daily_per_user": 1.0, "monthly_per_tenant": 1000.0}
        self.soft_limit_pct = soft_limit_pct
        self.hard_limit_pct = hard_limit_pct
        self._state: dict[str, BudgetState] = self._load()

    def _load(self) -> dict[str, BudgetState]:
        if not self.state_path.exists():
            return {}
        raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        return {k: BudgetState(**v) for k, v in raw.items()}

    def _save(self) -> None:
        payload = {k: v.__dict__ for k, v in self._state.items()}
        self.state_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _window_start(self, window: WindowKind) -> datetime:
        now = datetime.now(UTC)
        if window == "daily":
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        if window == "weekly":
            return now - timedelta(days=now.weekday())
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    def _maybe_reset(self, state: BudgetState, window: WindowKind) -> None:
        start = datetime.fromisoformat(state.window_start.replace("Z", "+00:00"))
        if start < self._window_start(window):
            state.spent = 0.0
            state.window_start = datetime.now(UTC).isoformat()

    def check(
        self,
        *,
        tenant_id: str | None,
        user_id: str | None,
        estimated_cost: float = 0.0,
    ) -> BudgetCheckResult:
        """Pre-request budget check."""
        keys: list[tuple[str, float, WindowKind]] = []
        if user_id:
            keys.append((f"user:{user_id}", self.defaults.get("daily_per_user", 1.0), "daily"))
        if tenant_id:
            keys.append(
                (f"tenant:{tenant_id}", self.defaults.get("monthly_per_tenant", 1000.0), "monthly"),
            )
        hard_exceeded = False
        soft_exceeded = False
        spent_total = 0.0
        limit_total = 0.0
        for key, limit, window in keys:
            state = self._state.setdefault(key, BudgetState(key=key))
            self._maybe_reset(state, window)
            spent_total = state.spent
            limit_total = limit
            projected = state.spent + estimated_cost
            if projected >= limit * self.hard_limit_pct:
                hard_exceeded = True
            elif projected >= limit * self.soft_limit_pct:
                soft_exceeded = True
        if hard_exceeded:
            self._audit("hard_limit", tenant_id, user_id, spent_total, limit_total)
            return BudgetCheckResult(
                allowed=False,
                hard_exceeded=True,
                soft_exceeded=True,
                spent=spent_total,
                limit=limit_total,
                message="Budget exceeded (hard limit)",
            )
        if soft_exceeded:
            self._audit("soft_limit", tenant_id, user_id, spent_total, limit_total)
        return BudgetCheckResult(
            allowed=True,
            soft_exceeded=soft_exceeded,
            spent=spent_total,
            limit=limit_total,
        )

    def record_spend(
        self,
        *,
        tenant_id: str | None,
        user_id: str | None,
        amount: float,
        tier: str | None = None,
    ) -> None:
        for key in [f"user:{user_id}" if user_id else None, f"tenant:{tenant_id}" if tenant_id else None]:
            if not key:
                continue
            state = self._state.setdefault(key, BudgetState(key=key))
            state.spent += amount
        if tier:
            tkey = f"tier:{tier}"
            state = self._state.setdefault(tkey, BudgetState(key=tkey))
            state.spent += amount
        self._save()

    def can_escalate(self, *, tenant_id: str | None, user_id: str | None, extra_cost: float) -> bool:
        """Block escalation if it would breach hard budget."""
        result = self.check(tenant_id=tenant_id, user_id=user_id, estimated_cost=extra_cost)
        return result.allowed

    def _audit(
        self,
        event: str,
        tenant_id: str | None,
        user_id: str | None,
        spent: float,
        limit: float,
    ) -> None:
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "spent": spent,
            "limit": limit,
        }
        with self.audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
