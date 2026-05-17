"""Unified model registry with family namespaces."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from strata.training.triage.registry import ModelMetadata, ModelRegistry


class UnifiedModelMetadata(BaseModel):
    family: str
    name: str
    version: str
    training_data_hash: str
    metrics: dict[str, float] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    calibration: dict[str, Any] = Field(default_factory=dict)
    production: bool = False
    modalities_used: list[str] = Field(default_factory=list)
    label_schema: list[str] = Field(default_factory=list)
    trainer_backend: str = "sklearn"


class UnifiedModelRegistry:
    """Registry at models/ root with per-family subdirectories."""

    def __init__(self, root: str | Path = "models") -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)
        self._index_path = self._root / "index.json"
        self._index: dict[str, dict[str, list[UnifiedModelMetadata]]] = self._load_index()

    def _load_index(self) -> dict[str, dict[str, list[UnifiedModelMetadata]]]:
        if not self._index_path.exists():
            return {}
        raw = json.loads(self._index_path.read_text(encoding="utf-8"))
        result: dict[str, dict[str, list[UnifiedModelMetadata]]] = {}
        for family, names in raw.items():
            if not isinstance(names, dict):
                continue
            result[family] = {}
            for name, versions in names.items():
                if isinstance(versions, list):
                    result[family][name] = [UnifiedModelMetadata.model_validate(v) for v in versions]
        return result

    def _save_index(self) -> None:
        payload = {
            family: {name: [m.model_dump() for m in versions] for name, versions in names.items()}
            for family, names in self._index.items()
        }
        self._index_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def family_path(self, family: str) -> Path:
        return self._root / family

    def register(
        self,
        metadata: UnifiedModelMetadata,
        artifact: dict[str, Any],
    ) -> Path:
        version_dir = self._root / metadata.family / metadata.name / metadata.version
        version_dir.mkdir(parents=True, exist_ok=True)
        (version_dir / "model.json").write_text(json.dumps(artifact, indent=2), encoding="utf-8")
        (version_dir / "metadata.json").write_text(
            metadata.model_dump_json(indent=2),
            encoding="utf-8",
        )
        fam = self._index.setdefault(metadata.family, {})
        fam.setdefault(metadata.name, []).append(metadata)
        self._save_index()
        return version_dir

    def promote(self, family: str, name: str, version: str) -> None:
        for meta in self._index.get(family, {}).get(name, []):
            meta.production = meta.version == version
        self._save_index()
        if family == "triage":
            triage_reg = ModelRegistry(self.family_path("triage"))
            triage_reg.promote(name, version)

    def list_all(self, family: str | None = None) -> dict[str, dict[str, list[UnifiedModelMetadata]]]:
        if family:
            return {family: self._index.get(family, {})}
        return dict(self._index)

    def load(
        self,
        family: str,
        name: str,
        version: str = "latest",
    ) -> tuple[UnifiedModelMetadata, dict[str, Any]]:
        versions = self._index.get(family, {}).get(name, [])
        if not versions:
            if family == "triage":
                triage_reg = ModelRegistry(self.family_path("triage"))
                meta, art = triage_reg.load(name, version)
                unified = UnifiedModelMetadata(
                    family="triage",
                    name=meta.name,
                    version=meta.version,
                    training_data_hash=meta.training_data_hash,
                    metrics=meta.metrics,
                    timestamp=meta.timestamp,
                    production=meta.production,
                )
                return unified, art
            msg = f"No models for {family}/{name}"
            raise FileNotFoundError(msg)
        if version == "latest":
            production = [v for v in versions if v.production]
            meta = production[-1] if production else versions[-1]
        else:
            matched = [v for v in versions if v.version == version]
            if not matched:
                msg = f"Version {version} not found"
                raise FileNotFoundError(msg)
            meta = matched[0]
        path = self._root / family / name / meta.version / "model.json"
        artifact = json.loads(path.read_text(encoding="utf-8"))
        return meta, artifact

    def sync_triage_legacy(self) -> None:
        """Import legacy triage index into unified index."""
        triage_path = self.family_path("triage")
        legacy = ModelRegistry(triage_path)
        for name, versions in legacy._index.items():  # noqa: SLF001
            for meta in versions:
                unified = UnifiedModelMetadata(
                    family="triage",
                    name=meta.name,
                    version=meta.version,
                    training_data_hash=meta.training_data_hash,
                    metrics=meta.metrics,
                    timestamp=meta.timestamp,
                    production=meta.production,
                    trainer_backend="sklearn",
                )
                fam = self._index.setdefault("triage", {})
                existing = fam.setdefault(name, [])
                if not any(v.version == meta.version for v in existing):
                    existing.append(unified)
        self._save_index()
