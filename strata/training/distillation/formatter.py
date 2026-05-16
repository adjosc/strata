"""Convert teacher traces to student training format."""

from __future__ import annotations

import re
from typing import Any

from strata.training.distillation.collector import TeacherTrace

PII_PATTERNS = [
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b\d{16}\b"),
]


class TrainingFormatter:
    """Format traces for fine-tuning with quality filters."""

    def __init__(
        self,
        *,
        min_response_length: int = 20,
        max_tool_calls: int = 10,
    ) -> None:
        self.min_response_length = min_response_length
        self.max_tool_calls = max_tool_calls

    def redact_pii(self, text: str) -> str:
        redacted = text
        for pattern in PII_PATTERNS:
            redacted = pattern.sub("[REDACTED]", redacted)
        return redacted

    def format_trace(self, trace: TeacherTrace) -> dict[str, Any] | None:
        """Convert one trace to training example or None if filtered."""
        response = self.redact_pii(trace.response)
        if len(response) < self.min_response_length:
            return None
        tool_calls = trace.metadata.get("tools_called", [])
        if isinstance(tool_calls, list) and len(tool_calls) > self.max_tool_calls:
            return None
        return {
            "messages": [
                {"role": "user", "content": trace.input_text},
                {"role": "assistant", "content": response},
            ],
            "metadata": trace.metadata,
        }

    def format_corpus(self, traces: list[TeacherTrace]) -> list[dict[str, Any]]:
        examples: list[dict[str, Any]] = []
        for trace in traces:
            formatted = self.format_trace(trace)
            if formatted is not None:
                examples.append(formatted)
        return examples
