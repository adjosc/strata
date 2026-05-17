"""Data adapters for multi-source training."""

from strata.training.core.adapters.base import (
    get_adapter,
    infer_adapter,
    load_from_spec,
    register_adapter,
)
from strata.training.core.adapters.csv_adapter import CsvAdapter
from strata.training.core.adapters.file_bundle_adapter import FileBundleAdapter
from strata.training.core.adapters.huggingface_adapter import HuggingFaceAdapter
from strata.training.core.adapters.jsonl_adapter import JsonlAdapter
from strata.training.core.adapters.traces_adapter import TracesAdapter

register_adapter("jsonl", JsonlAdapter)
register_adapter("csv", CsvAdapter)
register_adapter("traces", TracesAdapter)
register_adapter("huggingface", HuggingFaceAdapter)
register_adapter("file_bundle", FileBundleAdapter)

__all__ = [
    "CsvAdapter",
    "FileBundleAdapter",
    "HuggingFaceAdapter",
    "JsonlAdapter",
    "TracesAdapter",
    "get_adapter",
    "infer_adapter",
    "load_from_spec",
    "register_adapter",
]
