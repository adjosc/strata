"""Shared LLM planner loop for Tier B/C/D."""

from __future__ import annotations

import re
import time
import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from strata.streaming.cancellation import CancellationToken
from strata.streaming.events import StreamEvent, StreamEventType

from strata.contracts import (
    AgentRequest,
    CostRecord,
    RequestContext,
    Tier,
    TierResponse,
    tier_response,
)
from strata.memory.hierarchy import MemoryContext
from strata.observability import metrics, span
from strata.safety.engine import SafetyEngine
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import Tool, ToolRegistry


@runtime_checkable
class AnthropicMessagesClient(Protocol):
    """Subset of the Anthropic messages API used by LLM planners."""

    async def create(self, **kwargs: Any) -> Any:
        """Create a message."""


@dataclass
class ExtendedThinkingConfig:
    """Extended thinking parameters for Tier D."""

    enabled: bool = False
    budget_tokens: int = 32000


class LLMPlannerBase(ABC):
    """Abstract plan-execute-reflect loop with tool use."""

    _CONFIDENCE_RE = re.compile(r"<confidence>\s*([\d.]+)\s*</confidence>", re.IGNORECASE)
    _ESCALATE_RE = re.compile(r"<escalate>\s*(.*?)\s*</escalate>", re.IGNORECASE | re.DOTALL)

    def __init__(
        self,
        model: str,
        tool_registry: ToolRegistry,
        permission_gate: PermissionGate,
        safety_engine: SafetyEngine,
        *,
        client: AnthropicMessagesClient | None = None,
        max_steps: int = 20,
        latency_budget_ms: float | None = None,
        extended_thinking: ExtendedThinkingConfig | None = None,
    ) -> None:
        self._model = model
        self._tool_registry = tool_registry
        self._permission_gate = permission_gate
        self._safety_engine = safety_engine
        self._client = client
        self._max_steps = max_steps
        self._latency_budget_ms = latency_budget_ms
        self._extended_thinking = extended_thinking or ExtendedThinkingConfig()

    @property
    @abstractmethod
    def tier(self) -> Tier:
        """Tier this planner serves."""

    @abstractmethod
    def build_system_prompt(self, memory_context: MemoryContext, tools: list[dict[str, Any]]) -> str:
        """Build the system prompt for this tier."""

    def filter_tools(self, tools: list[Tool]) -> list[Tool]:
        """Return tools available to this planner (override in Tier B)."""
        return [tool for tool in tools if self.tier in tool.meta.permitted_tiers]

    async def plan_stream(
        self,
        request: AgentRequest,
        memory_context: MemoryContext,
        *,
        cancel: CancellationToken | None = None,
    ) -> AsyncIterator[StreamEvent]:
        """Stream plan execution events; ends with RESPONSE_PARTIAL."""
        result = await self.plan(request, memory_context)
        text = str(result.result)
        chunk_size = max(1, len(text) // 5) if text else 1
        for i in range(0, len(text), chunk_size):
            if cancel is not None:
                cancel.check()
            yield StreamEvent(
                type=StreamEventType.RESPONSE_TOKEN,
                trace_id=request.trace_id,
                data={"token": text[i : i + chunk_size]},
            )
        yield StreamEvent(
            type=StreamEventType.RESPONSE_PARTIAL,
            trace_id=request.trace_id,
            data={"tier_response": result.model_dump()},
        )

    async def plan(
        self,
        request: AgentRequest,
        memory_context: MemoryContext,
    ) -> TierResponse[str]:
        """Run the tool-use loop and return a tier response."""
        if self._client is None:
            msg = f"Anthropic client is required for {self.__class__.__name__}"
            raise RuntimeError(msg)

        async with span("tier.plan", tier=self.tier.name):
            start = time.perf_counter()
            cost = CostRecord()
            tools_called: list[str] = []
            tool_failures = 0
            context = RequestContext.from_request(request)
            messages: list[dict[str, Any]] = [{"role": "user", "content": request.content}]
            tool_schemas = self._tool_schemas()
            final_text = ""
            completed = False

            for _step in range(self._max_steps):
                if self._latency_budget_ms is not None:
                    elapsed_ms = (time.perf_counter() - start) * 1000
                    if elapsed_ms >= self._latency_budget_ms:
                        final_text = final_text or "Latency budget exceeded."
                        break

                create_kwargs = self._build_create_kwargs(
                    memory_context,
                    tool_schemas,
                    messages,
                )
                response = await self._client.create(**create_kwargs)
                cost += self._extract_usage_cost(response)

                blocks = getattr(response, "content", [])
                tool_uses = [b for b in blocks if _block_type(b) == "tool_use"]
                text_blocks = [b for b in blocks if _block_type(b) == "text"]

                if tool_uses:
                    messages.append({"role": "assistant", "content": blocks})
                    tool_results: list[dict[str, Any]] = []
                    for tool_use in tool_uses:
                        tool_name = str(_block_attr(tool_use, "name", ""))
                        tool_id = str(_block_attr(tool_use, "id", ""))
                        tool_input = _block_attr(tool_use, "input", {}) or {}
                        tools_called.append(tool_name)

                        async with span("tool.call", tool=tool_name):
                            try:
                                tool = self._tool_registry.get(tool_name)
                            except KeyError:
                                tool_results.append(
                                    _tool_error(tool_id, f"Unknown tool: {tool_name}"),
                                )
                                tool_failures += 1
                                continue

                            async with span("safety.check", tool=tool_name):
                                safety = await self._safety_engine.evaluate_action(
                                    tool,
                                    tool_input,
                                    context,
                                )
                            if not safety.allowed:
                                for flag in safety.flags:
                                    metrics.inc_safety_veto(flag.rule_name)
                                tool_results.append(
                                    _tool_error(
                                        tool_id,
                                        f"Safety veto: {'; '.join(safety.veto_reasons)}",
                                    ),
                                )
                                tool_failures += 1
                                continue

                            gate = self._permission_gate.check(
                                tool,
                                tool_input,
                                self.tier,
                                context,
                            )
                            if not gate.allowed:
                                tool_results.append(
                                    _tool_error(tool_id, f"Permission denied: {gate.reason}"),
                                )
                                tool_failures += 1
                                continue

                            self._permission_gate.record_call(tool_name)
                            result = await tool.execute(**tool_input)
                            cost += result.cost
                            if not result.success:
                                tool_failures += 1
                            tool_results.append(
                                {
                                    "type": "tool_result",
                                    "tool_use_id": tool_id,
                                    "content": str(
                                        result.output if result.success else result.error,
                                    ),
                                    "is_error": not result.success,
                                },
                            )

                    messages.append({"role": "user", "content": tool_results})
                    continue

                if text_blocks:
                    final_text = "\n".join(
                        str(_block_attr(block, "text", "")) for block in text_blocks
                    ).strip()
                    completed = True
                    break

            if not completed:
                final_text = final_text or "Unable to complete within step budget."

            confidence, escalate, escalation_reason = self._parse_tags(final_text)
            if not completed:
                confidence = min(confidence, 0.4)
            if tool_failures:
                confidence = max(0.0, confidence - 0.1 * tool_failures)

            async with span("safety.check", phase="final_response"):
                safety = await self._safety_engine.evaluate_response(final_text, context)
            if not safety.allowed:
                for flag in safety.flags:
                    metrics.inc_safety_veto(flag.rule_name)
                return tier_response(
                    result=final_text,
                    confidence=0.0,
                    escalate=True,
                    escalation_reason="; ".join(safety.veto_reasons),
                    cost_incurred=cost,
                    safety_flags=safety.flags,
                    tier_used=self.tier,
                    trace_id=request.trace_id,
                )

            latency_ms = (time.perf_counter() - start) * 1000
            cost.latency_ms += latency_ms
            cost.tools_called = tools_called
            metrics.observe_latency(self.tier.name, latency_ms)
            metrics.inc_cost(self.tier.name, cost.dollars)

            return tier_response(
                result=_strip_tags(final_text, self._CONFIDENCE_RE, self._ESCALATE_RE),
                confidence=confidence,
                escalate=escalate,
                escalation_reason=escalation_reason,
                cost_incurred=cost,
                safety_flags=safety.flags,
                tier_used=self.tier,
                trace_id=request.trace_id,
            )

    def _build_create_kwargs(
        self,
        memory_context: MemoryContext,
        tool_schemas: list[dict[str, Any]],
        messages: list[dict[str, Any]],
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": 1024,
            "system": self.build_system_prompt(memory_context, tool_schemas),
            "messages": messages,
            "tools": tool_schemas or None,
        }
        if self._extended_thinking.enabled:
            kwargs["thinking"] = {
                "type": "enabled",
                "budget_tokens": self._extended_thinking.budget_tokens,
            }
        return kwargs

    def _tool_schemas(self) -> list[dict[str, Any]]:
        all_tools = self._tool_registry.list_for_tier(self.tier)
        filtered = self.filter_tools(all_tools)
        return [
            {
                "name": tool.meta.name,
                "description": tool.meta.description,
                "input_schema": tool.meta.input_schema,
            }
            for tool in filtered
        ]

    def _extract_usage_cost(self, response: Any) -> CostRecord:
        usage = getattr(response, "usage", None)
        if usage is None:
            return CostRecord()
        return CostRecord(
            tokens_in=int(getattr(usage, "input_tokens", 0)),
            tokens_out=int(getattr(usage, "output_tokens", 0)),
        )

    def _parse_tags(self, text: str) -> tuple[float, bool, str | None]:
        confidence = 0.75
        match = self._CONFIDENCE_RE.search(text)
        if match:
            try:
                confidence = float(match.group(1))
            except ValueError:
                confidence = 0.75
        confidence = max(0.0, min(1.0, confidence))

        escalate = False
        escalation_reason: str | None = None
        esc = self._ESCALATE_RE.search(text)
        if esc:
            escalate = True
            escalation_reason = esc.group(1).strip()
        return confidence, escalate, escalation_reason


def _block_type(block: Any) -> str:
    return str(getattr(block, "type", block.get("type", "") if isinstance(block, dict) else ""))


def _block_attr(block: Any, name: str, default: Any) -> Any:
    if isinstance(block, dict):
        return block.get(name, default)
    return getattr(block, name, default)


def _strip_tags(text: str, confidence_re: re.Pattern[str], escalate_re: re.Pattern[str]) -> str:
    text = confidence_re.sub("", text)
    text = escalate_re.sub("", text)
    return text.strip()


def _tool_error(tool_id: str, message: str) -> dict[str, Any]:
    return {
        "type": "tool_result",
        "tool_use_id": tool_id,
        "content": message,
        "is_error": True,
    }


def new_span_id() -> str:
    return str(uuid.uuid4())
