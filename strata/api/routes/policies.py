"""Safety policy CRUD and approval workflow."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from strata.api.auth import AuthContext, get_auth_context, log_audit, require_write
from strata.safety.policy import SafetyPolicy

router = APIRouter(prefix="/api/policies", tags=["policies"])

POLICY_DIR = Path("policies")
DRAFT_DIR = Path("data/api/policy_drafts")


class PolicyBody(BaseModel):
    content: str
    name: str = "default"


class ApprovalAction(BaseModel):
    action: str  # approve | reject


@router.get("")
async def list_policies(auth: AuthContext = Depends(get_auth_context)) -> dict:
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for path in POLICY_DIR.glob("*.yaml"):
        items.append({"name": path.stem, "path": str(path), "status": "deployed"})
    for path in DRAFT_DIR.glob("*.yaml"):
        items.append({"name": path.stem, "path": str(path), "status": "draft"})
    return {"policies": items}


@router.get("/{name}")
async def get_policy(name: str, auth: AuthContext = Depends(get_auth_context)) -> dict:
    for base in (DRAFT_DIR, POLICY_DIR):
        path = base / f"{name}.yaml"
        if path.exists():
            return {"name": name, "content": path.read_text(encoding="utf-8"), "status": "draft" if base == DRAFT_DIR else "deployed"}
    raise HTTPException(status_code=404, detail="Policy not found")


@router.put("/{name}/draft")
async def save_draft(
    name: str,
    body: PolicyBody,
    auth: AuthContext = Depends(require_write),
) -> dict:
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAFT_DIR / f"{name}.yaml"
    path.write_text(body.content, encoding="utf-8")
    log_audit(auth.identity, "policy_draft", name)
    return {"status": "draft_saved", "name": name}


@router.post("/{name}/approve")
async def approve_policy(
    name: str,
    auth: AuthContext = Depends(require_write),
) -> dict:
    draft = DRAFT_DIR / f"{name}.yaml"
    if not draft.exists():
        raise HTTPException(status_code=404, detail="No draft to approve")
    SafetyPolicy.from_yaml(str(draft))  # validate
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    target = POLICY_DIR / f"{name}.yaml"
    target.write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")
    draft.unlink()
    log_audit(auth.identity, "policy_approve", name)
    return {"status": "deployed", "name": name}


@router.get("/audit/log")
async def policy_audit(auth: AuthContext = Depends(get_auth_context)) -> dict:
    from strata.api.auth import AUDIT_PATH

    if not AUDIT_PATH.exists():
        return {"entries": []}
    entries = []
    for line in AUDIT_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
    return {"entries": entries[-100:]}
