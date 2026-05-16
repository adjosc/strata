"""Hot-reload strata.yaml without full restart."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from strata.config import StrataConfig, load_config
from strata.paths import STRATA_CONFIG_PATH

_listeners: list[Callable[[StrataConfig], None]] = []
_lock = threading.Lock()
_current: StrataConfig | None = None


def get_config() -> StrataConfig:
    global _current
    if _current is None:
        _current = load_config(STRATA_CONFIG_PATH)
    return _current


def register_listener(fn: Callable[[StrataConfig], None]) -> None:
    _listeners.append(fn)


def reload_config(path: str = STRATA_CONFIG_PATH) -> dict[str, Any]:
    """Validate and atomically swap in-memory config."""
    config_path = Path(path)
    raw: dict[str, Any] = {}
    if config_path.exists():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            raw = loaded
    new_cfg = StrataConfig.from_yaml_dict(raw)
    global _current
    with _lock:
        old = _current
        _current = new_cfg
        for listener in _listeners:
            listener(new_cfg)
    return {
        "status": "reloaded",
        "requires_restart": ["model_loading"],
        "previous": old.model_dump() if old else None,
    }
