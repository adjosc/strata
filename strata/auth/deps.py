"""FastAPI dependencies for central RBAC (replaces strata.api.auth)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import cast

from fastapi import Depends, HTTPException, Request, status

from strata.auth.audit import AuditLogger
from strata.auth.authorization import AuthorizationService
from strata.auth.identity import Principal, Role

_authz = AuthorizationService()
_audit = AuditLogger()


def get_audit_logger() -> AuditLogger:
    return _audit


async def get_principal(request: Request) -> Principal:
    """Return authenticated principal set by AuthMiddleware."""
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        )
    return cast(Principal, principal)


async def require_editor(principal: Principal = Depends(get_principal)) -> Principal:
    """Require editor, approver, admin, or super_admin role."""
    if principal.has_role(Role.EDITOR) or principal.has_role(Role.APPROVER):
        return principal
    if principal.has_role(Role.ADMIN) or principal.has_role(Role.SUPER_ADMIN):
        return principal
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Write access required",
    )


def require_permission(
    permission: str,
) -> Callable[..., Awaitable[Principal]]:
    """Dependency factory for a specific permission string."""

    async def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        try:
            _authz.require(principal, permission)
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        return principal

    return _dep
