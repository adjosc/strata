"""Admin: config, tenants, audit."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from strata.api.auth import AUDIT_PATH, AuthContext, get_auth_context, log_audit, require_write
from strata.config import load_config

router = APIRouter(prefix="/api/admin", tags=["admin"])

TENANTS_PATH = Path("data/tenants.json")


class ConfigBody(BaseModel):
    content: str


@router.get("/config")
async def get_config_yaml(auth: AuthContext = Depends(get_auth_context)) -> dict:
    path = Path("strata.yaml")
    content = path.read_text(encoding="utf-8") if path.exists() else ""
    return {"path": str(path), "content": content}


@router.put("/config/draft")
async def save_config_draft(
    body: ConfigBody,
    auth: AuthContext = Depends(require_write),
) -> dict:
    draft = Path("data/api/config_draft.yaml")
    draft.parent.mkdir(parents=True, exist_ok=True)
    yaml.safe_load(body.content)
    draft.write_text(body.content, encoding="utf-8")
    log_audit(auth.identity, "config_draft", "strata.yaml")
    return {"status": "draft_saved"}


@router.post("/config/deploy")
async def deploy_config(auth: AuthContext = Depends(require_write)) -> dict:
    draft = Path("data/api/config_draft.yaml")
    if not draft.exists():
        return {"status": "no_draft"}
    target = Path("strata.yaml")
    target.write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")
    draft.unlink()
    log_audit(auth.identity, "config_deploy", "strata.yaml")
    return {"status": "deployed"}


@router.get("/tenants")
async def list_tenants(auth: AuthContext = Depends(get_auth_context)) -> dict:
    if TENANTS_PATH.exists():
        return json.loads(TENANTS_PATH.read_text(encoding="utf-8"))
    return {"tenants": []}


@router.get("/audit")
async def audit_log(auth: AuthContext = Depends(get_auth_context)) -> dict:
    if not AUDIT_PATH.exists():
        return {"entries": []}
    entries = [json.loads(line) for line in AUDIT_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {"entries": entries[-200:]}
