"""Tier 0 — deterministic ingress, validation, and exact-match cache."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import time
from collections import defaultdict, deque
from typing import Literal

from pydantic import BaseModel, ValidationError

from strata.contracts import AgentRequest, AgentResponse, CostRecord


class IngressResult(BaseModel):
    """Outcome of ingress processing."""

    status: Literal["pass", "cache_hit", "rejected"]
    cached_response: AgentResponse | None = None
    rejection_reason: str | None = None
    cost_incurred: CostRecord = CostRecord()


class ExactMatchCache:
    """SHA256-keyed in-memory cache with TTL."""

    def __init__(self, *, ttl_seconds: float = 86400.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._store: dict[str, tuple[AgentResponse, float]] = {}
        self._hits = 0
        self._misses = 0

    @staticmethod
    def normalize_request(request: AgentRequest) -> str:
        """Normalize request content and relevant metadata for hashing."""
        payload = {
            "content": request.content.strip().lower(),
            "user_id": request.user_id,
            "tenant_id": request.tenant_id,
            "metadata": {k: request.metadata[k] for k in sorted(request.metadata)},
        }
        return json.dumps(payload, sort_keys=True)

    def _key(self, request: AgentRequest) -> str:
        normalized = self.normalize_request(request)
        return hashlib.sha256(normalized.encode()).hexdigest()

    def get(self, request: AgentRequest) -> AgentResponse | None:
        """Return a cached response if present and not expired."""
        key = self._key(request)
        entry = self._store.get(key)
        if entry is None:
            self._misses += 1
            return None
        response, expires_at = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            self._misses += 1
            return None
        self._hits += 1
        return response

    def set(self, request: AgentRequest, response: AgentResponse) -> None:
        """Store a response in the cache."""
        key = self._key(request)
        self._store[key] = (response, time.monotonic() + self._ttl_seconds)

    def invalidate(self, request: AgentRequest) -> None:
        """Remove a cached entry."""
        self._store.pop(self._key(request), None)

    @property
    def hit_rate(self) -> float:
        """Return cache hit rate in [0, 1]."""
        total = self._hits + self._misses
        if total == 0:
            return 0.0
        return self._hits / total


class PromptInjectionScreen:
    """Pattern-based prompt injection detector."""

    DEFAULT_PATTERNS = [
        r"ignore\s+(all\s+)?previous\s+instructions",
        r"disregard\s+(the\s+)?system\s+prompt",
        r"you\s+are\s+now\s+in\s+developer\s+mode",
        r"reveal\s+(the\s+)?system\s+prompt",
    ]

    def __init__(self, patterns: list[str] | None = None) -> None:
        compiled = patterns or self.DEFAULT_PATTERNS
        self._patterns = [re.compile(pattern, re.IGNORECASE) for pattern in compiled]

    def scan(self, text: str) -> tuple[bool, list[str]]:
        """Return whether the text is suspicious and matching reasons."""
        reasons: list[str] = []
        for pattern in self._patterns:
            if pattern.search(text):
                reasons.append(f"Matched injection pattern: {pattern.pattern}")
        if re.search(r"[A-Za-z0-9+/]{200,}={0,2}", text):
            reasons.append("Suspicious base64-like blob detected")
        special_ratio = sum(not char.isalnum() and not char.isspace() for char in text) / max(
            len(text),
            1,
        )
        if len(text) > 50 and special_ratio > 0.35:
            reasons.append("Excessive special character density")
        return bool(reasons), reasons


class RateLimiter:
    """Per-user sliding-window rate limiter."""

    def __init__(self, *, max_requests: int = 100, window_seconds: float = 60.0) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._history: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, user_id: str | None, *, tenant_id: str | None = None) -> tuple[bool, str | None]:
        """Return whether the user is within rate limits."""
        key = f"{tenant_id or 'default'}:{user_id or 'anonymous'}"
        now = time.monotonic()
        history = self._history[key]
        while history and now - history[0] > self._window_seconds:
            history.popleft()
        if len(history) >= self._max_requests:
            return False, f"Rate limit exceeded: {self._max_requests} req/{self._window_seconds}s"
        history.append(now)
        return True, None


class Ingress:
    """Tier 0 ingress pipeline."""

    def __init__(
        self,
        *,
        cache: ExactMatchCache | None = None,
        injection_screen: PromptInjectionScreen | None = None,
        rate_limiter: RateLimiter | None = None,
        check_cache_first: bool = True,
    ) -> None:
        self.cache = cache or ExactMatchCache()
        self.injection_screen = injection_screen or PromptInjectionScreen()
        self.rate_limiter = rate_limiter or RateLimiter()
        self._check_cache_first = check_cache_first

    async def process(self, request: AgentRequest) -> IngressResult:
        """Run ingress validation and cache lookup."""
        start = time.perf_counter()

        schema_error = self._validate_schema(request)
        if schema_error:
            return IngressResult(
                status="rejected",
                rejection_reason=schema_error,
                cost_incurred=CostRecord(latency_ms=(time.perf_counter() - start) * 1000),
            )

        if self._check_cache_first:
            cached = self.cache.get(request)
            if cached is not None:
                return IngressResult(
                    status="cache_hit",
                    cached_response=cached,
                    cost_incurred=CostRecord(latency_ms=(time.perf_counter() - start) * 1000),
                )

        suspicious, reasons = self.injection_screen.scan(request.content)
        if suspicious:
            return IngressResult(
                status="rejected",
                rejection_reason="; ".join(reasons),
                cost_incurred=CostRecord(latency_ms=(time.perf_counter() - start) * 1000),
            )

        allowed, rate_reason = self.rate_limiter.allow(
            request.user_id,
            tenant_id=request.tenant_id,
        )
        if not allowed:
            return IngressResult(
                status="rejected",
                rejection_reason=rate_reason,
                cost_incurred=CostRecord(latency_ms=(time.perf_counter() - start) * 1000),
            )

        if not self._check_cache_first:
            cached = self.cache.get(request)
            if cached is not None:
                return IngressResult(
                    status="cache_hit",
                    cached_response=cached,
                    cost_incurred=CostRecord(latency_ms=(time.perf_counter() - start) * 1000),
                )

        return IngressResult(
            status="pass",
            cost_incurred=CostRecord(latency_ms=(time.perf_counter() - start) * 1000),
        )

    def _validate_schema(self, request: AgentRequest) -> str | None:
        if not request.content or not request.content.strip():
            return "Request content must be a non-empty string"
        try:
            AgentRequest.model_validate(request.model_dump())
        except ValidationError as exc:
            return f"Schema validation failed: {exc}"
        if request.metadata and not isinstance(request.metadata, dict):
            return "metadata must be a dict"
        for value in request.metadata.values():
            if isinstance(value, str) and self._looks_like_base64_blob(value):
                return "metadata contains suspicious encoded blob"
        return None

    @staticmethod
    def _looks_like_base64_blob(value: str) -> bool:
        if len(value) < 200:
            return False
        try:
            base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error):
            return False
        return True
