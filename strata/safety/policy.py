"""Declarative safety policy models and YAML loading."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field


class Constraint(BaseModel):
    """A single declarative safety constraint."""

    name: str
    description: str
    when: dict[str, Any]
    action: Literal["deny", "require_approval", "log_only"]
    require: dict[str, Any] | None = None
    limit: dict[str, Any] | None = None


class SafetyPolicy(BaseModel):
    """Collection of constraints with fail-closed behavior."""

    constraints: list[Constraint] = Field(default_factory=list)
    fail_closed: bool = True
    audit_log_path: str | None = None

    @classmethod
    def from_yaml(cls, path: str) -> SafetyPolicy:
        """Load a safety policy from a YAML file."""
        policy_path = Path(path)
        with policy_path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        if not isinstance(raw, dict):
            msg = f"Invalid policy file: {path}"
            raise ValueError(msg)
        constraints_raw = raw.get("constraints", [])
        constraints = [
            Constraint.model_validate(item)
            for item in constraints_raw
            if isinstance(item, dict)
        ]
        return cls(
            constraints=constraints,
            fail_closed=bool(raw.get("fail_closed", True)),
            audit_log_path=raw.get("audit_log_path"),
        )
