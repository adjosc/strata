"""Data adapter protocol and registry."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from strata.training.core.contracts import DataSourceSpec, TrainingSample


class DataAdapter(Protocol):
    def load(self, spec: DataSourceSpec) -> list[TrainingSample]: ...


_ADAPTERS: dict[str, type] = {}


def register_adapter(source_type: str, cls: type) -> None:
    _ADAPTERS[source_type] = cls


def get_adapter(source_type: str) -> DataAdapter:
    if source_type not in _ADAPTERS:
        msg = f"Unknown adapter type: {source_type}"
        raise ValueError(msg)
    return _ADAPTERS[source_type]()  # type: ignore[return-value]


def load_from_spec(spec: DataSourceSpec) -> list[TrainingSample]:
    adapter = get_adapter(spec.type)
    return adapter.load(spec)


def infer_adapter(path_or_uri: str) -> DataSourceSpec:
    """Infer DataSourceSpec from path or hf:// URI."""
    if path_or_uri.startswith("hf://"):
        dataset_id = path_or_uri.removeprefix("hf://")
        return DataSourceSpec(type="huggingface", dataset_id=dataset_id)
    path = Path(path_or_uri)
    if path.is_dir():
        return DataSourceSpec(type="file_bundle", path=str(path))
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        return DataSourceSpec(type="jsonl", path=str(path))
    if suffix == ".csv":
        return DataSourceSpec(type="csv", path=str(path))
    if path.is_dir() or (path.parent.exists() and path.parent.name == "traces"):
        return DataSourceSpec(type="traces", path=str(path.parent if path.is_file() else path))
    msg = f"Cannot infer adapter for: {path_or_uri}"
    raise ValueError(msg)
