"""API authentication (API keys and JWT)."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

Role = Literal["read", "write", "admin"]

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_bearer = HTTPBearer(auto_error=False)

AUDIT_PATH = Path("data/api/audit.jsonl")


@dataclass
class AuthContext:
    identity: str
    role: Role


def _load_api_keys() -> dict[str, Role]:
    """Load API keys from env or defaults for dev."""
    keys: dict[str, Role] = {}
    read_key = os.environ.get("STRATA_API_KEY_READ", "strata-read-key")
    write_key = os.environ.get("STRATA_API_KEY_WRITE", "strata-write-key")
    keys[read_key] = "read"
    keys[write_key] = "admin"
    custom = os.environ.get("STRATA_API_KEYS_JSON")
    if custom:
        parsed = json.loads(custom)
        if isinstance(parsed, dict):
            for key, role in parsed.items():
                if role in ("read", "write", "admin"):
                    keys[str(key)] = role  # type: ignore[assignment]
    return keys


def log_audit(identity: str, action: str, target: str, *, detail: dict | None = None) -> None:
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": time.time(),
        "identity": identity,
        "action": action,
        "target": target,
        "detail": detail or {},
    }
    with AUDIT_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


async def get_auth_context(
    request: Request,
    api_key: str | None = Depends(_api_key_header),
    bearer: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> AuthContext:
    """Resolve auth from API key or JWT bearer."""
    dev_mode = os.environ.get("STRATA_API_DEV", "true").lower() == "true"
    keys = _load_api_keys()

    if api_key and api_key in keys:
        return AuthContext(identity=f"apikey:{api_key[:8]}", role=keys[api_key])

    if bearer and bearer.credentials:
        # Stub JWT: accept "jwt-read" / "jwt-write" tokens in dev
        token = bearer.credentials
        if token.startswith("jwt-write"):
            return AuthContext(identity="jwt:user", role="write")
        if token.startswith("jwt-"):
            return AuthContext(identity="jwt:user", role="read")

    if dev_mode and request.method == "GET":
        return AuthContext(identity="dev-anonymous", role="read")

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


async def require_write(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
    if auth.role not in ("write", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access required")
    return auth
