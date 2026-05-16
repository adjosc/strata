"""Deterministic mock LLM clients for eval runs."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class MockUsage:
    input_tokens: int = 10
    output_tokens: int = 20


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


def _extract_user_text(kwargs: dict[str, Any]) -> str:
    messages = kwargs.get("messages", [])
    if not isinstance(messages, list):
        return ""
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "user":
            content = message.get("content", "")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                parts = [
                    block.get("text", "")
                    for block in content
                    if isinstance(block, dict) and block.get("type") == "text"
                ]
                return " ".join(parts)
    return ""


class DeterministicMockLLM:
    """Returns canned responses keyed by input hash."""

    def __init__(
        self,
        responses: dict[str, str] | None = None,
        *,
        default_response: str = "Eval response <confidence>0.88</confidence>",
        fixture_path: str | Path | None = None,
    ) -> None:
        self._responses = dict(responses or {})
        self._default = default_response
        self.calls = 0
        if fixture_path is not None:
            path = Path(fixture_path)
            if path.exists():
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._responses.update({str(k): str(v) for k, v in loaded.items()})

    def _key(self, text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def response_for(self, text: str) -> str:
        key = self._key(text)
        if key in self._responses:
            return self._responses[key]
        for fragment, response in self._responses.items():
            if fragment in text:
                return response
        return self._default

    async def create(self, **kwargs: Any) -> MockMessage:  # noqa: ANN401
        self.calls += 1
        user_text = _extract_user_text(kwargs)
        text = self.response_for(user_text)
        return MockMessage(content=[MockTextBlock(text=text)])


class SeededMockLLM:
    """Reproducible pseudo-stochastic mock LLM using input hash as seed."""

    def __init__(
        self,
        *,
        confidence_range: tuple[float, float] = (0.75, 0.95),
        templates: list[str] | None = None,
    ) -> None:
        self._confidence_range = confidence_range
        self._templates = templates or [
            "Seeded answer about {topic} <confidence>{confidence:.2f}</confidence>",
            "Analysis complete for {topic} <confidence>{confidence:.2f}</confidence>",
        ]
        self.calls = 0

    async def create(self, **kwargs: Any) -> MockMessage:  # noqa: ANN401
        self.calls += 1
        user_text = _extract_user_text(kwargs)
        digest = hashlib.sha256(user_text.encode()).hexdigest()
        seed = int(digest[:8], 16)
        rng = random.Random(seed)  # noqa: S311
        lo, hi = self._confidence_range
        confidence = lo + (hi - lo) * rng.random()
        template = rng.choice(self._templates)
        topic = user_text[:40] or "request"
        text = template.format(topic=topic, confidence=confidence)
        return MockMessage(content=[MockTextBlock(text=text)])
