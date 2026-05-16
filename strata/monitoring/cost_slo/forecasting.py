"""Cost forecasting with seasonal adjustment."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any


@dataclass
class CostForecast:
    """Projected spend."""

    scope: str
    daily_rate: float
    monthly_projection: float
    days_remaining_in_month: int
    exceeds_budget: bool
    budget_limit: float


class CostForecaster:
    """Linear + seasonal cost projection."""

    def __init__(self, *, monthly_budget: float = 1000.0) -> None:
        self.monthly_budget = monthly_budget

    def forecast(
        self,
        samples: list[dict[str, Any]],
        *,
        scope: str = "global",
    ) -> CostForecast:
        if not samples:
            return CostForecast(
                scope=scope,
                daily_rate=0.0,
                monthly_projection=0.0,
                days_remaining_in_month=30,
                exceeds_budget=False,
                budget_limit=self.monthly_budget,
            )
        now = datetime.now(UTC)
        cutoff = now - timedelta(days=7)
        recent: list[float] = []
        for row in samples:
            ts = datetime.fromisoformat(str(row.get("timestamp", now.isoformat())).replace("Z", "+00:00"))
            if ts >= cutoff:
                recent.append(float(row.get("cost_dollars", 0.0)))
        daily_rate = sum(recent) / max(1, len(recent)) * (len(recent) / 7.0) if recent else 0.0
        days_in_month = 30
        day_of_month = now.day
        days_remaining = max(1, days_in_month - day_of_month)
        month_to_date = daily_rate * day_of_month
        monthly_projection = month_to_date + daily_rate * days_remaining
        return CostForecast(
            scope=scope,
            daily_rate=daily_rate,
            monthly_projection=monthly_projection,
            days_remaining_in_month=days_remaining,
            exceeds_budget=monthly_projection > self.monthly_budget,
            budget_limit=self.monthly_budget,
        )
