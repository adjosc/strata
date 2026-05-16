"""Authentication and authorization tests."""

from __future__ import annotations

import base64
import json
import time

import pytest

from strata.auth.audit import AuditLogger, AuditEvent
from strata.auth.authentication import ApiKeyAuthenticator, JwtAuthenticator
from strata.auth.authorization import AuthorizationService
from strata.auth.identity import Principal, PrincipalType, Role
from strata.auth.redaction import redact_text
from strata.auth.tokens import ApiKeyStore


@pytest.mark.asyncio
async def test_api_key_verify(tmp_path) -> None:
    store = ApiKeyStore(str(tmp_path / "keys.json"))
    record, plaintext = store.generate("test", "tenant-a", ["editor"])
    assert store.verify(plaintext) is not None
    assert store.verify("wrong") is None


@pytest.mark.asyncio
async def test_jwt_expiration() -> None:
    auth = JwtAuthenticator(audience="strata-api")
    payload = {"sub": "u1", "aud": "strata-api", "exp": time.time() - 10, "roles": ["viewer"]}
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    token = f"hdr.{body}.sig"
    assert await auth.authenticate({"authorization": f"Bearer {token}"}) is None


def test_rbac_viewer_cannot_write() -> None:
    authz = AuthorizationService()
    viewer = Principal(id="v", type=PrincipalType.USER, tenant_id="t1", roles=[Role.VIEWER])
    assert authz.is_authorized(viewer, "traces:read")
    assert not authz.is_authorized(viewer, "policies:write")


def test_tenant_isolation() -> None:
    authz = AuthorizationService()
    user = Principal(id="u", type=PrincipalType.USER, tenant_id="t1", roles=[Role.EDITOR])
    assert authz.is_authorized(user, "traces:read", resource_tenant_id="t1")
    assert not authz.is_authorized(user, "traces:read", resource_tenant_id="t2")


def test_pii_redaction() -> None:
    text = "Contact user@example.com or 555-123-4567"
    redacted = redact_text(text)
    assert "user@example.com" not in redacted
    assert "[REDACTED_EMAIL]" in redacted


def test_token_rotation(tmp_path) -> None:
    store = ApiKeyStore(str(tmp_path / "keys.json"))
    record, plain = store.generate("k", "t", ["admin"])
    assert store.verify(plain) is not None
    store.rotate(record.id)
    assert store.verify(plain) is None


def test_audit_log(tmp_path) -> None:
    logger = AuditLogger(str(tmp_path / "audit.jsonl"))
    logger.log(
        AuditEvent(
            principal_id="u1",
            principal_type="user",
            action="policy.update",
            outcome="success",
        ),
    )
    entries = logger.search()
    assert len(entries) == 1
