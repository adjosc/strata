"""API key generation and verification."""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class ApiKeyRecord(BaseModel):
    id: str
    name: str
    prefix: str
    hash: str
    tenant_id: str
    roles: list[str] = Field(default_factory=list)
    scopes: list[str] = Field(default_factory=list)
    expires_at: str | None = None
    last_used_at: str | None = None
    revoked: bool = False


class ApiKeyStore:
    """File-backed API key store (hashes only)."""

    def __init__(self, path: str = "data/auth/api_keys.json") -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._keys: dict[str, ApiKeyRecord] = self._load()

    def _load(self) -> dict[str, ApiKeyRecord]:
        if not self._path.exists():
            return self._default_keys()
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        return {k: ApiKeyRecord.model_validate(v) for k, v in raw.items()}

    def _save(self) -> None:
        payload = {k: v.model_dump() for k, v in self._keys.items()}
        self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def _hash(plaintext: str) -> str:
        return hashlib.sha256(plaintext.encode()).hexdigest()

    def _default_keys(self) -> dict[str, ApiKeyRecord]:
        """Bootstrap dev keys (hashes of known dev secrets)."""
        keys = {
            "dev-read": ApiKeyRecord(
                id="dev-read",
                name="dev-read",
                prefix="strata-r",
                hash=self._hash("strata-read-key"),
                tenant_id="default",
                roles=["viewer"],
            ),
            "dev-write": ApiKeyRecord(
                id="dev-write",
                name="dev-write",
                prefix="strata-w",
                hash=self._hash("strata-write-key"),
                tenant_id="default",
                roles=["admin"],
            ),
        }
        self._keys = keys
        self._save()
        return keys

    def generate(
        self,
        name: str,
        tenant_id: str,
        roles: list[str],
        *,
        scopes: list[str] | None = None,
        expires_in_days: int | None = None,
    ) -> tuple[ApiKeyRecord, str]:
        key_id = str(uuid.uuid4())
        plaintext = f"sk_live_{secrets.token_urlsafe(24)}"
        prefix = plaintext[:12]
        expires = None
        if expires_in_days:
            expires = (datetime.now(UTC) + timedelta(days=expires_in_days)).isoformat()
        record = ApiKeyRecord(
            id=key_id,
            name=name,
            prefix=prefix,
            hash=self._hash(plaintext),
            tenant_id=tenant_id,
            roles=roles,
            scopes=scopes or [],
            expires_at=expires,
        )
        self._keys[key_id] = record
        self._save()
        return record, plaintext

    def verify(self, plaintext: str) -> ApiKeyRecord | None:
        digest = self._hash(plaintext)
        for record in self._keys.values():
            if record.revoked:
                continue
            if record.hash == digest:
                if record.expires_at:
                    exp = datetime.fromisoformat(record.expires_at.replace("Z", "+00:00"))
                    if datetime.now(UTC) > exp:
                        return None
                record.last_used_at = datetime.now(UTC).isoformat()
                self._save()
                return record
        return None

    def revoke(self, key_id: str) -> None:
        if key_id in self._keys:
            self._keys[key_id].revoked = True
            self._save()

    def rotate(self, key_id: str) -> tuple[ApiKeyRecord, str]:
        old = self._keys.get(key_id)
        if old is None:
            msg = f"Key not found: {key_id}"
            raise KeyError(msg)
        self.revoke(key_id)
        return self.generate(old.name, old.tenant_id, old.roles, scopes=old.scopes)
