"""Feature extraction for triage classifiers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

HANDCRAFTED_DIM = 12
DEFAULT_EMBED_DIM = 384

_IMPERATIVE_VERBS = (
    "send",
    "delete",
    "create",
    "write",
    "analyze",
    "implement",
    "draft",
    "publish",
    "transfer",
)


def extract_handcrafted(text: str) -> list[float]:
    """Extract 12-dim handcrafted feature vector."""
    lowered = text.lower()
    words = re.findall(r"\b\w+\b", lowered)
    sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
    multi_step = sum(1 for m in ("first", "then", "after", "next", "finally") if m in lowered)
    entities = len(re.findall(r"(?<![.\w])[A-Z][a-z]+", text))
    has_url = 1.0 if re.search(r"https?://", lowered) else 0.0
    has_code = 1.0 if "```" in text or "def " in lowered else 0.0
    imperative = 1.0 if any(v in lowered for v in _IMPERATIVE_VERBS) else 0.0
    ordinals = 1.0 if re.search(r"\b\d+[\).\]]", text) else 0.0
    return [
        float(len(text)),
        float(len(words)),
        float(len(sentences)),
        float(lowered.count("?")),
        imperative,
        float(entities),
        float(multi_step),
        has_url,
        has_code,
        ordinals,
        float(len(text) > 120),
        float(len(text) > 400),
    ]


@dataclass
class FeatureExtractor:
    """Semantic + handcrafted features for triage models."""

    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embed_dim: int = DEFAULT_EMBED_DIM

    def __post_init__(self) -> None:
        self._encoder: Any = None
        self._available: bool | None = None

    def _load_encoder(self) -> None:
        if self._available is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer

            self._encoder = SentenceTransformer(self.model_name)
            self._available = True
        except ImportError:
            self._encoder = None
            self._available = False

    def embedding(self, text: str) -> list[float]:
        """Return normalized embedding or zeros when ST unavailable."""
        self._load_encoder()
        if not self._available or self._encoder is None:
            return [0.0] * self.embed_dim
        vector = self._encoder.encode(text, normalize_embeddings=True)
        return [float(v) for v in vector]

    def extract(self, text: str) -> list[float]:
        """Full feature vector: embedding || handcrafted."""
        return self.embedding(text) + extract_handcrafted(text)

    @property
    def dimension(self) -> int:
        return self.embed_dim + HANDCRAFTED_DIM
