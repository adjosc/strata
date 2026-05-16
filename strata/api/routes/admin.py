"""Admin: config, tenants, audit."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_editor
from strata.auth.identity import Principal
from strata.paths import STRATA_CONFIG_PATH, TENANTS_JSON_PATH

router = APIRouter(prefix="/api/admin", tags=["admin"])

TENANTS_PATH = Path(TENANTS_JSON_PATH)


class ConfigBody(BaseModel):
    content: str


@router.get("/config")
async def get_config_yaml(principal: Principal = Depends(get_principal)) -> JsonDict:
    path = Path(STRATA_CONFIG_PATH)
    content = path.read_text(encoding="utf-8") if path.exists() else ""
    return {"path": str(path), "content": content}


@router.put("/config/draft")
async def save_config_draft(
    body: ConfigBody,
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    draft = Path("data/api/config_draft.yaml")
    draft.parent.mkdir(parents=True, exist_ok=True)
    yaml.safe_load(body.content)
    draft.write_text(body.content, encoding="utf-8")
    get_audit_logger().log_principal(
        principal,
        "config_draft",
        resource={"target": STRATA_CONFIG_PATH},
    )
    return {"status": "draft_saved"}


@router.post("/config/deploy")
async def deploy_config(principal: Principal = Depends(require_editor)) -> JsonDict:
    draft = Path("data/api/config_draft.yaml")
    if not draft.exists():
        return {"status": "no_draft"}
    target = Path(STRATA_CONFIG_PATH)
    target.write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")
    draft.unlink()
    get_audit_logger().log_principal(
        principal,
        "config_deploy",
        resource={"target": STRATA_CONFIG_PATH},
    )
    return {"status": "deployed"}


@router.get("/tenants")
async def list_tenants(principal: Principal = Depends(get_principal)) -> JsonDict:
    if TENANTS_PATH.exists():
        data: JsonDict = json.loads(TENANTS_PATH.read_text(encoding="utf-8"))
        return data
    return {"tenants": []}


@router.get("/audit")
async def audit_log(principal: Principal = Depends(get_principal)) -> JsonDict:
    entries = get_audit_logger().search(limit=200)
    return {"entries": entries}
