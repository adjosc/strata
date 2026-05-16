"""Tier A — deterministic playbook executor for known task patterns."""

from __future__ import annotations

import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from strata.contracts import AgentRequest, CostRecord, Tier, TierResponse, tier_response
from strata.memory.hierarchy import MemoryContext
from strata.tiers.tier_1_triage import _contains_word
from strata.tools.registry import ToolRegistry


class Trigger(BaseModel):
    """How to match an incoming request to a playbook."""

    intent: str | None = None
    keywords: list[str] = Field(default_factory=list)
    regex: str | None = None
    min_confidence: float = 0.0


class Branch(BaseModel):
    """Conditional branch to another playbook state."""

    when: str
    next_state: str


class PlaybookState(BaseModel):
    """A single state in a playbook FSM."""

    name: str
    action: Literal["call_tool", "respond", "branch", "transition"]
    tool_name: str | None = None
    tool_args_template: dict[str, Any] | None = None
    response_template: str | None = None
    branches: list[Branch] | None = None
    next_state: str | None = None


class Playbook(BaseModel):
    """Declarative Tier A handler."""

    name: str
    description: str
    triggers: list[Trigger]
    states: list[PlaybookState]
    initial_state: str


class PlaybookExecutor:
    """Executes YAML-defined playbooks without LLM calls."""

    def __init__(self, tool_registry: ToolRegistry) -> None:
        self._tool_registry = tool_registry
        self._playbooks: list[Playbook] = []

    def load_playbooks_from_dir(self, path: str) -> None:
        """Load all YAML playbooks from a directory."""
        directory = Path(path)
        for file_path in sorted(directory.glob("*.yaml")):
            with file_path.open(encoding="utf-8") as handle:
                raw = yaml.safe_load(handle)
            if isinstance(raw, dict):
                self._playbooks.append(Playbook.model_validate(raw))

    async def can_handle(self, request: AgentRequest) -> tuple[bool, Playbook | None]:
        """Return whether any playbook matches the request."""
        intent = str(request.metadata.get("intent", ""))
        for playbook in self._playbooks:
            if self._matches_playbook(playbook, request.content, intent):
                return True, playbook
        return False, None

    async def execute(
        self,
        playbook: Playbook,
        request: AgentRequest,
        memory_context: MemoryContext,
    ) -> TierResponse[str]:
        """Execute a matched playbook to completion."""
        start = time.perf_counter()
        state_map = {state.name: state for state in playbook.states}
        current: str | None = playbook.initial_state
        context: dict[str, str] = {
            "content": request.content,
            "trace_id": request.trace_id,
            "now": datetime.now(UTC).isoformat(),
            "memory": memory_context.as_prompt_block(),
        }
        tools_called: list[str] = []
        final_text = ""

        while current:
            state = state_map.get(current)
            if state is None:
                return self._failure_response(
                    request,
                    f"Unknown state: {current}",
                    start,
                    tools_called,
                )

            if state.action == "branch":
                current = self._resolve_branch(state, context)
                if current is None:
                    return self._failure_response(request, "Branch resolution failed", start, tools_called)
                continue

            if state.action == "transition":
                current = state.next_state
                if current is None:
                    return self._failure_response(request, "Missing next_state", start, tools_called)
                continue

            if state.action == "call_tool":
                tool_name = state.tool_name or ""
                tools_called.append(tool_name)
                try:
                    tool = self._tool_registry.get(tool_name)
                except KeyError:
                    return self._failure_response(
                        request,
                        f"Tool not found: {tool_name}",
                        start,
                        tools_called,
                    )
                args = self._render_template_dict(state.tool_args_template or {}, context)
                result = await tool.execute(**args)
                if not result.success:
                    return self._failure_response(
                        request,
                        result.error or "tool failed",
                        start,
                        tools_called,
                    )
                context["tool_output"] = str(result.output)
                current = state.next_state
                if current is None:
                    return self._failure_response(request, "Missing next_state", start, tools_called)
                continue

            if state.action == "respond":
                final_text = self._render_template(state.response_template or "", context)
                break

            return self._failure_response(request, f"Unsupported action: {state.action}", start, tools_called)

        latency_ms = (time.perf_counter() - start) * 1000
        return tier_response(
            result=final_text,
            confidence=1.0,
            cost_incurred=CostRecord(latency_ms=latency_ms, tools_called=tools_called),
            tier_used=Tier.PLAYBOOK,
            trace_id=request.trace_id,
        )

    async def plan(
        self,
        request: AgentRequest,
        memory_context: MemoryContext,
    ) -> TierResponse[str]:
        """Match and execute a playbook, or escalate if none match."""
        matched, playbook = await self.can_handle(request)
        if not matched or playbook is None:
            return tier_response(
                result="",
                confidence=0.0,
                escalate=True,
                escalation_reason="No matching playbook",
                cost_incurred=CostRecord(),
                tier_used=Tier.PLAYBOOK,
                trace_id=request.trace_id,
            )
        return await self.execute(playbook, request, memory_context)

    def _matches_playbook(self, playbook: Playbook, content: str, intent: str) -> bool:
        lowered = content.lower()
        for trigger in playbook.triggers:
            if trigger.intent is not None and trigger.intent != intent:
                continue
            keyword_hit = not trigger.keywords or any(
                _contains_word(lowered, word) for word in trigger.keywords
            )
            regex_hit = True
            if trigger.regex:
                regex_hit = bool(re.search(trigger.regex, content, re.IGNORECASE))
            if keyword_hit and regex_hit:
                return True
        return False

    def _resolve_branch(self, state: PlaybookState, context: dict[str, str]) -> str | None:
        for branch in state.branches or []:
            if branch.when.lower() in context.get("content", "").lower():
                return branch.next_state
        return state.next_state

    def _render_template(self, template: str, context: dict[str, str]) -> str:
        return template.format(**{key: context.get(key, "") for key in self._placeholders(template)})

    def _render_template_dict(
        self,
        template: dict[str, Any],
        context: dict[str, str],
    ) -> dict[str, Any]:
        rendered: dict[str, Any] = {}
        for key, value in template.items():
            if isinstance(value, str):
                rendered[key] = self._render_template(value, context)
            else:
                rendered[key] = value
        return rendered

    @staticmethod
    def _placeholders(template: str) -> list[str]:
        return [match.group(1) for match in re.finditer(r"\{(\w+)\}", template)]

    def _failure_response(
        self,
        request: AgentRequest,
        reason: str,
        start: float,
        tools_called: list[str],
    ) -> TierResponse[str]:
        latency_ms = (time.perf_counter() - start) * 1000
        return tier_response(
            result="",
            confidence=0.0,
            escalate=True,
            escalation_reason=reason,
            cost_incurred=CostRecord(latency_ms=latency_ms, tools_called=tools_called),
            tier_used=Tier.PLAYBOOK,
            trace_id=request.trace_id,
        )
