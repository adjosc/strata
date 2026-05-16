"""Model versioning and loading for triage classifiers."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class ModelMetadata(BaseModel):
    """Metadata for a trained triage model artifact."""

    name: str
    version: str
    training_data_hash: str
    metrics: dict[str, float] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    calibration: dict[str, Any] = Field(default_factory=dict)
    production: bool = False


class ModelRegistry:
    """Stores and loads versioned triage models."""

    def __init__(self, root: str | Path = "models/triage") -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)
        self._index_path = self._root / "index.json"
        self._index: dict[str, list[ModelMetadata]] = self._load_index()

    def _load_index(self) -> dict[str, list[ModelMetadata]]:
        if not self._index_path.exists():
            return {}
        raw = json.loads(self._index_path.read_text(encoding="utf-8"))
        result: dict[str, list[ModelMetadata]] = {}
        for name, versions in raw.items():
            if isinstance(versions, list):
                result[name] = [ModelMetadata.model_validate(v) for v in versions]
        return result

    def _save_index(self) -> None:
        payload = {name: [meta.model_dump() for meta in versions] for name, versions in self._index.items()}
        self._index_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def register(self, metadata: ModelMetadata, artifact: dict[str, Any]) -> Path:
        """Save model artifact and metadata."""
        version_dir = self._root / metadata.name / metadata.version
        version_dir.mkdir(parents=True, exist_ok=True)
        (version_dir / "model.json").write_text(json.dumps(artifact, indent=2), encoding="utf-8")
        (version_dir / "metadata.json").write_text(
            metadata.model_dump_json(indent=2),
            encoding="utf-8",
        )
        self._index.setdefault(metadata.name, []).append(metadata)
        self._save_index()
        return version_dir

    def list_versions(self, name: str) -> list[ModelMetadata]:
        return list(self._index.get(name, []))

    def promote(self, name: str, version: str) -> None:
        """Mark a version as production."""
        for meta in self._index.get(name, []):
            meta.production = meta.version == version
        self._save_index()

    def load(self, name: str, version: str = "latest") -> tuple[ModelMetadata, dict[str, Any]]:
        """Load model artifact by name and version."""
        versions = self._index.get(name, [])
        if not versions:
            msg = f"No models registered for {name}"
            raise FileNotFoundError(msg)
        if version == "latest":
            production = [v for v in versions if v.production]
            meta = production[-1] if production else versions[-1]
        else:
            matched = [v for v in versions if v.version == version]
            if not matched:
                msg = f"Version {version} not found for {name}"
                raise FileNotFoundError(msg)
            meta = matched[0]
        path = self._root / meta.name / meta.version / "model.json"
        artifact = json.loads(path.read_text(encoding="utf-8"))
        return meta, artifact
