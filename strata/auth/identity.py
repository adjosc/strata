"""Principal identity model."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class PrincipalType(StrEnum):
    USER = "user"
    SERVICE_ACCOUNT = "service_account"
    ANONYMOUS = "anonymous"


class Role(StrEnum):
    VIEWER = "viewer"
    EDITOR = "editor"
    APPROVER = "approver"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class Principal(BaseModel):
    id: str
    type: PrincipalType
    tenant_id: str | None = None
    roles: list[Role] = Field(default_factory=list)
    attributes: dict[str, Any] = Field(default_factory=dict)
    authenticated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def has_role(self, role: Role) -> bool:
        return role in self.roles or Role.SUPER_ADMIN in self.roles
