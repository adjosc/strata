"""Serialize sklearn models for registry storage."""

from __future__ import annotations

import pickle
from typing import Any


def dumps_model(model: Any) -> str:
    return pickle.dumps(model).hex()


def loads_model(hex_data: str) -> Any:
    return pickle.loads(bytes.fromhex(hex_data))
