"""RBAC authorization."""

from __future__ import annotations

from dataclasses import dataclass, field

from strata.auth.identity import Principal, Role

BUILTIN_ROLES: dict[Role, set[str]] = {
    Role.VIEWER: {
        "traces:read",
        "metrics:read",
        "policies:read",
        "playbooks:read",
        "models:read",
        "config:read",
        "jobs:read",
        "webhooks:read",
    },
    Role.EDITOR: {
        "traces:read",
        "metrics:read",
        "policies:read",
        "policies:write",
        "playbooks:read",
        "playbooks:write",
        "models:read",
        "config:read",
        "config:write",
        "jobs:read",
        "jobs:write",
    },
    Role.APPROVER: {
        "policies:approve",
        "playbooks:approve",
        "models:promote",
        "config:deploy",
    },
    Role.ADMIN: {
        "tenants:admin",
        "webhooks:write",
        "audit:read",
        "models:promote",
        "jobs:write",
        "policies:approve",
        "playbooks:approve",
        "config:deploy",
    },
    Role.SUPER_ADMIN: {"*"},
}


@dataclass
class AuthorizationService:
    custom_roles: dict[str, set[str]] = field(default_factory=dict)

    def permissions_for(self, principal: Principal) -> set[str]:
        perms: set[str] = set()
        for role in principal.roles:
            perms |= BUILTIN_ROLES.get(role, set())
            perms |= self.custom_roles.get(role.value, set())
        return perms

    def is_authorized(
        self,
        principal: Principal,
        permission: str,
        *,
        resource_tenant_id: str | None = None,
    ) -> bool:
        if principal.has_role(Role.SUPER_ADMIN):
            return True
        perms = self.permissions_for(principal)
        if "*" in perms or permission in perms:
            if resource_tenant_id and principal.tenant_id:
                return principal.tenant_id == resource_tenant_id or principal.has_role(Role.ADMIN)
            return True
        return False

    def require(
        self,
        principal: Principal,
        permission: str,
        *,
        resource_tenant_id: str | None = None,
    ) -> None:
        if not self.is_authorized(principal, permission, resource_tenant_id=resource_tenant_id):
            msg = f"Permission denied: {permission}"
            raise PermissionError(msg)
