"""Safety policy CRUD and approval workflow."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_editor
from strata.auth.identity import Principal
from strata.paths import CONFIG_YAML_DIR
from strata.safety.policy import SafetyPolicy

router = APIRouter(prefix="/api/policies", tags=["policies"])

POLICY_DIR = Path(CONFIG_YAML_DIR) / "policies"
DRAFT_DIR = Path("data/api/policy_drafts")


class PolicyBody(BaseModel):
    content: str
    name: str = "default"


class ApprovalAction(BaseModel):
    action: str  # approve | reject


@router.get("")
async def list_policies(principal: Principal = Depends(get_principal)) -> JsonDict:
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for path in POLICY_DIR.glob("*.yaml"):
        items.append({"name": path.stem, "path": str(path), "status": "deployed"})
    for path in DRAFT_DIR.glob("*.yaml"):
        items.append({"name": path.stem, "path": str(path), "status": "draft"})
    return {"policies": items}


@router.get("/{name}")
async def get_policy(name: str, principal: Principal = Depends(get_principal)) -> JsonDict:
    for base in (DRAFT_DIR, POLICY_DIR):
        path = base / f"{name}.yaml"
        if path.exists():
            return {"name": name, "content": path.read_text(encoding="utf-8"), "status": "draft" if base == DRAFT_DIR else "deployed"}
    raise HTTPException(status_code=404, detail="Policy not found")


@router.put("/{name}/draft")
async def save_draft(
    name: str,
    body: PolicyBody,
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAFT_DIR / f"{name}.yaml"
    path.write_text(body.content, encoding="utf-8")
    get_audit_logger().log_principal(
        principal,
        "policy_draft",
        resource={"name": name},
    )
    return {"status": "draft_saved", "name": name}


@router.post("/{name}/approve")
async def approve_policy(
    name: str,
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    draft = DRAFT_DIR / f"{name}.yaml"
    if not draft.exists():
        raise HTTPException(status_code=404, detail="No draft to approve")
    SafetyPolicy.from_yaml(str(draft))  # validate
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    target = POLICY_DIR / f"{name}.yaml"
    target.write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")
    draft.unlink()
    get_audit_logger().log_principal(
        principal,
        "policy_approve",
        resource={"name": name},
    )
    return {"status": "deployed", "name": name}


@router.get("/audit/log")
async def policy_audit(principal: Principal = Depends(get_principal)) -> JsonDict:
    entries = get_audit_logger().search(limit=100)
    return {"entries": entries}
