"""FastAPI authentication middleware."""

from __future__ import annotations

import os
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from strata.auth.audit import AuditLogger
from strata.auth.authentication import ApiKeyAuthenticator, JwtAuthenticator
from strata.auth.authorization import AuthorizationService
from strata.auth.identity import Principal, PrincipalType, Role

WHITELIST = {"/healthz", "/readyz", "/degradedz", "/docs", "/openapi.json", "/redoc"}


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: object,
        *,
        audit: AuditLogger | None = None,
        authz: AuthorizationService | None = None,
        dev_allow_anonymous_read: bool | None = None,
    ) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._api_key = ApiKeyAuthenticator()
        self._jwt = JwtAuthenticator()
        self._audit = audit or AuditLogger()
        self._authz = authz or AuthorizationService()
        self._dev = dev_allow_anonymous_read
        if self._dev is None:
            self._dev = os.environ.get("STRATA_API_DEV", "false").lower() == "true"

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        path = request.url.path
        if path in WHITELIST or path.startswith("/docs"):
            return await call_next(request)

        headers = {k.lower(): v for k, v in request.headers.items()}
        principal = await self._api_key.authenticate(headers)
        if principal is None:
            principal = await self._jwt.authenticate(headers)

        if principal is None and self._dev and request.method == "GET":
            principal = Principal(
                id="anonymous",
                type=PrincipalType.ANONYMOUS,
                tenant_id="default",
                roles=[Role.VIEWER],
            )

        if principal is None:
            self._audit.log_principal(
                Principal(id="unknown", type=PrincipalType.ANONYMOUS),
                "auth.denied",
                outcome="denied",
                source_ip=request.client.host if request.client else "",
            )
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

        request.state.principal = principal
        response = await call_next(request)
        if request.method in ("POST", "PUT", "DELETE", "PATCH"):
            self._audit.log_principal(
                principal,
                f"http.{request.method.lower()}.{path}",
                outcome="success" if response.status_code < 400 else "error",
                source_ip=request.client.host if request.client else "",
            )
        return response
