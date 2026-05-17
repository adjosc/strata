"""Directory/file bundle adapter."""

from __future__ import annotations

import json
from pathlib import Path

from strata.training.core.contracts import DataSourceSpec, TrainingSample

TEXT_EXTENSIONS = {".txt", ".md", ".json", ".jsonl", ".csv"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
MAX_FILE_BYTES = 5_000_000


class FileBundleAdapter:
    def load(self, spec: DataSourceSpec) -> list[TrainingSample]:
        if not spec.path:
            return []
        root = Path(spec.path)
        if not root.exists():
            return []
        max_bytes = int(spec.filters.get("max_file_bytes", MAX_FILE_BYTES))
        samples: list[TrainingSample] = []
        paths = sorted(root.rglob("*")) if root.is_dir() else [root]
        for idx, path in enumerate(paths):
            if not path.is_file():
                continue
            if path.stat().st_size > max_bytes:
                continue
            suffix = path.suffix.lower()
            modalities: dict[str, str] = {"file_uri": str(path)}
            labels: dict[str, str] = {}
            if suffix in TEXT_EXTENSIONS:
                text = _read_text_file(path, suffix)
                if text:
                    modalities["text"] = text
            elif suffix in IMAGE_EXTENSIONS:
                modalities["image_path"] = str(path)
                modalities["text"] = f"image file {path.name}"
            else:
                modalities["text"] = f"file {path.name}"
            samples.append(
                TrainingSample(
                    id=f"file-{idx}",
                    modalities=modalities,
                    labels=labels,
                    metadata={"filename": path.name, "suffix": suffix},
                    source_uri=str(root),
                ),
            )
            if spec.limit and len(samples) >= spec.limit:
                break
        return samples


def _read_text_file(path: Path, suffix: str) -> str:
    if suffix == ".jsonl":
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return " ".join(lines[:5])
    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return str(data.get("input", data.get("text", json.dumps(data)[:2000])))
            return json.dumps(data)[:2000]
        except json.JSONDecodeError:
            return path.read_text(encoding="utf-8")[:2000]
    return path.read_text(encoding="utf-8", errors="replace")[:2000]
