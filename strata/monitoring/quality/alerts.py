"""Alert routing for quality regressions."""

from __future__ import annotations

import hashlib
import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from strata.monitoring.quality.detectors import RegressionAlert, Severity

SeverityLevel = Severity


class AlertChannel(ABC):
    """Protocol for alert delivery."""

    @abstractmethod
    async def send(self, alert: RegressionAlert) -> None:
        ...


@dataclass
class MockAlertChannel(AlertChannel):
    """Test transport that records sent alerts."""

    sent: list[RegressionAlert] = field(default_factory=list)

    async def send(self, alert: RegressionAlert) -> None:
        self.sent.append(alert)


@dataclass
class LogChannel(AlertChannel):
    """Log-only alert channel."""

    async def send(self, alert: RegressionAlert) -> None:
        print(json.dumps({"alert": alert.model_dump()}, default=str))


@dataclass
class WebhookChannel(AlertChannel):
    """Generic HTTP POST webhook (stub without network in tests)."""

    url: str
    _calls: list[dict[str, Any]] = field(default_factory=list)

    async def send(self, alert: RegressionAlert) -> None:
        self._calls.append({"url": self.url, "body": alert.model_dump()})


class SlackChannel(WebhookChannel):
    """Slack webhook channel."""

    def __init__(self, webhook_url: str) -> None:
        super().__init__(url=webhook_url)


class PagerDutyChannel(WebhookChannel):
    """PagerDuty events API channel."""

    def __init__(self, routing_key: str) -> None:
        super().__init__(url=f"https://events.pagerduty.com/v2/enqueue/{routing_key}")


class EmailChannel(AlertChannel):
    """SMTP email channel (stub)."""

    def __init__(self, smtp_host: str, recipients: list[str]) -> None:
        self.smtp_host = smtp_host
        self.recipients = recipients
        self.sent: list[RegressionAlert] = []

    async def send(self, alert: RegressionAlert) -> None:
        self.sent.append(alert)


class AlertRouter:
    """Routes alerts by severity with deduplication."""

    def __init__(
        self,
        *,
        channels_by_severity: dict[str, list[AlertChannel]] | None = None,
        dedup_window_seconds: int = 300,
    ) -> None:
        self.channels_by_severity = channels_by_severity or {
            "critical": [],
            "high": [],
            "medium": [],
            "low": [LogChannel()],
        }
        self.dedup_window_seconds = dedup_window_seconds
        self._recent: dict[str, float] = {}

    def _dedup_key(self, alert: RegressionAlert) -> str:
        raw = f"{alert.alert_type}:{alert.message}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def should_send(self, alert: RegressionAlert) -> bool:
        key = self._dedup_key(alert)
        now = time.time()
        last = self._recent.get(key)
        if last is not None and now - last < self.dedup_window_seconds:
            return False
        self._recent[key] = now
        return True

    async def route(self, alerts: list[RegressionAlert]) -> list[RegressionAlert]:
        sent: list[RegressionAlert] = []
        for alert in alerts:
            if not self.should_send(alert):
                continue
            channels = self.channels_by_severity.get(alert.severity, [])
            if alert.severity == "low" and not channels:
                continue
            for channel in channels:
                await channel.send(alert)
            sent.append(alert)
        return sent

    async def maybe_trigger_rollback(self, alerts: list[RegressionAlert], *, auto_rollback: bool = False) -> bool:
        """Trigger canary rollback on critical deployment regressions."""
        critical = [a for a in alerts if a.severity == "critical" and a.alert_type == "accuracy_drop"]
        if not critical or not auto_rollback:
            return False
        from strata.training.distillation.deploy import CanaryDeployer

        deployer = CanaryDeployer()
        deployer.rollback("candidate")
        return True
