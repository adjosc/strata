"""MemoryStack composing L0–L3 with gather and write policies."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from strata.contracts import AgentRequest
from strata.memory.l0_working import WorkingMemory
from strata.memory.l1_conversation import ConversationBuffer
from strata.memory.l2_backend import InMemorySemanticBackend, SemanticBackend
from strata.memory.l2_semantic import SemanticMatch
from strata.memory.l3_episodic import Episode, EpisodicMemory
from strata.observability import span


class MemoryContext(BaseModel):
    """Structured memory gathered for a planner invocation."""

    l0: str = ""
    l1: list[dict[str, str]] = Field(default_factory=list)
    l2: list[SemanticMatch] = Field(default_factory=list)
    l3: list[Episode] = Field(default_factory=list)

    def as_prompt_block(self) -> str:
        """Format memory sections for inclusion in planner prompts."""
        parts: list[str] = []
        if self.l0:
            parts.append(f"[Working memory]\n{self.l0}")
        if self.l1:
            turns = "\n".join(f"{m['role']}: {m['content']}" for m in self.l1)
            parts.append(f"[Recent conversation]\n{turns}")
        if self.l2:
            hits = "\n".join(
                f"Q: {match.input_text}\nA: {match.response_text}" for match in self.l2
            )
            parts.append(f"[Semantic cache hits]\n{hits}")
        if self.l3:
            episodes = "\n".join(f"- {ep.summary}" for ep in self.l3)
            parts.append(f"[Episodic memory]\n{episodes}")
        return "\n\n".join(parts)


class MemoryStack:
    """Composes L0–L3 memory backends with tenant isolation."""

    def __init__(
        self,
        *,
        l0: WorkingMemory | None = None,
        l1: ConversationBuffer | None = None,
        l2: SemanticBackend | None = None,
        l3: EpisodicMemory | None = None,
        l2_threshold: float = 0.78,
        l2_top_k: int = 5,
        l2_write_confidence_threshold: float = 0.85,
        l3_importance_threshold: float = 0.5,
    ) -> None:
        self.l0 = l0 or WorkingMemory()
        self.l1 = l1 or ConversationBuffer()
        self.l2 = l2 or InMemorySemanticBackend()
        self.l3 = l3 or EpisodicMemory()
        self.l2_threshold = l2_threshold
        self.l2_top_k = l2_top_k
        self.l2_write_confidence_threshold = l2_write_confidence_threshold
        self.l3_importance_threshold = l3_importance_threshold

    async def gather_context(self, request: AgentRequest, scope: list[str]) -> MemoryContext:
        """Gather memory from the requested levels only."""
        context = MemoryContext()
        tenant_id = request.tenant_id
        if "l0" in scope:
            async with span("memory.l0", trace_id=request.trace_id):
                self.l0.set(request.trace_id, "user_request", request.content)
                context.l0 = self.l0.as_context_string(request.trace_id)
        if "l1" in scope and request.session_id:
            async with span("memory.l1", trace_id=request.trace_id):
                session_key = self._session_key(request)
                context.l1 = self.l1.to_messages(session_key)
        if "l2" in scope:
            async with span("memory.l2", trace_id=request.trace_id):
                context.l2 = await self.l2.query(
                    request.content,
                    top_k=self.l2_top_k,
                    threshold=self.l2_threshold,
                    tenant_id=tenant_id,
                )
        if "l3" in scope and request.user_id:
            async with span("memory.l3", trace_id=request.trace_id):
                context.l3 = await self.l3.query(
                    request.content,
                    user_id=request.user_id,
                    top_k=3,
                    threshold=self.l3_importance_threshold,
                    tenant_id=tenant_id,
                )
        return context

    async def write(
        self,
        request: AgentRequest,
        response: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Write conversation history and optionally semantic/episodic entries."""
        meta = dict(metadata or {})
        tenant_id = request.tenant_id
        if request.session_id:
            session_key = self._session_key(request)
            self.l1.append(session_key, "user", request.content)
            self.l1.append(session_key, "assistant", response)

        confidence = float(meta.get("confidence", 0.0))
        success = bool(meta.get("success", True))
        if success and confidence >= self.l2_write_confidence_threshold:
            await self.l2.write(
                request.content,
                response,
                meta,
                tenant_id=tenant_id,
            )

        if request.user_id and success and confidence >= 0.6:
            l2_sim = await self.l2_hit_rate(request.content, tenant_id=tenant_id)
            await self.l3.write_episode(
                user_id=request.user_id,
                content=request.content,
                response=response,
                l2_similarity=l2_sim,
                tenant_id=tenant_id,
            )

        self.l0.clear(request.trace_id)

    async def l2_hit_rate(self, text: str, *, tenant_id: str | None = None) -> float:
        """Return best similarity score for novelty estimation."""
        matches = await self.l2.query(text, top_k=1, threshold=0.0, tenant_id=tenant_id)
        if not matches:
            return 0.0
        return matches[0].similarity

    @staticmethod
    def _session_key(request: AgentRequest) -> str:
        tenant = request.tenant_id or "default"
        session = request.session_id or "default"
        return f"{tenant}:{session}"
