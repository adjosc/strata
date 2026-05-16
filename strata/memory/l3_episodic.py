"""L3 episodic memory — importance-scored conversation segments."""

from __future__ import annotations

import re
import time
import uuid

from pydantic import BaseModel, Field

from strata.memory.l2_semantic import EmbedderProtocol, MockEmbedder, _cosine_similarity


class Episode(BaseModel):
    """A tagged episodic memory segment."""

    episode_id: str
    user_id: str
    content: str
    summary: str
    importance: float
    created_at: float = Field(default_factory=time.time)
    tenant_id: str | None = None

    model_config = {"arbitrary_types_allowed": True}


class _EpisodeStore(BaseModel):
    episode: Episode
    embedding: list[float]

    model_config = {"arbitrary_types_allowed": True}


class EpisodicMemory:
    """In-memory episodic store with importance-weighted retrieval."""

    def __init__(
        self,
        embedder: EmbedderProtocol | None = None,
        *,
        max_episodes_per_user: int = 500,
    ) -> None:
        self._embedder = embedder or MockEmbedder()
        self._max_episodes = max_episodes_per_user
        self._episodes: dict[str, list[_EpisodeStore]] = {}

    async def write_episode(
        self,
        *,
        user_id: str,
        content: str,
        response: str,
        user_feedback: float | None = None,
        l2_similarity: float = 0.0,
        tenant_id: str | None = None,
    ) -> Episode:
        importance = self._score_importance(
            content,
            response,
            user_feedback=user_feedback,
            l2_similarity=l2_similarity,
        )
        embedding = await self._embedder.embed(content)
        episode = Episode(
            episode_id=str(uuid.uuid4()),
            user_id=user_id,
            content=content,
            summary=response[:500],
            importance=importance,
            tenant_id=tenant_id,
        )
        episode_store = _EpisodeStore(episode=episode, embedding=embedding)
        key = self._key(user_id, tenant_id)
        episodes = self._episodes.setdefault(key, [])
        episodes.append(episode_store)
        episodes.sort(key=lambda item: item.episode.importance, reverse=True)
        if len(episodes) > self._max_episodes:
            self._episodes[key] = episodes[: self._max_episodes]
        return episode

    async def query(
        self,
        text: str,
        *,
        user_id: str,
        top_k: int = 5,
        threshold: float = 0.5,
        tenant_id: str | None = None,
    ) -> list[Episode]:
        key = self._key(user_id, tenant_id)
        episodes = self._episodes.get(key, [])
        if not episodes:
            return []
        query_embedding = await self._embedder.embed(text)
        scored: list[tuple[float, Episode]] = []
        for stored in episodes:
            similarity = _cosine_similarity(query_embedding, stored.embedding)
            score = similarity * 0.7 + stored.episode.importance * 0.3
            if score >= threshold:
                scored.append((score, stored.episode))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [episode for _score, episode in scored[:top_k]]

    def _score_importance(
        self,
        content: str,
        response: str,
        *,
        user_feedback: float | None,
        l2_similarity: float,
    ) -> float:
        score = 0.3
        if user_feedback is not None:
            score = max(score, min(1.0, user_feedback))
        score += min(0.3, len(response) / 2000.0)
        score += min(0.2, (1.0 - l2_similarity) * 0.2)
        entities = re.findall(r"(?<![.\w])[A-Z][a-z]+", content)
        score += min(0.2, len(entities) * 0.05)
        return min(1.0, score)

    @staticmethod
    def _key(user_id: str, tenant_id: str | None) -> str:
        return f"{tenant_id or 'default'}:{user_id}"
