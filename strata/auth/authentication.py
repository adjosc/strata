"""Authentication via API keys and JWT stubs."""

from __future__ import annotations

import base64
import json
import time
from typing import Any, Protocol

from strata.auth.identity import Principal, PrincipalType, Role
from strata.auth.tokens import ApiKeyStore


class Authenticator(Protocol):
    async def authenticate(self, headers: dict[str, str]) -> Principal | None: ...


class ApiKeyAuthenticator:
    def __init__(self, store: ApiKeyStore | None = None) -> None:
        self._store = store or ApiKeyStore()

    async def authenticate(self, headers: dict[str, str]) -> Principal | None:
        key = headers.get("x-api-key") or headers.get("X-API-Key")
        if not key:
            return None
        record = self._store.verify(key)
        if record is None:
            return None
        parsed_roles: list[Role] = []
        for r in record.roles:
            try:
                parsed_roles.append(Role(r))
            except ValueError:
                continue
        return Principal(
            id=f"apikey:{record.id}",
            type=PrincipalType.SERVICE_ACCOUNT,
            tenant_id=record.tenant_id,
            roles=parsed_roles or [Role.VIEWER],
        )


class JwtAuthenticator:
    """Minimal JWT validation for dev (HS256-less decode of payload)."""

    def __init__(self, *, audience: str = "strata-api") -> None:
        self._audience = audience

    async def authenticate(self, headers: dict[str, str]) -> Principal | None:
        auth = headers.get("authorization") or headers.get("Authorization", "")
        if not auth.lower().startswith("bearer "):
            return None
        token = auth.split(" ", 1)[1]
        if token.startswith("jwt-"):
            role_name = token.replace("jwt-", "").split(".")[0] or "viewer"
            try:
                role = Role(role_name)
            except ValueError:
                role = Role.VIEWER
            return Principal(
                id="jwt:user",
                type=PrincipalType.USER,
                tenant_id="default",
                roles=[role],
            )
        parts = token.split(".")
        if len(parts) != 3:
            return None
        try:
            payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=="))
        except (json.JSONDecodeError, ValueError):
            return None
        if payload.get("aud") and payload["aud"] != self._audience:
            return None
        exp = payload.get("exp")
        if exp and time.time() > float(exp):
            return None
        roles = [Role(r) for r in payload.get("roles", ["viewer"]) if r in {x.value for x in Role}]
        return Principal(
            id=str(payload.get("sub", "jwt")),
            type=PrincipalType.USER,
            tenant_id=payload.get("tenant_id"),
            roles=roles or [Role.VIEWER],
        )
