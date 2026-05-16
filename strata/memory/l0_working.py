"""L0 working memory — in-context scratchpad scoped to the current task."""

from __future__ import annotations

from collections import defaultdict


class WorkingMemory:
    """Token-budget-aware scratchpad keyed by trace_id."""

    def __init__(self, *, token_budget: int = 8000) -> None:
        self._token_budget = token_budget
        self._store: dict[str, dict[str, str]] = defaultdict(dict)

    def _estimate_tokens(self, text: str) -> int:
        return max(1, len(text) // 4)

    def set(self, trace_id: str, key: str, value: str) -> None:
        """Store a key/value pair for the given trace."""
        self._store[trace_id][key] = value
        self._enforce_budget(trace_id)

    def get(self, trace_id: str, key: str) -> str | None:
        """Retrieve a value for the given trace."""
        return self._store.get(trace_id, {}).get(key)

    def clear(self, trace_id: str) -> None:
        """Remove all working memory for a trace."""
        self._store.pop(trace_id, None)

    def as_context_string(self, trace_id: str) -> str:
        """Serialize working memory as planner context."""
        entries = self._store.get(trace_id, {})
        if not entries:
            return ""
        lines = [f"{key}: {value}" for key, value in entries.items()]
        return "\n".join(lines)

    def _enforce_budget(self, trace_id: str) -> None:
        entries = self._store[trace_id]
        while entries and self._total_tokens(entries) > self._token_budget:
            oldest_key = next(iter(entries))
            del entries[oldest_key]

    def _total_tokens(self, entries: dict[str, str]) -> int:
        return sum(self._estimate_tokens(value) for value in entries.values())
