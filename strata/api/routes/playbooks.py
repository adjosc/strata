"""Playbook management endpoints."""

from __future__ import annotations

from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_editor
from strata.auth.identity import Principal
from strata.paths import DEFAULT_PLAYBOOKS_DIR

router = APIRouter(prefix="/api/playbooks", tags=["playbooks"])

PLAYBOOK_DIR = Path(DEFAULT_PLAYBOOKS_DIR)
DRAFT_DIR = Path("data/api/playbook_drafts")


class PlaybookBody(BaseModel):
    content: str
    name: str


@router.get("")
async def list_playbooks(principal: Principal = Depends(get_principal)) -> JsonDict:
    items = []
    for path in PLAYBOOK_DIR.glob("*.yaml"):
        items.append({"name": path.stem, "status": "deployed"})
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    for path in DRAFT_DIR.glob("*.yaml"):
        items.append({"name": path.stem, "status": "draft"})
    return {"playbooks": items}


@router.get("/{name}")
async def get_playbook(name: str, principal: Principal = Depends(get_principal)) -> JsonDict:
    for base, status in ((DRAFT_DIR, "draft"), (PLAYBOOK_DIR, "deployed")):
        path = base / f"{name}.yaml"
        if path.exists():
            return {"name": name, "content": path.read_text(encoding="utf-8"), "status": status}
    raise HTTPException(status_code=404, detail="Playbook not found")


@router.put("/{name}/draft")
async def save_playbook_draft(
    name: str,
    body: PlaybookBody,
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    yaml.safe_load(body.content)  # validate yaml
    (DRAFT_DIR / f"{name}.yaml").write_text(body.content, encoding="utf-8")
    get_audit_logger().log_principal(
        principal,
        "playbook_draft",
        resource={"name": name},
    )
    return {"status": "draft_saved", "name": name}


@router.post("/{name}/approve")
async def approve_playbook(
    name: str,
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    draft = DRAFT_DIR / f"{name}.yaml"
    if not draft.exists():
        raise HTTPException(status_code=404, detail="No draft")
    PLAYBOOK_DIR.mkdir(parents=True, exist_ok=True)
    (PLAYBOOK_DIR / f"{name}.yaml").write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")
    draft.unlink()
    get_audit_logger().log_principal(
        principal,
        "playbook_approve",
        resource={"name": name},
    )
    return {"status": "deployed", "name": name}
