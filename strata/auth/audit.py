"""Structured audit logging."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from strata.auth.identity import Principal
from strata.auth.redaction import redact_dict


class AuditEvent(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    principal_id: str
    principal_type: str
    tenant_id: str | None = None
    action: str
    resource: dict[str, Any] = Field(default_factory=dict)
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any] | None = None
    source_ip: str = ""
    user_agent: str = ""
    trace_id: str = ""
    outcome: Literal["success", "denied", "error"] = "success"


class AuditLogger:
    def __init__(self, path: str = "data/auth/audit.jsonl", *, pii_redaction: bool = True) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._pii_redaction = pii_redaction

    def log(self, event: AuditEvent) -> None:
        payload = event.model_dump(mode="json")
        if self._pii_redaction:
            payload = redact_dict(payload)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, default=str) + "\n")

    def log_principal(
        self,
        principal: Principal,
        action: str,
        *,
        resource: dict[str, Any] | None = None,
        outcome: Literal["success", "denied", "error"] = "success",
        source_ip: str = "",
        trace_id: str = "",
    ) -> None:
        self.log(
            AuditEvent(
                principal_id=principal.id,
                principal_type=principal.type.value,
                tenant_id=principal.tenant_id,
                action=action,
                resource=resource or {},
                outcome=outcome,
                source_ip=source_ip,
                trace_id=trace_id,
            ),
        )

    def search(self, *, limit: int = 100) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        lines = self._path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines[-limit:] if line.strip()]
