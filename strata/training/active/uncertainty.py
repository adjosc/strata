"""Uncertainty sampling for labeling queue."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class Candidate:
    """Example candidate for human labeling."""

    trace_id: str
    text: str
    router_confidence: float
    predicted_tier: str
    terminal_tier: str | None = None
    escalated: bool = False
    score: float = 0.0


class UncertaintySampler:
    """Select high-value examples for labeling."""

    def __init__(self, feedback_path: str = "data/router_feedback.jsonl") -> None:
        self._feedback_path = Path(feedback_path)

    def load_traces(self, trace_dir: str = "data/traces") -> list[dict[str, Any]]:
        traces: list[dict[str, Any]] = []
        directory = Path(trace_dir)
        if not directory.exists():
            return traces
        for path in directory.glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    traces.append(json.loads(line))
        return traces

    def sample(self, traces: list[dict[str, Any]], n: int = 100) -> list[Candidate]:
        """Return top-N uncertain examples."""
        candidates: list[Candidate] = []
        for trace in traces:
            confidence = float(trace.get("router_confidence", trace.get("confidence", 0.5)))
            predicted = str(trace.get("predicted_tier", "UNKNOWN"))
            terminal = trace.get("terminal_tier")
            escalated = bool(trace.get("escalated", False))
            disagree = terminal is not None and str(terminal) != predicted
            score = (1.0 - confidence) + (0.5 if escalated else 0.0) + (0.3 if disagree else 0.0)
            candidates.append(
                Candidate(
                    trace_id=str(trace.get("trace_id", "")),
                    text=str(trace.get("input", trace.get("request_content", ""))),
                    router_confidence=confidence,
                    predicted_tier=predicted,
                    terminal_tier=str(terminal) if terminal else None,
                    escalated=escalated,
                    score=score,
                ),
            )
        candidates.sort(key=lambda c: c.score, reverse=True)
        return candidates[:n]
