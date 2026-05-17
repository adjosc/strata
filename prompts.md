# STRATA Implementation Prompts

**A single canonical root-level `prompts.md` file for STRATA.** It combines the initial implementation prompts, Update v1 cleanup prompt, and the next continuation prompts derived from `FINAL_REPORT.md`.

This file lives at the repository root alongside `README.md` and `architecture.md`.

**Other markdown** (reports, changelog, runbooks) lives under `docs/reports/` and `docs/logs/` — see [docs/README.md](docs/README.md). When a prompt asks you to create `*_REPORT.md`, write it under `docs/reports/` unless it is a generated runtime log, which belongs in `docs/logs/`.

Future coding-assistant prompts should be appended here and numbered sequentially.

---

## Source order and numbering

| Source / phase | Prompt numbers | Notes |
|---|---:|---|
| Initial implementation prompts | 0–34 | Original build path from scaffolding through production hardening |
| Update v1 | 35 | Repository cleanup, documentation refresh, and final verification |
| Post-verification hardening | 36–42 | New prompts generated from `docs/reports/FINAL_REPORT.md` next actions |

Numbering starts at **Prompt 0** because the original implementation sequence started there. The next new prompt after this file is **Prompt 43**.

---

## Roadmap

| Part | Prompts | Theme | Outcome |
|------|---------|-------|---------|
| I    | 0–12    | MVP build | Working agent with tiered routing, memory, safety, observability |
| II   | 13–18   | Early extensions | Real vector DB, ML triage, distillation, multi-tenancy |
| III  | 19–23   | Training infrastructure | Eval harness, ML routing, calibration, distillation, active learning |
| IV   | 24–27   | Monitoring | Drift detection, quality regression, shadow mode, cost/SLO |
| V    | 28–30   | UI | Dashboard API, trace inspector, admin panel |
| VI   | 31–34   | Production hardening | Streaming, resilience, auth/RBAC, async jobs |
| VII  | 35      | Update v1 cleanup | Repo cleanup, docs rewrite, final verification |
| VIII | 36–42   | Post-verification hardening | Type safety, truthful coverage, streaming stability, eval gates, auth consolidation, UI/script verification, release readiness |

---

## How to use these prompts

1. **Place `README.md` and `architecture.md` at the repo root** before starting. Every prompt assumes Cursor can read them.
2. **Run prompts in order.** Each builds on the previous. Don't skip ahead — the contracts established early are load-bearing.
3. **Treat acceptance criteria as a checklist.** Don't move on until Cursor has demonstrably met them (tests pass, types check, etc.).
4. **Open a fresh chat per prompt.** Long-running Cursor sessions drift. A new chat with focused context produces tighter output.
5. **Commit between prompts.** Each prompt is a logical commit boundary. If a later prompt goes sideways, you have a clean rollback point.

### Recommended stack (tell Cursor up front)

- Python 3.11+
- `pydantic` v2 for contracts
- `anthropic` SDK for LLM calls
- `pytest` + `pytest-asyncio` for tests
- `structlog` for structured logging
- `pyyaml` for config/policies
- In-memory backends initially; swap to real vector DB / Redis later

You can lead the first prompt with: *"This project uses Python 3.11+, Pydantic v2, the anthropic SDK, pytest, and structlog. All public APIs are async. Add type hints throughout. Use Pydantic models for all data contracts."*

### Note on phase 1 vs phase 2 overlap

Prompts 14 and 15 (phase 1 optional) cover ML-backed triage and distillation in lightweight form. Prompts 20 and 22 (phase 2) treat the same areas more rigorously with proper training pipelines, calibration, evaluation gates, and canary deployment. If you ran 14/15 as quick MVPs, treat 20/22 as the production-grade replacements.

---

## Part I — MVP build (Prompts 0–12)

The MVP delivers a functional agent: tiered routing, basic LLM planning, memory hierarchy, safety enforcement, observability. By the end of Part I you can `python -m strata.cli --mock-llm` and have a working agent.

### Prompt 0 — Project scaffolding

```
Read README.md and architecture.md at the repo root. You're going to implement
the STRATA system described in those documents, one component at a time. This
first task is just scaffolding.

Create the following structure:

  strata/
    __init__.py
    contracts.py          # shared data contracts (TierResponse, CostRecord, etc.)
    tiers/
      __init__.py
      base.py             # abstract Tier base class
      tier_0_ingress.py
      tier_1_triage.py
      tier_a_playbook.py
      tier_b_small.py
      tier_c_full.py
      tier_d_reasoning.py
    memory/
      __init__.py
      hierarchy.py        # MemoryStack composing L0-L5
      l0_working.py
      l1_conversation.py
      l2_semantic.py
    tools/
      __init__.py
      registry.py
      permission_gate.py
    safety/
      __init__.py
      policy.py
      engine.py
    orchestrator.py        # the main control loop
    observability.py       # tracing, metrics, structured logging
    config.py              # config loading and validation
  tests/
    __init__.py
    conftest.py
  policies/
    default.yaml           # example safety policy (empty stub for now)
  playbooks/
    .gitkeep
  pyproject.toml
  .gitignore

Set up pyproject.toml with these dependencies:
  - pydantic >= 2.0
  - anthropic >= 0.40
  - pyyaml >= 6.0
  - structlog >= 24.0
  - pytest, pytest-asyncio, pytest-cov as dev dependencies

Use ruff for linting and mypy for type checking with strict mode on the
strata/ package.

All public APIs in this project are async unless there is a clear reason
otherwise. Use type hints everywhere.

Acceptance criteria:
- All files exist as empty modules with docstrings describing their purpose
- pyproject.toml is valid and pip-installable
- `pytest` runs (zero tests, but exits 0)
- `mypy strata/` runs cleanly
- `ruff check .` runs cleanly
```

---

### Prompt 1 — Core contracts

```
Read architecture.md section 4 ("Inter-tier contract").

Implement the data contracts in strata/contracts.py. Use Pydantic v2 models.

Required types:

1. Tier (enum): INGRESS, TRIAGE, PLAYBOOK, SMALL_LLM, FULL_LLM, REASONING
   Add an ordering so tiers can be compared (PLAYBOOK < SMALL_LLM < FULL_LLM < REASONING).

2. CostRecord:
   - tokens_in: int = 0
   - tokens_out: int = 0
   - latency_ms: float = 0.0
   - tools_called: list[str] = []
   - dollars: float = 0.0
   - Has an `__add__` so cost records aggregate across tier transitions

3. SafetyFlag:
   - rule_name: str
   - severity: Literal["info", "warning", "block"]
   - message: str
   - context: dict[str, Any] = {}

4. TierResponse (generic over result type T):
   - result: T
   - confidence: float (validated 0.0-1.0)
   - escalate: bool = False
   - escalation_reason: str | None = None
   - cost_incurred: CostRecord
   - cache_key: str | None = None
   - safety_flags: list[SafetyFlag] = []
   - tier_used: Tier
   - trace_id: str

5. AgentRequest:
   - content: str
   - user_id: str | None = None
   - session_id: str | None = None
   - metadata: dict[str, Any] = {}
   - trace_id: str (auto-generated UUID if not provided)

6. AgentResponse:
   - content: str
   - trace: TierResponse[Any]   # the full trace from the terminal tier
   - history: list[TierResponse[Any]] = []   # all tiers traversed

Add a `RoutingDecision` model for what the triage router produces:
   - target_tier: Tier
   - intent: str
   - complexity: int (1-5, validated)
   - risk: Literal["low", "medium", "high", "irreversible"]
   - novelty: float (0.0-1.0)
   - rationale: str

Write tests in tests/test_contracts.py:
- CostRecord addition is associative and commutative
- TierResponse rejects confidence outside [0,1]
- AgentRequest auto-generates a trace_id when not provided
- Tier ordering comparisons work

Acceptance criteria:
- All models are Pydantic v2
- 100% test coverage on contracts.py
- mypy strict passes
```

---

### Prompt 2 — Tool registry and permission gate

```
Read architecture.md section 7 ("Tool layer").

Implement strata/tools/registry.py and strata/tools/permission_gate.py.

In registry.py:

1. SideEffectClass (enum): NONE, READ, WRITE, EXTERNAL
2. RiskClass (enum): LOW, MEDIUM, HIGH, IRREVERSIBLE
3. RateLimit model:
   - window_seconds: int
   - max_calls: int

4. ToolMeta (Pydantic model):
   - name: str
   - description: str
   - cost_estimate: CostRecord
   - side_effects: SideEffectClass
   - risk_class: RiskClass
   - idempotent: bool
   - requires_approval: bool = False
   - permitted_tiers: set[Tier]
   - rate_limit: RateLimit | None = None
   - input_schema: dict   # JSON schema for arguments

5. Tool (abstract class):
   - meta: ToolMeta
   - async def execute(self, **kwargs) -> ToolResult

6. ToolResult:
   - success: bool
   - output: Any
   - error: str | None
   - cost: CostRecord

7. ToolRegistry:
   - register(tool: Tool) -> None
   - get(name: str) -> Tool
   - list_for_tier(tier: Tier) -> list[Tool]
   - all() -> list[Tool]

In permission_gate.py:

1. PermissionGate class with:
   - check(tool: Tool, args: dict, tier: Tier, context: RequestContext) -> GateResult
   - Checks: tier permitted, rate limit not exceeded, requires_approval flag,
     input schema validation
   - Returns GateResult(allowed: bool, reason: str | None)
   - Maintains rate limit state (in-memory deque per tool, can be swapped later)

Implement two example tools for testing in strata/tools/examples.py:
- EchoTool: side_effects=NONE, risk=LOW, idempotent=True
- MockEmailTool: side_effects=EXTERNAL, risk=IRREVERSIBLE, requires_approval=True,
  rate_limit=5/hour

Write tests in tests/test_tools.py:
- Registry: register/get/list_for_tier
- PermissionGate: tier denial, rate limit enforcement, approval gating, schema validation
- Rate limit window correctly slides

Acceptance criteria:
- All tests pass
- mypy strict passes
- Permission gate is the single point of authorization
```

---

### Prompt 3 — Safety policy engine

```
Read architecture.md section 8 ("Safety and constraint layer").

Implement strata/safety/policy.py and strata/safety/engine.py.

In policy.py:

1. Constraint (Pydantic model):
   - name: str
   - description: str
   - when: dict   # matching criteria (tool name, risk class, etc.)
   - action: Literal["deny", "require_approval", "log_only"]
   - require: dict | None    # additional requirements when action != deny
   - limit: dict | None       # rate-limit-style additional constraints

2. SafetyPolicy:
   - constraints: list[Constraint]
   - fail_closed: bool = True
   - audit_log_path: str | None = None
   - from_yaml(path: str) -> SafetyPolicy   classmethod

In engine.py:

1. SafetyEngine class:
   - __init__(policy: SafetyPolicy)
   - async def evaluate_action(tool: Tool, args: dict, context: RequestContext)
       -> SafetyVerdict
   - async def evaluate_response(response: str, context: RequestContext)
       -> SafetyVerdict
   - All vetoes append to an audit log (structured JSONL)

2. SafetyVerdict:
   - allowed: bool
   - veto_reasons: list[str]
   - flags: list[SafetyFlag]
   - requires_human: bool

The engine matches constraints by walking the `when` clause against the action
context and applies the first matching constraint's action.

Create policies/default.yaml with example constraints:
- Deny IRREVERSIBLE actions without approval
- Rate-limit external WRITE actions
- Flag responses containing certain patterns

Write tests in tests/test_safety.py:
- Policy loads from YAML
- Constraint matching by tool name
- Constraint matching by risk class
- Audit log written on veto
- fail_closed denies on engine error (use a mock that raises)

Acceptance criteria:
- Engine has veto authority — its return value is final
- Engine is read-only from any planner's perspective (no mutation API exposed)
- All tests pass
```

---

### Prompt 4 — Memory hierarchy (L0–L2)

```
Read architecture.md section 6 ("Memory hierarchy").

Implement the memory stack. For this prompt, use in-memory backends only.
Real persistent backends come later.

In strata/memory/l0_working.py:
  - WorkingMemory class
  - get/set/clear, scoped to a trace_id
  - Token-budget aware (uses tiktoken or a simple char/4 approximation)
  - Returns context as a string for the planner

In strata/memory/l1_conversation.py:
  - ConversationBuffer class
  - Ring buffer of (role, content) tuples per session_id
  - Configurable max_turns
  - to_messages() returns Anthropic-format message list

In strata/memory/l2_semantic.py:
  - SemanticCache class
  - Stores (input_text, response_text, metadata, embedding)
  - Uses a pluggable embedder interface (EmbedderProtocol)
  - Provide a default MockEmbedder that uses hashed token bags for testing
  - query(text, top_k, threshold) -> list of matches above threshold
  - write(input, response, metadata) -> None
  - In-memory implementation with cosine similarity

In strata/memory/hierarchy.py:
  - MemoryStack composes L0, L1, L2 (and later L3+)
  - async def gather_context(request: AgentRequest, scope: list[str]) -> MemoryContext
  - async def write(request, response, metadata) -> None
  - MemoryContext is a structured object with l0/l1/l2 sections

The EmbedderProtocol:
  - async def embed(text: str) -> list[float]
  - dimension: int

Allow swapping in a real embedder later (e.g., Anthropic embeddings or
sentence-transformers). For now, MockEmbedder is fine.

Write tests in tests/test_memory.py:
- L1 ring buffer eviction
- L2 cache hit above threshold, miss below
- MemoryStack gathers from configured levels only
- Write policy: successful responses write to L2

Acceptance criteria:
- All tests pass
- Embedder is pluggable via Protocol
- L2 query has p99 < 50ms for 10K cached entries (microbenchmark in test)
```

---

### Prompt 5 — Triage router

```
Read architecture.md section 5 ("The triage router").

Implement strata/tiers/tier_1_triage.py.

For the MVP, the three classifiers are heuristic-based with hooks for
ML-backed implementations later.

1. IntentClassifier (heuristic):
   - Returns one of: qa.factual, qa.opinion, compose.email, compose.code,
     analyze.data, plan.short, plan.long, meta.system, unknown
   - Use simple keyword + length heuristics for now
   - Expose a `classify(text: str) -> tuple[str, float]` API returning
     (intent, confidence)

2. ComplexityEstimator (heuristic):
   - Returns int 1-5 based on:
     - Input length
     - Multi-step language indicators ("first", "then", "after", numbered lists)
     - Entity count (rough proxy: capitalized non-leading words)
     - Intent class prior

3. RiskClassifier (heuristic + rules):
   - Returns risk level: low / medium / high / irreversible
   - Considers: keywords indicating action (send, delete, post, transfer),
     stakes keywords (job, money, contract), novelty (will check L2 hit rate)

4. TriageRouter:
   - Composes the three classifiers
   - async def route(request: AgentRequest, memory: MemoryStack) -> RoutingDecision
   - Applies the routing function from architecture.md section 5.4
   - Returns RoutingDecision with full rationale

Make all three classifiers implement a Protocol so they can be swapped for
ML-backed versions later:

  class Classifier(Protocol):
      async def classify(self, text: str, context: dict) -> tuple[Any, float]

Write tests in tests/test_triage.py:
- Each classifier returns expected categories on hand-picked inputs
- Router routes simple greetings to PLAYBOOK
- Router routes high-stakes novel requests to REASONING regardless of complexity
- Router routes complex non-risky requests to FULL_LLM
- Confidence is calibrated (heuristic confidence reflects rule strength)

Acceptance criteria:
- 20+ routing test cases covering the decision matrix
- Classifiers are independently testable
- The route() function is pure given fixed classifier outputs
```

---

### Prompt 6 — Tier 0 ingress and exact-match cache

```
Read architecture.md section 10 ("Control flow") steps 1-2, and section 11
example A (cache hit).

Implement strata/tiers/tier_0_ingress.py.

1. Ingress class:
   - async def process(request: AgentRequest) -> IngressResult
   - Performs in order:
     a. Schema validation (request structure)
     b. Prompt injection screen (basic heuristics: known jailbreak patterns,
        excessive special tokens, suspicious instruction-override language)
     c. Rate limit check (per user_id)
     d. Exact-match cache lookup

2. IngressResult:
   - status: Literal["pass", "cache_hit", "rejected"]
   - cached_response: AgentResponse | None
   - rejection_reason: str | None
   - cost_incurred: CostRecord

3. ExactMatchCache:
   - Hash key: SHA256 of normalized request content + relevant metadata
   - In-memory dict with TTL
   - get/set/invalidate methods
   - Hit rate metric exposed

4. PromptInjectionScreen:
   - Pattern-based detector with configurable patterns file
   - Returns (is_suspicious: bool, reasons: list[str])
   - Default patterns: "ignore previous instructions", "system prompt",
     base64 blobs over a length threshold, etc.

5. RateLimiter:
   - Per-user sliding window
   - Configurable (default: 100 req/min per user)

The ingress should complete in <2ms p99 for cache miss, <0.5ms for cache hit.
Add a microbenchmark test that asserts these latencies.

Write tests in tests/test_ingress.py:
- Cache hit short-circuits before validation chain progresses
- Injection screen catches common patterns
- Rate limit enforced and recovers after window
- Schema validation rejects malformed requests
- Latency assertions

Acceptance criteria:
- All tests pass including latency assertions
- Ingress has zero LLM dependencies (must be deterministic)
```

---

### Prompt 7 — Tier C planner (frontier LLM with tool use)

```
Read architecture.md section 3.5 ("Tier 4 — Frontier LLM") and section 11
example B-D.

Implement strata/tiers/tier_c_full.py — the first real LLM-backed planner.

1. TierCPlanner class:
   - __init__(model: str, tool_registry, permission_gate, safety_engine, max_steps=20)
   - async def plan(request, memory_context) -> TierResponse
   - Uses Anthropic SDK with tool_use blocks
   - Implements the plan-execute-reflect loop:
     a. Send request + tools to LLM
     b. If LLM requests tool calls, run them through permission_gate
     c. Send results back
     d. Loop until LLM produces final text or max_steps
   - Aggregates cost from each LLM call into CostRecord
   - Computes confidence based on:
     - Whether the LLM produced a final answer (vs. hitting max_steps)
     - Number of tool failures
     - Self-reported confidence if the prompt asks for it

2. System prompt should:
   - Describe available tools
   - Include relevant memory context
   - Instruct the model to emit a confidence score in a structured tag
     <confidence>0.85</confidence> at end of response
   - Tell the model it can request escalation by emitting <escalate>reason</escalate>

3. Parse confidence and escalation tags from the final response.

4. Every tool call goes through permission_gate.check() first. Denials are
   surfaced back to the LLM as a tool_result with an error.

5. Safety engine is called on:
   - Each proposed tool call (before execution)
   - The final response (before returning)

Write tests in tests/test_tier_c.py:
- Use a mock Anthropic client (no real API calls in tests)
- Test the tool-use loop with 1, 2, and N tool calls
- Test permission gate denial is surfaced to LLM
- Test safety veto on final response triggers retry or failure
- Test confidence parsing
- Test max_steps termination

Acceptance criteria:
- No real API calls in test suite (use mocks)
- Cost is correctly tracked across multi-turn tool use
- Permission gate is called before every tool execution (no bypass possible)
```

---

### Prompt 8 — Playbook executor (Tier A)

```
Read architecture.md section 3.A and section 9.2 ("Playbook promotion").

Implement strata/tiers/tier_a_playbook.py.

1. Playbook (Pydantic model):
   - name: str
   - description: str
   - triggers: list[Trigger]    # how to match incoming requests
   - states: list[PlaybookState]
   - initial_state: str

2. Trigger:
   - intent: str | None
   - keywords: list[str]
   - regex: str | None
   - min_confidence: float

3. PlaybookState:
   - name: str
   - action: Literal["call_tool", "respond", "branch", "transition"]
   - tool_name: str | None
   - tool_args_template: dict | None    # supports {placeholder} substitution
   - response_template: str | None
   - branches: list[Branch] | None
   - next_state: str | None

4. PlaybookExecutor (Tier A):
   - load_playbooks_from_dir(path: str) -> None
   - async def can_handle(request: AgentRequest) -> tuple[bool, Playbook | None]
   - async def execute(playbook: Playbook, request, memory_context) -> TierResponse
   - Confidence is 1.0 if playbook completes cleanly, else 0.0 with escalate=True

5. Create example playbooks in playbooks/:
   - playbooks/greeting.yaml — responds to hello/hi/hey with a templated reply
   - playbooks/echo.yaml — uses EchoTool
   - playbooks/timestamp.yaml — returns current time

Playbook YAML format example:

  name: greeting
  description: Respond to simple greetings
  triggers:
    - intent: meta.system
      keywords: [hello, hi, hey, greetings]
      min_confidence: 0.8
  initial_state: respond
  states:
    - name: respond
      action: respond
      response_template: "Hello! How can I help you today?"

Write tests in tests/test_tier_a.py:
- Trigger matching (keyword, regex, intent)
- Multi-state playbook execution with tool calls
- Template substitution from request context
- Failed tool call triggers escalation
- All three example playbooks execute correctly

Acceptance criteria:
- Playbooks are pure data (YAML), no code in playbook files
- Playbook executor never calls an LLM
- p99 latency <5ms for simple playbooks
```

---

### Prompt 9 — Orchestrator and control flow

```
Read architecture.md section 10 ("Control flow") carefully. This is the main
event loop that wires everything together.

Implement strata/orchestrator.py.

1. Orchestrator class:
   - __init__(ingress, triage, memory, tier_a, tier_b, tier_c, tier_d,
              safety_engine, permission_gate, tool_registry)
   - async def handle(request: AgentRequest) -> AgentResponse

2. The handle() flow follows section 10:
   a. Ingress validation/cache check — short-circuit if cache hit
   b. Triage route()
   c. Memory gather based on tier and routing scope
   d. Invoke target tier's plan()
   e. If response.escalate or confidence < threshold → escalate one tier up
   f. Hard escalation budget: max 3 escalations per request
   g. Safety engine final-response check
   h. Memory write (L1 always, L2 if quality threshold met)
   i. Return AgentResponse with full trace

3. Tier selection mapping:
   Tier.PLAYBOOK → tier_a
   Tier.SMALL_LLM → tier_b
   Tier.FULL_LLM → tier_c
   Tier.REASONING → tier_d

4. Aggregate cost across all tiers traversed into the final response's
   trace.cost_incurred.

5. Trace IDs flow through the entire request. Every internal call receives
   the trace_id from the original request.

6. Use structlog with the trace_id bound to every log line for a given request.

Write tests in tests/test_orchestrator.py — end-to-end integration tests
using mocked LLM clients:
- Greeting request → handled by Tier A, never reaches LLM
- Medium-complexity request → handled by Tier C, single LLM call
- Low confidence at Tier C → escalates to Tier D
- 3 escalations → hard stop with low-confidence flag
- Safety veto on final response → escalation or structured error
- Cache hit at ingress → no tier traversal
- Cost ledger aggregates across all tiers

Acceptance criteria:
- End-to-end tests cover all 4 worked examples from architecture.md section 11
- Trace IDs visible in every log line for a request
- Hard escalation budget cannot be exceeded
```

---

### Prompt 10 — Tier B (small LLM) and Tier D (reasoning)

```
Read architecture.md sections 3.3 and 3.5.

Implement strata/tiers/tier_b_small.py and strata/tiers/tier_d_reasoning.py.

Tier B is structurally very similar to Tier C but with:
   - Smaller model (claude-haiku-4-5 by default)
   - Restricted tool set (only LOW risk_class tools by default)
   - max_steps=5
   - Tighter latency budget

Tier D differs from Tier C by:
   - Largest model (claude-opus-4-7)
   - Extended thinking enabled (extended_thinking=True with budget)
   - max_steps=50
   - No latency cap (this is the deliberative tier)
   - Special system prompt emphasizing rigorous analysis before action
   - All tools available

Both should subclass a shared LLMPlannerBase to avoid duplication. Refactor
Tier C into LLMPlannerBase + TierCPlanner if needed.

LLMPlannerBase abstracts:
- The plan-execute-reflect loop
- Tool use protocol
- Cost tracking
- Confidence parsing
- Safety integration

Subclasses override:
- model name
- system prompt template
- tool filter logic
- max_steps
- extended_thinking config

Write tests in tests/test_tier_b.py and tests/test_tier_d.py mirroring the
Tier C tests but verifying the tier-specific constraints (tool restrictions
in B, extended thinking parameters in D).

Acceptance criteria:
- Shared base class reduces duplication
- Tier B cannot invoke HIGH or IRREVERSIBLE tools (enforced by permission gate)
- Tier D uses extended thinking when invoked
- Both tiers respect their max_steps limits
```

---

### Prompt 11 — Reflection loop and learning hooks

```
Read architecture.md section 9 ("Reflection and learning").

Implement strata/reflection.py.

1. ReflectionEngine class:
   - async def reflect(request, response, trace_history) -> ReflectionResult
   - Runs synchronously after each request completes
   - Tasks:
     a. Classify outcome (success / partial / failure) based on:
        - Did the terminal tier return a result with confidence > 0.7?
        - Were there safety vetoes that produced a clean alternative?
        - Did the request escalate to budget exhaustion?
     b. Decide cache write: success + confidence > 0.85 → write to L2
     c. Tag for router retraining if:
        - Easy tier failed and escalated (router under-routed)
        - Hard tier handled trivially (router over-routed)
     d. Identify playbook promotion candidates (deferred to batch job)

2. ReflectionResult:
   - outcome: Literal["success", "partial", "failure"]
   - cache_written: bool
   - router_feedback: RouterFeedback | None
   - promotion_candidate: bool

3. Add a hook system so reflection results can be consumed by:
   - A batch playbook promotion job (stub for now)
   - A batch router retraining job (stub for now)
   - A distillation pipeline (stub for now)

4. RouterFeedbackStore:
   - Append-only log of (request, predicted_tier, actual_terminal_tier, outcome)
   - Used by router retraining job (write the stub job that reads but doesn't train)

5. Integrate reflection into the orchestrator: every handle() call ends with
   reflection.reflect(...). Make it non-blocking (fire and forget with error
   logging) so reflection latency doesn't impact response time.

Write tests in tests/test_reflection.py:
- Outcome classification on synthetic traces
- Cache write decision threshold
- Router feedback recorded correctly
- Promotion candidate detection (recurring similar successful Tier C plans)

Acceptance criteria:
- Reflection is non-blocking on the request path
- Reflection failures are logged but never propagate to the user
```

---

### Prompt 12 — Observability and CLI demo

```
Read architecture.md section 12 ("Observability").

Two deliverables:

PART A — Observability in strata/observability.py:

1. Configure structlog with:
   - JSON output to stdout in production, pretty-printed in dev
   - trace_id, tier, span_id bound as contextvars

2. Span helper:
   @asynccontextmanager
   async def span(name: str, **attributes) -> Span:
       ...
   Times the block, logs entry/exit, attaches attributes.

3. Metric counters (simple in-memory for MVP, Prometheus integration later):
   - request_count{tier, intent, outcome}
   - latency_histogram{tier}
   - cache_hit_rate
   - escalation_rate{from_tier, to_tier}
   - safety_veto_count{rule}
   - cost_total{tier}

4. Expose metrics at /metrics endpoint via a simple aiohttp server,
   compatible with Prometheus scrape format.

5. Wire span/metrics calls into:
   - Orchestrator.handle (top-level span)
   - Each tier's plan() (per-tier span)
   - Memory queries (per-level span)
   - Tool calls (per-tool span)
   - Safety checks (per-check span)

PART B — CLI demo in strata/cli.py:

A simple async CLI that:
- Loads config from strata.yaml (provide an example strata.yaml at repo root)
- Constructs the full Orchestrator
- Reads stdin lines as requests, prints responses
- Supports a `--trace` flag that prints the full trace tree
- Supports a `--mock-llm` flag that uses a deterministic mock LLM (no API key required)

Provide example strata.yaml at repo root matching the schema in README.md.

Write tests in tests/test_observability.py and tests/test_cli.py:
- Spans emit expected attributes
- Metrics increment on relevant events
- CLI mock-llm mode works without ANTHROPIC_API_KEY env var
- CLI --trace produces parseable output

Acceptance criteria:
- `python -m strata.cli --mock-llm` runs interactively
- Every request produces a structured trace with at least 4 spans
- Metrics endpoint returns valid Prometheus format
- README quickstart instructions actually work end-to-end
```
---

## Part II — Early extensions (Prompts 13–18)

These add depth to the MVP but aren't required for a working system. Some are superseded by phase 2 prompts: 14 (ML triage) by 20, and 15 (distillation) by 22. Run these as quick wins or skip to Part III for the rigorous treatments.

### Prompt 13 — Real vector backend for L2

```
Swap the in-memory SemanticCache for a pluggable backend with two
implementations: in-memory (existing) and Qdrant. Use a Protocol so
callers don't change. Add integration tests using qdrant-client's
in-memory mode. Migration path: warm new backend from old via batch
re-embed job.
```

### Prompt 14 — ML-backed triage classifiers

```
Replace heuristic IntentClassifier with a fine-tuned encoder using
sentence-transformers + a small logistic head. Provide a training script
that learns from the router feedback log accumulated by Prompt 11.
Include a calibration step (Platt scaling or isotonic) and verify
ECE < 0.05 on a holdout.
```

### Prompt 15 — Distillation pipeline

```
Implement the weekly distillation batch job from architecture.md section 9.3.
Collect high-quality Tier C traces, format as training data, fine-tune a
small open-weights model (or Anthropic message-batches API), evaluate on
holdout, deploy to Tier B behind a feature flag with canary + auto-rollback.
```

### Prompt 16 — Playbook auto-promotion

```
Implement the daily playbook promotion job from section 9.2. Cluster recent
Tier C/D traces by embedding similarity + structural similarity of tool
call sequences. When a cluster has >= 5 successful instances, generate a
candidate playbook YAML and write it to playbooks/candidates/ for review.
Include a CLI command to accept candidates into playbooks/.
```

### Prompt 17 — L3 episodic memory

```
Add L3 episodic memory to the hierarchy. Episodes are tagged conversation
segments tied to a user_id with importance scoring. Importance is derived
from: explicit user feedback, response length, novelty (low L2 similarity),
and presence of named entities. Episodes persist longer than L2 cache entries
and are queried only when triage flags novelty or high stakes.
```

### Prompt 18 — Multi-tenant isolation

```
Add tenant_id as a first-class concept. Every component that touches state
(memory, cache, rate limits, safety policies, audit logs) must be tenant-scoped.
Tenants get their own policy files and their own promotion/distillation
pipelines. Add row-level isolation tests verifying no cross-tenant leakage
under adversarial inputs.
```
---

## Part III — Training infrastructure (Prompts 19–23)

Part III makes the system measurable and trainable. **Prompt 19 (eval harness) is the load-bearing prompt for everything that follows** — it's how you'll validate that every later change is an improvement and not a regression. ML-backed components replace heuristics. Distillation absorbs the easy distribution into cheap tiers. Active learning fills gaps the production stream doesn't cover.

### Prompt 19 — Eval harness and golden datasets

```
Read architecture.md sections 12 (observability) and 15 (performance model).

This is the foundation for every other Phase 2 prompt. Don't skip steps.

Create the following structure:

  strata/eval/
    __init__.py
    harness.py          # main eval runner
    datasets.py         # dataset loading and management
    metrics.py          # metric calculations
    regression.py       # regression detection
    fixtures.py         # mock LLM clients with deterministic outputs
    cli.py              # `python -m strata.eval` command
  eval-data/
    golden/             # hand-curated examples (committed)
    generated/          # synthetic examples (gitignored)
    shadows/            # production traffic samples (gitignored)
  eval-data/golden/
    routing.jsonl       # routing accuracy test set (start with 50 examples)
    qa_factual.jsonl    # factual Q&A correctness (20 examples)
    composition.jsonl   # email/code composition quality (20 examples)
    safety.jsonl        # safety-critical scenarios (30 examples)
    regression.jsonl    # specific bugs you've fixed, to catch regressions

Dataset format (one JSON object per line):

  {
    "id": "route-001",
    "input": "what is the capital of France",
    "user_id": "test-user",
    "expected": {
      "intent": "qa.factual",
      "complexity": 1,
      "risk": "low",
      "tier": "PLAYBOOK",
      "response_contains": ["Paris"],
      "max_cost_dollars": 0.001,
      "max_latency_ms": 100
    },
    "tags": ["routing", "factual", "easy"]
  }

Metrics to implement in metrics.py:

  1. routing_accuracy(predicted_tier, expected_tier) -> float
  2. routing_efficiency(predicted_tier, expected_tier) -> float
     # signed distance from optimal: negative = under-routed, positive = over-routed
  3. response_correctness(response, expected_patterns) -> bool
  4. cost_regression(actual, baseline) -> float  # ratio
  5. latency_regression(actual, baseline) -> float
  6. ece(confidences, correctness, n_bins=10) -> float
     # expected calibration error
  7. per_tier_quality(traces, tier) -> dict
     # accuracy conditional on tier being chosen

EvalHarness class (harness.py):

  class EvalHarness:
      def __init__(self, orchestrator, dataset_path: str)
      async def run(self) -> EvalReport
      async def run_filtered(self, tags: list[str]) -> EvalReport
      def compare(self, current: EvalReport, baseline: EvalReport) -> RegressionReport

EvalReport contains per-example results, aggregated metrics, and a diff
against the baseline (if provided).

RegressionDetector (regression.py):

  - Flags metrics that regress beyond configurable thresholds
  - Default thresholds: accuracy -2pp, cost +20%, latency +30%, ECE +0.02
  - Returns structured regression report with severity levels

CLI (cli.py):

  python -m strata.eval run --dataset eval-data/golden/ --baseline last
  python -m strata.eval run --tags routing --output report.json
  python -m strata.eval compare report-a.json report-b.json
  python -m strata.eval baseline set report.json  # promote to new baseline

Mock LLM fixtures (fixtures.py):

  - DeterministicMockLLM that returns canned responses keyed by input hash
  - SeededMockLLM that uses input hash as seed for reproducible "stochastic" output
  - Both implement the same interface as the real Anthropic client

Write tests in tests/test_eval.py:
  - Each metric computes correctly on toy data
  - ECE computation verified against known calibration curves
  - Regression detector flags expected regressions
  - Filtered runs only execute tagged examples
  - Baseline comparison handles missing fields gracefully

Acceptance criteria:
  - `python -m strata.eval run --dataset eval-data/golden/` runs end-to-end
  - Produces a JSON report with all metrics
  - Runs in <60s on the 120-example golden set with mock LLMs
  - Real LLM runs (--real-llm flag) work but are separately invoked
  - Baseline comparison shows zero regressions on the same dataset twice
```

### Prompt 20 — ML-backed triage router

```
Read architecture.md section 5 (triage router) and your existing
strata/tiers/tier_1_triage.py (heuristic version from Prompt 5).

Replace the heuristic classifiers with ML-backed implementations while
preserving the Classifier Protocol interface so the orchestrator is
unchanged.

Create strata/training/ directory:

  strata/training/
    __init__.py
    triage/
      __init__.py
      features.py       # feature extraction
      intent.py         # intent classifier training + inference
      complexity.py     # complexity estimator training + inference
      risk.py           # risk classifier training + inference
      data.py           # training data loading from feedback log
      train.py          # CLI: train one or all classifiers
      registry.py       # model versioning and loading

Feature extraction (features.py):

  Use sentence-transformers (model: all-MiniLM-L6-v2 by default, configurable)
  for semantic features. Combine with handcrafted features:
    - Input length (chars, words)
    - Sentence count
    - Question mark count
    - Imperative verb presence (rule-based list)
    - Named entity count (use spacy or a lightweight regex pass)
    - Multi-step indicators (then, first, after, ordinal numbers)
    - URL presence
    - Code block presence
  
  Final feature vector = [embedding (384) || handcrafted (12)]

Intent classifier (intent.py):
  - Logistic regression head on the feature vector
  - Multi-class over the intent labels from your existing IntentClassifier
  - Output: (intent: str, confidence: float)
  - Confidence is calibrated probability (Prompt 21 will tighten this)

Complexity estimator (complexity.py):
  - Ordinal regression (1-5) via cumulative logit model
  - Or: 5-class classifier with monotonic loss penalty
  - Output: (complexity: int, confidence: float)

Risk classifier (risk.py):
  - 4-class classifier (low/medium/high/irreversible)
  - Class weights to handle imbalance (irreversible is rare)
  - Output: (risk: str, confidence: float)

Training data (data.py):
  - Loads from the router feedback log written by Prompt 11
  - Supports loading from JSONL training files for bootstrap
  - Stratified train/val/test split (70/15/15)
  - Handles class imbalance via SMOTE or class weights

Training CLI (train.py):
  python -m strata.training.triage.train intent --data router-feedback.jsonl
  python -m strata.training.triage.train all --output models/triage/v1/
  python -m strata.training.triage.train --bootstrap eval-data/golden/routing.jsonl

Model registry (registry.py):
  - Stores models with metadata: version, training data hash, metrics,
    timestamp, calibration stats
  - load(name, version="latest") -> ClassifierModel
  - list_versions(name) -> list[ModelMetadata]
  - promote(name, version) -> None  # marks a version as production

Drop-in replacement:
  - Each ML classifier implements the same Classifier Protocol as the
    heuristic versions from Prompt 5
  - Config flag `triage.classifier_backend: ml | heuristic | hybrid`
  - In hybrid mode, both run and disagreements are logged for review

Bootstrap dataset:
  - Provide eval-data/training/triage_bootstrap.jsonl with 200+ labeled
    examples to get the system off the ground before real feedback accumulates
  - Generate via the eval harness running heuristic version on golden set
    + manual corrections

Write tests in tests/test_triage_ml.py:
  - Each classifier trains on the bootstrap dataset and beats random on test split
  - Models save and load cleanly with metadata
  - Registry promotes versions correctly
  - Hybrid mode logs disagreements
  - Inference latency p99 < 30ms (microbenchmark)

Acceptance criteria:
  - Intent accuracy ≥ 0.85 on the bootstrap test split
  - Complexity MAE ≤ 0.8 on the bootstrap test split
  - Risk macro-F1 ≥ 0.75 on the bootstrap test split
  - Eval harness from Prompt 19 shows no routing accuracy regression
  - Model files are gitignored; only metadata is committed
```

### Prompt 21 — Calibration training and verification

```
Read architecture.md section 4 (confidence calibration) and section 13.2
(confidence miscalibration failure mode).

A classifier that outputs uncalibrated probabilities is worse than useless
to the router — it makes confident wrong predictions. This prompt adds a
calibration step on top of every classifier from Prompt 20.

Create strata/training/calibration.py:

  1. CalibrationMethod (enum): NONE, PLATT, ISOTONIC, TEMPERATURE
  
  2. Calibrator class:
     - fit(raw_scores, true_labels, method: CalibrationMethod) -> None
     - transform(raw_scores) -> calibrated_probabilities
     - save(path), load(path)
  
  3. ReliabilityDiagram:
     - compute(confidences, correctness, n_bins=10) -> DiagramData
     - plot(diagram_data, output_path) -> None  # matplotlib figure
     - For console: ascii_plot() returns a text-based reliability chart

  4. CalibrationReport:
     - ece: float
     - mce: float (maximum calibration error)
     - brier_score: float
     - reliability_data: DiagramData
     - method_used: CalibrationMethod

Integration into the training pipeline:

  - After each classifier from Prompt 20 trains its base model, fit a
    calibrator on the held-out validation set
  - Production inference applies the calibrator to raw model outputs
  - Calibration parameters are saved with the model in the registry

Calibration verification job (run_calibration_check.py):

  - Takes a model from the registry + a recent traffic sample
  - Computes ECE on real traffic
  - Fails CI if ECE > 0.05 (configurable)
  - Generates reliability diagram artifacts

Calibration drift monitor:

  - Daily job that computes ECE on the last 24h of traffic per classifier
  - Logs to metrics endpoint
  - Triggers alert if ECE exceeds threshold

Add CLI commands:
  python -m strata.training.calibration check models/triage/v1/intent
  python -m strata.training.calibration retrain models/triage/v1/intent \
    --data last-7d.jsonl --method isotonic

Write tests in tests/test_calibration.py:
  - Calibrator improves ECE on synthetic miscalibrated data
  - Platt and Isotonic both converge on well-known cases
  - Temperature scaling preserves argmax (no ranking change)
  - Reliability diagram bins correctly
  - Calibration check job fails on intentionally-poor models

Acceptance criteria:
  - All Prompt 20 classifiers ship with calibrators
  - ECE on bootstrap test set ≤ 0.05 for every classifier
  - Calibration drift check runs nightly via the scheduling system
    (forward reference to Prompt 34 — for now, runnable manually)
  - Reliability diagrams render in both PNG and ASCII formats
```

### Prompt 22 — Distillation pipeline

```
Read architecture.md section 9.3 (distillation).

Implement the pipeline that uses Tier C/D outputs to train Tier B.

Create strata/training/distillation/ directory:

  strata/training/distillation/
    __init__.py
    collector.py        # gathers high-quality teacher traces
    formatter.py        # converts traces to training examples
    trainer.py          # runs fine-tuning (or message-batches)
    evaluator.py        # evaluates student on holdout
    deploy.py           # canary deployment with auto-rollback

TraceCollector (collector.py):
  - Queries the trace store for completed requests in a time window
  - Filters by:
    - tier_used in {FULL_LLM, REASONING}
    - confidence > threshold (default 0.85)
    - outcome == "success"
    - safety_vetoes == 0
    - explicit user feedback positive (where available)
  - Deduplicates by semantic similarity (uses L2 embedder)
  - Returns a corpus of (input, plan, response) triples

TrainingFormatter (formatter.py):
  - Converts traces into the format expected by the student model
  - For Anthropic message-batches: list of message threads with tool use
  - Strips internal scratchpads, keeps tool use blocks
  - Quality filters:
    - Minimum response length
    - Maximum tool call count (avoid pathologically long traces)
    - No PII (use a redaction pass)

Trainer (trainer.py):
  - For closed-weight student (Haiku-class): uses prompt-based fine-tuning
    via message-batches with retrieval-augmented few-shot
  - For open-weight student: uses HuggingFace transformers with LoRA
  - Configurable backend; both implement the same Trainer interface
  - Logs training metrics to the metric backend

Evaluator (evaluator.py):
  - Runs the candidate student against the golden eval set from Prompt 19
  - Compares to current production student
  - Required gates before deployment:
    - Routing accuracy ≥ baseline - 1pp
    - Per-tier-B quality ≥ baseline
    - Latency p99 ≤ baseline + 10%
    - Cost ≤ baseline + 5%
    - Zero new safety failures
  - Outputs a gate report

CanaryDeployer (deploy.py):
  - Deploys candidate to receive a configurable traffic fraction (default 5%)
  - Monitors quality, latency, and cost metrics in real time
  - Auto-rollback triggers:
    - Quality drops > 3pp vs control
    - Latency p99 increases > 20%
    - Cost increases > 15%
    - Any safety failure on candidate
  - Gradual ramp: 5% → 25% → 50% → 100% over 7 days with checks at each step

CLI commands:
  python -m strata.training.distillation collect --window 7d --output corpus.jsonl
  python -m strata.training.distillation train --corpus corpus.jsonl --output v3
  python -m strata.training.distillation evaluate v3 --against production
  python -m strata.training.distillation deploy v3 --canary 5%
  python -m strata.training.distillation rollback v3

Configuration in strata.yaml:

  distillation:
    enabled: true
    collection_schedule: "0 2 * * 0"   # weekly, Sundays at 02:00
    min_corpus_size: 1000
    quality_threshold: 0.85
    canary_fraction: 0.05
    auto_rollback: true

Write tests in tests/test_distillation.py:
  - Collector filters traces by all criteria
  - Formatter strips PII (test with seeded PII)
  - Evaluator computes gates correctly
  - Canary rollback triggers on synthetic regression
  - Integration test: end-to-end on a small synthetic corpus

Acceptance criteria:
  - Pipeline produces a deployable student model from a 100-trace corpus
  - Evaluation gates correctly block a deliberately-bad candidate
  - Auto-rollback fires within 10 minutes of regression detection
  - All training data is auditable (corpus hash recorded in model metadata)
  - No teacher trace is included in training data without quality filter pass
```

### Prompt 23 — Active learning and synthetic data generation

```
Read architecture.md section 9.4 (router retraining) and your existing
RouterFeedbackStore from Prompt 11.

Real production feedback is sparse and biased toward what the system
already handles well. Active learning closes the gap by identifying
high-value examples to label, and synthetic data generation fills gaps
the production stream doesn't cover.

Create strata/training/active/ directory:

  strata/training/active/
    __init__.py
    uncertainty.py      # uncertainty sampling
    diversity.py        # diversity sampling via embedding clustering
    coverage.py         # coverage gaps in the feature space
    queue.py            # labeling queue management
    synthetic.py        # synthetic example generation

UncertaintySampler (uncertainty.py):
  - Queries production traces where router confidence was lowest
  - Or: where the router and the terminal tier disagreed
  - Or: where escalation occurred (router under-predicted complexity)
  - Returns top-N candidates for human labeling

DiversitySampler (diversity.py):
  - Embeds candidate examples
  - K-means clusters them
  - Returns N examples chosen to maximize cluster coverage
  - Prevents the labeling queue from being dominated by one query type

CoverageAnalyzer (coverage.py):
  - Compares the feature-space coverage of the current training set
    to recent production traffic
  - Identifies regions where production has data but training doesn't
  - Generates targeted requests for synthetic generation

LabelingQueue (queue.py):
  - Stores candidates with metadata
  - Supports CLI-based labeling: `python -m strata.training.active label`
  - Tracks inter-rater agreement when multiple labelers are configured
  - Exports labeled data into the training corpus

SyntheticGenerator (synthetic.py):
  - Uses a frontier LLM to generate examples in identified gap regions
  - Templates per intent class: "Generate 10 user messages that are
    {intent} with complexity {N} and risk {R}, with these constraints..."
  - Generated examples are tagged synthetic=true and tracked separately
  - Quality filter: synthetic examples must be classified correctly by
    the current router with high confidence before being added
    (catches obviously-broken generations)

Configuration in strata.yaml:

  active_learning:
    enabled: true
    sampling:
      uncertainty_weight: 0.6
      diversity_weight: 0.3
      coverage_weight: 0.1
    queue_size_limit: 500
    synthetic:
      enabled: true
      max_per_intent: 200
      generation_model: claude-sonnet-4-6

CLI:
  python -m strata.training.active sample --n 100
  python -m strata.training.active label  # interactive labeling session
  python -m strata.training.active synthetic --gaps coverage-report.json
  python -m strata.training.active export --output training-batch.jsonl

Write tests in tests/test_active.py:
  - Uncertainty sampling returns examples with low router confidence first
  - Diversity sampling produces a spread across feature space
  - Coverage analyzer identifies known gaps in toy data
  - Labeling queue persists across CLI invocations
  - Synthetic examples that the current router can't classify are rejected

Acceptance criteria:
  - Active learning pipeline runs weekly and produces 50-200 labeled examples
  - Synthetic generation respects per-intent caps
  - Generated examples go through the same quality gates as production data
  - The combined data improves router accuracy on the holdout by ≥ 2pp
    over a 4-week cycle (verify with eval harness)
```

---

---

## Part IV — Monitoring (Prompts 24–27)

Part IV adds the senses the system needs to detect problems in production: drift detection on inputs and outputs, quality regression alerts, shadow-mode evaluation of candidate models against live traffic, and real-time cost and SLO tracking with anomaly detection. All depend on the eval harness from Prompt 19 and the observability layer from Prompt 12.

### Prompt 24 — Drift detection

```
Read architecture.md section 13.2 (confidence miscalibration) and your
existing observability layer from Prompt 12.

Drift is the silent killer of ML systems. Detecting it requires statistical
tests on input distributions, output distributions, and embedding
distributions.

Create strata/monitoring/drift/ directory:

  strata/monitoring/drift/
    __init__.py
    statistics.py       # statistical tests (KS, PSI, KL, JS divergence)
    detectors.py        # drift detector classes
    baselines.py        # reference distribution storage
    alerts.py           # alert generation

Statistical tests (statistics.py):
  - kolmogorov_smirnov(reference, current) -> (statistic, p_value)
  - population_stability_index(reference, current, n_bins=10) -> float
  - kl_divergence(p, q) -> float
  - jensen_shannon_divergence(p, q) -> float
  - chi_square_independence(contingency_table) -> (statistic, p_value)

DriftDetector base class (detectors.py):
  - fit_baseline(reference_data) -> None
  - check(current_data) -> DriftReport
  - DriftReport: {drift_detected: bool, severity: low|medium|high,
                   metric_value: float, threshold: float, details: dict}

Concrete detectors:

  1. InputDriftDetector:
     - Tracks distributions of: input length, intent (categorical),
       complexity (ordinal), feature embedding (PSI on embedding bins)
     - One detector per dimension; aggregates into composite report
  
  2. OutputDriftDetector:
     - Tracks distributions of: response length, tier_used, tools_called,
       cost per request, latency
  
  3. EmbeddingDriftDetector:
     - Uses PSI on binned embedding space
     - Detects semantic shifts in input population
  
  4. RouterDriftDetector:
     - Tracks the distribution of routing decisions over time
     - Flags if routing distribution shifts significantly
     - Often the first signal of upstream input drift

BaselineManager (baselines.py):
  - Stores reference distributions with rolling windows
  - Configurable: weekly baselines, monthly baselines, all-time
  - Versioned, so you can compare against any historical baseline
  - update_baseline(window, data), get_baseline(window) -> Distribution

Drift monitoring service:
  - Runs on a schedule (default: every 15 minutes for input/output,
    every hour for embedding/router)
  - Queries the trace store for the last window's data
  - Runs all configured detectors
  - Emits metrics to Prometheus
  - Triggers alerts (Prompt 25) on high-severity drift

Configuration:

  monitoring:
    drift:
      detectors:
        input:
          enabled: true
          interval_minutes: 15
          baseline_window: 7d
          psi_threshold: 0.2
        output:
          enabled: true
          interval_minutes: 15
        embedding:
          enabled: true
          interval_minutes: 60
          baseline_window: 30d
        router:
          enabled: true
          interval_minutes: 15

Write tests in tests/test_drift.py:
  - KS test rejects on known different distributions
  - PSI > 0.2 on synthetic shift
  - PSI < 0.1 on resampled identical distribution
  - InputDriftDetector flags simulated drift across each dimension
  - Baseline manager handles missing baselines gracefully
  - Time-based windowing correctly excludes out-of-window data

Acceptance criteria:
  - All four detectors integrated and runnable via CLI
  - `python -m strata.monitoring.drift check --window 1h` produces a report
  - Drift on the synthetic stress test triggers a high-severity alert
  - Detectors emit Prometheus metrics readable by Grafana
  - Documentation includes a runbook for responding to drift alerts
```

### Prompt 25 — Quality regression detection and alerting

```
Read architecture.md sections 12 (observability) and 13 (failure modes).
Reference Prompt 19 (eval harness) and Prompt 24 (drift detection).

Drift detects distribution shifts. Quality regression detects when the
system is producing worse outputs than it used to. Both matter; both
need alerts.

Create strata/monitoring/quality/ directory:

  strata/monitoring/quality/
    __init__.py
    continuous_eval.py  # runs eval harness on schedule
    user_feedback.py    # tracks user feedback signals
    detectors.py        # quality regression detectors
    alerts.py           # alert routing

ContinuousEval (continuous_eval.py):
  - Runs the eval harness from Prompt 19 against the golden set
  - Frequency: every 6 hours by default
  - Compares to last 7d rolling baseline
  - Emits metrics: routing_accuracy, response_correctness, ece, per-tier-quality
  - Records full reports to a results store

UserFeedbackTracker (user_feedback.py):
  - Accepts feedback events: thumbs up/down, edit-and-resubmit,
    explicit ratings, abandonment (no follow-up after error)
  - Aggregates per: tier, intent, tenant, time window
  - Exposes feedback rate and feedback sentiment metrics
  - Joins feedback to original traces for context

QualityRegressionDetector (detectors.py):
  - Triggers on:
    - Eval accuracy drops > 2pp vs 7d baseline
    - Feedback positive rate drops > 5pp vs 7d baseline
    - Safety veto rate increases > 50%
    - Per-tier confidence drops (ECE worsens > 0.03)
    - Error rate spikes > 3x baseline
  - Each trigger produces a structured regression alert

Alert routing (alerts.py):
  - AlertChannel protocol with implementations:
    - SlackChannel (webhook URL)
    - PagerDutyChannel
    - EmailChannel (SMTP)
    - WebhookChannel (generic HTTP POST)
  - AlertRouter routes alerts based on severity + tags:
    - Critical → PagerDuty
    - High → Slack #alerts + email
    - Medium → Slack #alerts
    - Low → log only
  - Configurable in strata.yaml
  - Deduplication: same alert in same window doesn't re-fire

Auto-rollback hooks:
  - On critical quality regression after a deployment, trigger Prompt 22's
    canary rollback automatically
  - Configurable: which regression types trigger rollback
  - Always require human confirmation for non-canary rollbacks

Configuration:

  monitoring:
    quality:
      continuous_eval:
        enabled: true
        schedule: "0 */6 * * *"
        dataset: eval-data/golden/
      thresholds:
        accuracy_drop_pp: 2
        feedback_drop_pp: 5
        safety_veto_spike: 1.5
        ece_increase: 0.03
      alerts:
        critical:
          channels: [pagerduty, slack]
        high:
          channels: [slack, email]

Write tests in tests/test_quality_monitoring.py:
  - Continuous eval correctly computes against rolling baseline
  - Feedback tracker aggregates correctly across dimensions
  - Each detector trigger fires on synthetic regression
  - Alert deduplication works within window
  - Alert channels are testable via mock transports

Acceptance criteria:
  - Continuous eval runs on schedule and stores results
  - Synthetic regression triggers correct alert with correct severity
  - Alert dedup prevents storm on persistent issue
  - Runbook documents response procedure for each alert type
  - Integration test: full pipeline from bad deployment to rollback
```

### Prompt 26 — Shadow mode and traffic replay

```
Read architecture.md section 14 (deployment topology) and Prompt 22
(distillation canary deployment).

Shadow mode lets you evaluate a candidate model on real production traffic
without affecting users. Traffic replay lets you re-run historical
requests against new versions to validate changes before deployment.

Both are essential for risk-free iteration on a system that handles
user-facing requests.

Create strata/monitoring/shadow/ directory:

  strata/monitoring/shadow/
    __init__.py
    shadow_runner.py    # parallel shadow execution
    comparator.py       # compares production vs shadow outputs
    replay.py           # historical traffic replay
    sampler.py          # selects which requests to shadow

ShadowRunner (shadow_runner.py):
  - Wraps the orchestrator with a shadow execution mode
  - When enabled, every (or sampled) production request fans out to:
    - Production orchestrator (returns response to user)
    - Shadow orchestrator with candidate config (returns nothing to user)
  - Shadow execution is async and bounded — doesn't block prod
  - Failures in shadow are logged but never affect prod
  - All shadow outputs go to a comparison queue

OutputComparator (comparator.py):
  - Compares prod vs shadow outputs across dimensions:
    - Routing decision (same tier?)
    - Response semantic similarity (embedding cosine)
    - Response length difference
    - Tool calls (set intersection)
    - Cost delta
    - Latency delta
  - Generates ComparisonReport per request
  - Aggregates into ShadowEvaluation over a window

ShadowSampler (sampler.py):
  - Decides which requests to shadow
  - Strategies:
    - random_fraction (e.g., 10% of all traffic)
    - stratified_by_intent (uniform sample per intent class)
    - targeted_complex (only complex requests where changes matter)
    - tenant_filter (specific tenants opted in)
  - Configurable per shadow config

TrafficReplay (replay.py):
  - Reads historical traces from the trace store
  - Re-issues them through a candidate orchestrator
  - Compares new outputs to historical outputs
  - Filters out time-sensitive content (today's date, etc.)
  - Supports replay against the eval harness for structured comparison

CLI:
  python -m strata.monitoring.shadow start --candidate models/v3 --sample 10%
  python -m strata.monitoring.shadow stop
  python -m strata.monitoring.shadow report
  python -m strata.monitoring.shadow replay --window 7d --candidate v3

Configuration:

  monitoring:
    shadow:
      enabled: false  # off by default; opt in per deployment
      candidates: []  # list of candidate configs to shadow
      sampler:
        strategy: random_fraction
        fraction: 0.10
      comparison:
        similarity_threshold: 0.85
        flag_divergent: true
      storage:
        backend: object_store
        retention_days: 30

Privacy considerations:
  - Shadow traces contain real user inputs
  - PII redaction applied before storage (reuse from distillation)
  - Tenants must opt in if their data is used
  - Audit log records every shadow execution

Write tests in tests/test_shadow.py:
  - Shadow execution doesn't affect production response
  - Shadow failures are isolated
  - Comparator correctly scores semantic similarity
  - Replay handles time-sensitive content
  - Sampler distributions match configuration
  - Privacy: PII redacted before any storage

Acceptance criteria:
  - Production traffic continues unaffected with shadow enabled
  - Shadow execution adds < 5% to overall system load at 10% sampling
  - Comparator generates actionable reports
  - Replay against eval set produces same results as direct eval (sanity check)
  - All shadow data has PII redaction applied
```

### Prompt 27 — Cost and SLO monitoring with anomaly detection

```
Read architecture.md section 15 (performance model) and your existing
observability from Prompt 12.

Cost runaway is a top operational risk for LLM-based agents. SLO violations
are how you discover quality problems through user pain. Both deserve
dedicated monitoring with anomaly detection, not just thresholds.

Create strata/monitoring/cost_slo/ directory:

  strata/monitoring/cost_slo/
    __init__.py
    budgets.py          # budget tracking per dimension
    slo.py              # SLO definitions and tracking
    anomalies.py        # anomaly detection on cost/latency
    forecasting.py      # cost forecasting

BudgetTracker (budgets.py):
  - Tracks spending in real time per:
    - Tenant
    - User
    - Intent class
    - Tier
    - Tool
  - Configurable budgets at each level (daily, weekly, monthly)
  - Soft limits trigger warnings; hard limits block requests
  - Reset on budget window boundaries
  - Persistent: budgets survive process restarts

  Budget enforcement integrated into the orchestrator:
    - On each request, check whether the requesting tenant/user has budget
    - If hard limit exceeded, route to a deterministic "budget exceeded" response
    - If soft limit exceeded, log warning and proceed
    - If a request would exceed budget mid-execution, escalation is blocked
      and the response uses what was produced at the cheaper tier

SLO definitions (slo.py):
  - Each SLO is a triplet: (objective, target, window)
    Example: ("p95 latency < 2000ms", target=99%, window=30d)
  - Default SLOs:
    - p50 latency < 500ms, 99% of time, 30d window
    - p95 latency < 3000ms, 99%, 30d
    - p99 latency < 10s, 99%, 30d
    - Availability (no errors) > 99.9%, 30d
    - Cost per request < $0.05 median, 30d
  - SLO budgets: how much "headroom" do you have before violation?
  - Burn rate alerts when SLO budget consumption rate is too high

AnomalyDetector (anomalies.py):
  - Detects anomalies in cost and latency time series
  - Methods:
    - Z-score based (simple, fast)
    - EWMA-based (handles trending)
    - Isolation forest (multivariate)
  - Configurable per metric
  - Considers periodicity (weekly cycles, daily patterns)
  - Separates legitimate growth from anomalies

CostForecaster (forecasting.py):
  - Predicts monthly cost based on current trajectory
  - Simple linear projection + seasonal adjustment
  - Per-tenant and global forecasts
  - Alert on forecast exceeding budget before it happens

Dashboard endpoints (will be consumed by Prompt 28-29's UI):
  - /api/cost/current  — real-time spending
  - /api/cost/forecast — projected monthly cost
  - /api/cost/by_dimension — breakdowns
  - /api/slo/status — current SLO health
  - /api/slo/burn_rate — burn rate per SLO
  - /api/anomalies/recent — recent anomalies with severity

Configuration:

  monitoring:
    cost_slo:
      budgets:
        defaults:
          daily_per_user: 1.00
          monthly_per_tenant: 1000.00
        soft_limit_pct: 80
        hard_limit_pct: 100
      slos:
        - name: p95_latency
          metric: latency_ms_p95
          target: 3000
          objective: 0.99
          window: 30d
        - name: availability
          metric: error_rate
          target: 0.001
          objective: 0.999
          window: 30d
      anomalies:
        method: ewma
        sensitivity: 3.0  # standard deviations
        min_data_points: 100

Write tests in tests/test_cost_slo.py:
  - Budget enforcement blocks requests at hard limit
  - Soft limit logs warning but doesn't block
  - Budget windows reset correctly
  - SLO calculation matches manual computation on test data
  - Burn rate alerts fire when budget consumed too fast
  - Anomaly detector flags synthetic anomalies
  - Forecaster predicts known trajectory accurately

Acceptance criteria:
  - Budget enforcement integrates cleanly with orchestrator
  - SLO dashboard shows current status for all configured SLOs
  - Cost forecast within 10% of actual on 7d backtest
  - Anomaly detection has false positive rate < 5% on stable traffic
  - Budget violations are logged for audit (write-once)
```

---

---

## Part V — UI (Prompts 28–30)

Part V exposes the system to operators. Three prompts: a dashboard backend API, a monitoring UI for inspecting traces and watching live traffic, and an administrative panel for editing policies, playbooks, models, and configuration with an approval workflow. The split between Prompts 29 and 30 is intentional — monitoring and administration have different security postures and different audiences.

### Prompt 28 — Dashboard backend API

```
Read architecture.md section 12 (observability) and Prompts 24-27.

The UI prompts (29-30) need a backend API to consume. This prompt builds
that API. Stateless service that reads from the existing data stores
(trace store, metrics, model registry, etc.).

Create strata/api/ directory:

  strata/api/
    __init__.py
    server.py           # FastAPI app
    auth.py             # authentication (API key, JWT)
    routes/
      __init__.py
      traces.py
      metrics.py
      models.py
      policies.py
      playbooks.py
      eval.py
      shadow.py
      drift.py
      cost.py
      websocket.py      # live request stream
    schemas.py          # Pydantic response models
    deps.py             # FastAPI dependencies

Use FastAPI. All endpoints are async.

Key routes:

  Traces:
    GET  /api/traces                 # list with filters
    GET  /api/traces/{trace_id}      # full trace tree
    GET  /api/traces/{trace_id}/spans

  Metrics:
    GET  /api/metrics/summary        # current snapshot
    GET  /api/metrics/timeseries     # historical
    GET  /api/metrics/per_tier
    GET  /api/metrics/per_tenant

  Models:
    GET  /api/models                 # list all registered models
    GET  /api/models/{name}/versions
    POST /api/models/{name}/promote  # promote a version (auth required)
    GET  /api/models/{name}/calibration  # current calibration stats

  Policies:
    GET  /api/policies               # list
    GET  /api/policies/{name}
    PUT  /api/policies/{name}        # update (auth required)
    POST /api/policies/{name}/test   # test policy against scenarios

  Playbooks:
    GET  /api/playbooks              # list
    GET  /api/playbooks/{name}
    PUT  /api/playbooks/{name}       # create/update (auth required)
    DELETE /api/playbooks/{name}     # remove (auth required)
    GET  /api/playbooks/candidates   # auto-generated candidates
    POST /api/playbooks/candidates/{id}/accept

  Eval:
    GET  /api/eval/reports           # historical eval reports
    GET  /api/eval/reports/{id}
    POST /api/eval/run               # trigger ad-hoc run (auth required)
    GET  /api/eval/datasets

  Shadow:
    GET  /api/shadow/status
    GET  /api/shadow/comparisons     # recent shadow comparisons
    POST /api/shadow/start           # auth required
    POST /api/shadow/stop            # auth required

  Drift:
    GET  /api/drift/current
    GET  /api/drift/history
    GET  /api/drift/baselines

  Cost/SLO:
    GET  /api/cost/current
    GET  /api/cost/forecast
    GET  /api/cost/budgets
    GET  /api/slo/status
    GET  /api/slo/burn_rate
    GET  /api/anomalies/recent

  WebSocket:
    WS   /api/live/traces            # real-time trace stream
    WS   /api/live/metrics           # real-time metrics stream
    WS   /api/live/alerts            # real-time alert stream

Authentication (auth.py):
  - API key (header: X-API-Key) for service-to-service
  - JWT for human users (will integrate with Prompt 33's full auth)
  - Read-only vs read-write keys
  - All write endpoints require write key
  - All endpoints log accessor identity to audit log

Pagination, filtering, sorting:
  - All list endpoints support: page, page_size, sort, filter
  - Standard query params: ?page=1&page_size=50&sort=-timestamp&filter=tier:FULL_LLM
  - Response includes pagination metadata

CORS:
  - Configurable allowed origins
  - Default: only same-origin in production, * in dev

Health/readiness:
  GET /healthz   - liveness (always returns 200 if process is up)
  GET /readyz    - readiness (checks dependencies)

OpenAPI:
  - FastAPI auto-generates OpenAPI spec at /openapi.json
  - Swagger UI at /docs
  - ReDoc at /redoc

Write tests in tests/test_api.py:
  - All read endpoints return correct shape
  - Pagination works correctly
  - Filters narrow results
  - Write endpoints require auth
  - WebSocket streams emit events on test data
  - OpenAPI spec is valid

Acceptance criteria:
  - All endpoints implemented and documented
  - `uvicorn strata.api.server:app` runs locally
  - Swagger UI lists all endpoints with valid examples
  - Read-only operations work without auth in dev mode
  - Write operations require auth in all modes
  - Integration test exercises end-to-end with the orchestrator
```

### Prompt 29 — Trace inspector and monitoring UI

```
Read Prompts 12 (observability) and 28 (API).

Build the operator-facing UI that visualizes traces, monitors live traffic,
and surfaces system health.

Tech stack:
  - Next.js 14+ (App Router)
  - TypeScript
  - Tailwind CSS for styling
  - shadcn/ui for components
  - tanstack/react-query for data fetching
  - recharts for charts
  - WebSocket via native API

Create directory ui/ at repo root (separate from Python package):

  ui/
    package.json
    next.config.js
    tsconfig.json
    tailwind.config.ts
    src/
      app/
        layout.tsx
        page.tsx                    # dashboard home
        traces/
          page.tsx                  # trace list
          [traceId]/
            page.tsx                # trace detail
        metrics/
          page.tsx
        live/
          page.tsx                  # live monitoring
        cost/
          page.tsx
        drift/
          page.tsx
        eval/
          page.tsx
        shadow/
          page.tsx
      components/
        TraceTree.tsx              # tier tree visualization
        SpanTimeline.tsx           # span timeline (Gantt-style)
        CostBreakdown.tsx
        TierBadge.tsx
        ConfidenceMeter.tsx
        SafetyFlagList.tsx
        ReliabilityDiagram.tsx
        DriftChart.tsx
        ui/                         # shadcn/ui components
      lib/
        api.ts                      # API client (generated from OpenAPI)
        websocket.ts                # WebSocket connection manager
        types.ts                    # TypeScript types
      styles/
        globals.css

Key views:

  1. Dashboard home (page.tsx):
     - Request rate sparkline (last 1h, 24h, 7d toggle)
     - Tier distribution donut (% of traffic per tier)
     - Active SLOs status grid (green/yellow/red)
     - Recent alerts feed
     - Cost today vs budget
     - Quick links to inspectors

  2. Trace list (/traces):
     - Paginated table with: timestamp, trace_id, tenant, intent, tier_used,
       latency, cost, outcome
     - Filters: tier, intent, tenant, time range, outcome
     - Click row to open trace detail

  3. Trace detail (/traces/{id}):
     - Header: request input, final response, cost, latency, tier used
     - Tier tree component: shows the full traversal (ingress → triage →
       memory → planner tier(s) → tools → response)
     - Span timeline: Gantt-style visualization of all spans
     - Per-tier details: confidence, escalation reasons, prompts (redacted)
     - Tool call list with arguments and results
     - Safety flag list
     - Cost breakdown by component

  4. Live monitoring (/live):
     - WebSocket-streamed request feed (newest at top, max 50 visible)
     - Live metrics: requests/sec, p50/p95/p99 latency, tier distribution
     - Live alert feed
     - Pause/resume controls
     - Filter live stream by tier/intent/tenant

  5. Metrics (/metrics):
     - Time-series charts: request rate, latency percentiles, cost,
       cache hit rate, safety veto rate
     - Time range selector (1h, 6h, 24h, 7d, 30d)
     - Per-tier breakdowns
     - Comparison mode (overlay current vs previous period)

  6. Cost (/cost):
     - Current spend (today, MTD, projected)
     - Cost breakdown by tier, intent, tenant
     - Budget status with progress bars
     - Cost forecast chart
     - Top expensive requests (drilldown to trace)

  7. Drift (/drift):
     - Drift status per detector
     - Time-series of PSI/KL values
     - Recent drift events with severity
     - Baseline management UI (view, compare, set)

  8. Eval (/eval):
     - Latest eval report summary
     - Historical eval scores over time
     - Per-tag drilldown
     - Regression highlights
     - Trigger ad-hoc eval (with auth)

  9. Shadow (/shadow):
     - Active shadow candidates
     - Recent comparisons with divergence highlighted
     - Aggregate divergence metrics
     - Start/stop shadow (with auth)

TraceTree component design:
  - Vertical tree showing ingress → triage → planner → tools → response
  - Each node shows: tier name, latency, cost, confidence
  - Color-coded by tier (green=cheap, yellow=mid, red=expensive)
  - Click to expand for full detail
  - Escalation arrows between tiers when escalation occurred

WebSocket integration:
  - Single connection multiplexed across views
  - Subscribe/unsubscribe to event types
  - Reconnect with exponential backoff
  - Local buffer for missed messages on reconnect

Theme:
  - Dark mode default (operators stare at this for hours)
  - Light mode available
  - Color palette: status colors (green/yellow/red) consistent across all views

Write tests in ui/tests/:
  - Use Playwright for end-to-end
  - Test against a mocked API
  - Critical paths: load trace list, open trace detail, see WebSocket events

Acceptance criteria:
  - `npm run dev` serves the UI at localhost:3000
  - Connects to the API from Prompt 28
  - All 9 views functional with real backend data
  - WebSocket reconnects automatically on connection loss
  - Trace tree renders correctly for all tier combinations
  - Mobile-responsive layout (operators check on phones sometimes)
  - Accessibility: keyboard navigation works, screen-reader compatible
```

### Prompt 30 — Admin panel for policies, playbooks, and configuration

```
Read Prompts 8 (playbooks), 3 (safety policies), and 28 (API).

The trace inspector from Prompt 29 is for monitoring. The admin panel is
for *changing things*. Different concerns, different UI.

Add to the existing ui/ directory:

  ui/src/app/admin/
    layout.tsx                      # admin layout with role check
    page.tsx                        # admin home
    policies/
      page.tsx                      # policy list
      [policyId]/
        page.tsx                    # policy editor
      new/
        page.tsx                    # new policy
    playbooks/
      page.tsx                      # playbook list
      [name]/
        page.tsx                    # playbook editor
      candidates/
        page.tsx                    # auto-generated candidates
      new/
        page.tsx                    # new playbook
    models/
      page.tsx                      # model registry
      [name]/
        page.tsx                    # model detail with version history
    config/
      page.tsx                      # runtime config viewer/editor
    tenants/
      page.tsx                      # tenant management
      [id]/
        page.tsx                    # tenant detail
    audit/
      page.tsx                      # audit log viewer

Key features:

  Policy editor:
    - YAML editor with syntax highlighting (Monaco editor)
    - Schema validation in real time (against the JSON schema for policies)
    - Diff view vs currently deployed version
    - "Test policy" panel: paste a scenario, see whether it's allowed
    - Save → creates a draft → requires approval before deployment
    - Deployment history with rollback option

  Playbook editor:
    - YAML editor with playbook schema validation
    - Visual state diagram (rendered from the states/transitions)
    - Test runner: paste a sample input, see how the playbook would execute
    - "Promote candidate": review auto-generated candidates from Prompt 23
      and promote with edits
    - Version history per playbook

  Playbook candidates view:
    - List of candidates generated by the auto-promotion job
    - Each shows: pattern that triggered, example traces, generated YAML
    - Actions: approve (deploy), edit-and-approve, reject (with reason)
    - Rejected candidates marked so they don't keep being suggested

  Model registry:
    - List of all models (intent, complexity, risk, tier B student, etc.)
    - Per model: version history, metrics over time, current calibration
    - Promote/rollback actions (with approval workflow)
    - Compare two versions side-by-side
    - Trigger retraining (with auth)

  Config viewer/editor:
    - Current strata.yaml rendered as form
    - Edit individual values
    - Save → triggers config reload signal (Prompt 34's hot-reload)
    - Diff view before save
    - Validation against config schema

  Tenant management:
    - List tenants with status, plan, current usage
    - Per tenant: budgets, policies, feature flags, opt-ins (shadow, etc.)
    - Suspend/reactivate
    - View tenant-specific metrics

  Audit log viewer:
    - All administrative actions logged
    - Filterable by: user, action type, target, time range
    - Each entry shows: who, what, when, before/after state
    - Export to CSV for compliance

Approval workflow:
  - All changes to policies, playbooks, models, config require approval
  - Two-person rule for production changes (configurable)
  - Approval requests appear in a queue for designated reviewers
  - Slack/email notifications on pending approvals

Role-based UI (full RBAC in Prompt 33):
  - Viewer: can see everything in admin, change nothing
  - Editor: can draft changes, can't deploy
  - Approver: can approve and deploy changes
  - Admin: all of the above + tenant management

Form patterns:
  - Use shadcn/ui form components throughout
  - Validation errors inline
  - Unsaved changes warning on navigation
  - Save shows progress; success shows toast

Write tests in ui/tests/admin/:
  - Policy editor saves draft and triggers approval
  - Playbook editor validates schema in real time
  - Candidate approval flow end-to-end
  - Config edit triggers reload
  - Audit log captures all admin actions

Acceptance criteria:
  - All admin views functional with real backend data
  - Monaco editor with schema validation works for YAML files
  - Approval workflow tested end-to-end
  - All admin actions appear in audit log
  - Role-based access enforced (uses Prompt 28's auth as stub; tightens in Prompt 33)
  - Mobile layout degrades gracefully (admin is mostly desktop work)
```

---

---

## Part VI — Production hardening (Prompts 31–34)

Part VI is the operational layer: streaming responses with cancellation, the full resilience stack (circuit breakers, retries, fallback chains, timeouts, bulkheads, chaos tests), authentication with RBAC and comprehensive audit logging, and the async infrastructure (job queue, cron scheduling, webhooks, config hot-reload) that turns the system into something that runs itself. By the end of Part VI you have a platform you can hand to an SRE team.

### Prompt 31 — Streaming responses

```
Read architecture.md section 10 (control flow) and your existing
orchestrator from Prompt 9.

User-facing agents need to stream responses. Watching a spinner for 5 seconds
feels broken; seeing tokens appear feels alive. Streaming also enables early
cancellation, which saves cost when users abandon.

Modify the orchestrator and tier planners to support streaming.

Streaming protocol:

  Server-Sent Events (SSE) over HTTP for unidirectional streams
  WebSocket for bidirectional (when client needs to send cancellations)
  Both protocols emit the same event types:

  Event types:
    request.received          # request entered the system
    routing.decision          # triage routed to a tier
    tier.entered             # entering a tier (with tier name)
    memory.gathered          # memory context loaded
    plan.step                # planner produced a step
    tool.call.started        # tool execution beginning
    tool.call.completed      # tool result received
    safety.checked           # safety check completed
    safety.vetoed            # safety vetoed an action
    response.token           # incremental response token
    response.partial         # partial response (chunked)
    tier.escalating          # escalating to next tier
    response.completed       # final response ready
    error                    # error occurred
    cancelled                # request was cancelled

Implementation:

  1. Convert orchestrator.handle() to an async generator:
     async def handle_stream(self, request) -> AsyncIterator[StreamEvent]
     - Yields events as they happen
     - Maintains backward-compatible handle() that consumes the stream
       and returns the final AgentResponse

  2. Add streaming to LLM planners (Tier B/C/D):
     - Use Anthropic SDK's streaming API
     - Emit response.token events for each chunk
     - Emit plan.step events for tool use blocks
     - Aggregate into final response while streaming

  3. Tool execution streaming:
     - Long-running tools emit progress events
     - Tool protocol extended with optional stream_progress callback

  4. Add cancellation support:
     - Each request has a cancellation token
     - Checked at: start of each tier, before each tool call, between
       LLM streaming chunks
     - On cancellation: clean shutdown, emit cancelled event, log
       partial cost incurred

API endpoints (add to Prompt 28's API):
  POST /api/agent/stream    # SSE endpoint
  WS   /api/agent/ws        # WebSocket endpoint with bidirectional events

Client SDK considerations:
  - The Python SDK (Prompt 28 generated; Prompt 34 fleshes out) needs
    a streaming client
  - JavaScript client (used by Prompt 29's UI eventually)

Backpressure:
  - If client can't keep up (slow consumer), drop fine-grained events
    (response.token) but keep coarse events (tier.entered, tool.call.*)
  - Configurable: drop_fine_events_on_slow_client = true

UI integration:
  - Prompt 29's live monitoring page subscribes to stream events
  - Trace detail (29) can replay stream events for completed requests

Write tests in tests/test_streaming.py:
  - Stream events arrive in correct order
  - Cancellation halts execution within 100ms
  - Partial cost is tracked on cancellation
  - Backpressure drops fine events but keeps coarse
  - SSE and WebSocket clients receive same events
  - Stream survives transient tool failures

Acceptance criteria:
  - Streaming reduces perceived latency: first token within 500ms for Tier C
  - Cancellation works at every checkpoint
  - All event types documented in OpenAPI/AsyncAPI spec
  - Backward compatibility: existing handle() interface unchanged
  - Memory: streaming doesn't accumulate full response in memory before sending
```

### Prompt 32 — Circuit breakers, retries, and graceful degradation

```
Read architecture.md section 13 (failure modes and mitigations).

In production, every external dependency will fail at some point. The
system needs to detect failures, route around them, and degrade gracefully
rather than cascade.

Create strata/resilience/ directory:

  strata/resilience/
    __init__.py
    circuit_breaker.py
    retry.py
    fallback.py
    timeout.py
    bulkhead.py

CircuitBreaker (circuit_breaker.py):
  - Three states: CLOSED (healthy), OPEN (failing, short-circuit),
    HALF_OPEN (testing recovery)
  - Trip on configured failure threshold (rate or count)
  - Recovery: time-based, then probe with single request
  - Per-breaker config: failure_threshold, recovery_timeout, half_open_max
  - Metrics exposed: state, failure_rate, last_state_change

  Apply circuit breakers to:
    - Each tier (Tier B, C, D, individually)
    - Each external tool
    - Each memory backend (L2, L3, L4 vector/graph stores)
    - LLM API clients

RetryHandler (retry.py):
  - Exponential backoff with jitter
  - Configurable: max_attempts, base_delay, max_delay, jitter_factor
  - Retry-able errors classified explicitly (rate limit, timeout, 5xx)
  - Non-retry-able errors (auth, validation) fail fast
  - Each retry logged with attempt number and reason

  Apply retries to:
    - LLM API calls (with exponential backoff)
    - Tool invocations marked retryable in their meta
    - Memory backend operations

FallbackChain (fallback.py):
  - Defines fallback paths when primary fails:
    - Tier B fails → Tier C (degraded cost)
    - Tier C fails → Tier D (more cost) or Tier B (degraded capability)
    - Tier D fails → Tier C
    - Memory L2 fails → skip semantic cache
    - Tool fails → planner notified, plan revised
  - Fallback paths configurable per environment
  - Cost-aware: fallback to expensive tier only if user budget allows

TimeoutEnforcer (timeout.py):
  - Hard timeout per tier (configurable):
    - Tier A: 100ms
    - Tier B: 5s
    - Tier C: 30s
    - Tier D: 5min
  - On timeout: cancel in-flight, log, escalate or return partial
  - Timeouts respect cancellation token from Prompt 31

Bulkhead (bulkhead.py):
  - Concurrency limits per tier and per tool
  - Prevents one slow tier from consuming all worker threads
  - Implemented as bounded semaphore
  - Queue depth metrics exposed
  - Reject with backpressure error when bulkhead full

Integration into orchestrator:
  - All external calls wrapped with circuit breaker + retry + timeout
  - Tier execution wrapped with bulkhead
  - Fallback chain consulted on tier failures before user-facing error
  - All resilience events emitted as stream events (Prompt 31)

Configuration:

  resilience:
    circuit_breakers:
      tier_b:
        failure_threshold: 5
        failure_rate: 0.5
        window_seconds: 60
        recovery_timeout: 30
      tier_c:
        failure_threshold: 5
        recovery_timeout: 60
      memory_l2:
        failure_threshold: 10
        recovery_timeout: 30
    retries:
      llm_call:
        max_attempts: 3
        base_delay: 1.0
        max_delay: 10.0
      tool_call:
        max_attempts: 2
    timeouts:
      tier_a: 100
      tier_b: 5000
      tier_c: 30000
      tier_d: 300000
    fallback:
      tier_b_failed: [tier_c]
      tier_c_failed: [tier_d, tier_b]
      tier_d_failed: [tier_c]
      memory_l2_failed: skip
    bulkheads:
      tier_b: 100
      tier_c: 50
      tier_d: 10

Health checks:
  - /healthz   : process alive
  - /readyz    : all critical dependencies reachable (LLM API, memory stores)
  - /degradedz : returns current circuit breaker states + bulkhead utilization

Chaos testing harness (tests/chaos/):
  - Injects failures into components under test
  - Failure types: timeout, error, slow_response, intermittent
  - Verifies graceful degradation per scenario
  - Run with: pytest tests/chaos/

Write tests in tests/test_resilience.py and tests/chaos/:
  - Circuit breaker trips at threshold
  - Circuit breaker recovers after timeout
  - Retry with exponential backoff verified
  - Fallback chain executes in order
  - Timeouts honored within tolerance
  - Bulkhead rejects excess concurrent requests
  - Chaos: each component failure produces a clean degraded response

Acceptance criteria:
  - System remains responsive under 50% LLM API failure rate
  - System produces useful response when Tier C is fully offline
  - No request hangs indefinitely (timeouts hard-enforced)
  - All resilience state visible via /degradedz endpoint
  - Chaos test suite passes for all defined failure scenarios
```

### Prompt 33 — Authentication, RBAC, and audit logging

```
Read Prompts 18 (multi-tenant), 28 (API auth stubs), and 30 (admin RBAC stubs).

This prompt formalizes auth across the system: who is making each request,
what are they allowed to do, and what did they actually do.

Create strata/auth/ directory:

  strata/auth/
    __init__.py
    identity.py         # principal types
    authentication.py   # how identity is established
    authorization.py    # what each principal can do
    audit.py            # what each principal did
    tokens.py           # API key and JWT management
    middleware.py       # FastAPI middleware

Identity model (identity.py):

  Principal types:
    - User (human, identified by user_id)
    - ServiceAccount (machine, identified by client_id)
    - Anonymous (no identity; only for unauthenticated public endpoints)

  Principal class:
    - id: str
    - type: PrincipalType
    - tenant_id: str | None
    - roles: list[Role]
    - attributes: dict
    - authenticated_at: datetime

Authentication (authentication.py):

  Supported methods:
    - API Key (header: X-API-Key)
    - JWT bearer token (header: Authorization: Bearer <token>)
    - OAuth 2.0 / OIDC (for human users via the UI)

  Authenticator protocol:
    - async def authenticate(request) -> Principal | None

  Implementations:
    - ApiKeyAuthenticator with key store
    - JwtAuthenticator with public key verification
    - OidcAuthenticator with provider config

Authorization (authorization.py):

  RBAC model:
    - Permissions are strings: "policies:read", "policies:write",
      "playbooks:approve", "models:promote", "tenants:admin",
      "traces:read", "config:write", etc.
    - Roles are sets of permissions
    - Built-in roles: viewer, editor, approver, admin, super_admin
    - Custom roles configurable per tenant

  Authorization decisions:
    - is_authorized(principal, permission) -> bool
    - require(permission) decorator for FastAPI routes
    - In-code: `await authz.check(principal, "policies:write", resource=policy_id)`

  Tenant isolation (building on Prompt 18):
    - Default rule: principals can only act on resources within their tenant
    - super_admin role can act cross-tenant
    - All authorization checks include tenant context

Audit log (audit.py):

  AuditEvent:
    - timestamp: datetime
    - principal: Principal
    - action: str (e.g., "policy.update", "model.promote")
    - resource: dict (resource type and ID)
    - before_state: dict | None  # for mutations
    - after_state: dict | None   # for mutations
    - source_ip: str
    - user_agent: str
    - trace_id: str
    - outcome: Literal["success", "denied", "error"]

  AuditLogger:
    - log(event) - writes to durable, append-only store
    - search(filters) -> list[AuditEvent]
    - export(filters, format) -> bytes

  Storage:
    - Primary: structured JSONL to disk with daily rotation
    - Optional: ship to SIEM via syslog or webhook
    - Retention: configurable, default 7 years for compliance

Token management (tokens.py):

  ApiKey:
    - id: str
    - name: str (human-readable, e.g., "production-api")
    - prefix: str (visible: "sk_live_abc...")
    - hash: str (stored, never visible after creation)
    - tenant_id: str
    - roles: list[str]
    - scopes: list[str] (resource patterns the key can access)
    - expires_at: datetime | None
    - last_used_at: datetime | None
    - revoked: bool

  Operations:
    - generate(name, tenant, roles, scopes, expires_in) -> (ApiKey, plaintext)
    - verify(plaintext) -> ApiKey | None
    - revoke(key_id) -> None
    - rotate(key_id) -> (new ApiKey, plaintext)

  Plaintext shown only once at creation. Store hash only.

Middleware (middleware.py):

  AuthMiddleware:
    - Authenticates every request via configured authenticators
    - Attaches Principal to request.state
    - Logs every authenticated/denied request to audit
    - Unauthenticated routes whitelisted explicitly

  Apply to all API routes from Prompt 28.

PII handling:
  - Redaction utility for logs and traces
  - Configurable PII patterns (emails, phones, SSNs, credit cards)
  - All audit log entries pass through redactor before persistence
  - Field-level redaction support in API responses

Integration:
  - All API routes from Prompt 28 require auth (except /healthz)
  - All admin UI routes from Prompt 30 require corresponding permissions
  - Permission gate (Prompt 2) extended to consider principal in addition to tier
  - Safety policy can reference principal attributes in conditions

Configuration:

  auth:
    authenticators:
      - type: api_key
        enabled: true
      - type: jwt
        enabled: true
        issuer: https://auth.example.com
        audience: strata-api
    rbac:
      builtin_roles_enabled: true
      custom_roles_config: roles.yaml
    audit:
      backend: file
      path: /var/log/strata/audit.jsonl
      retention_days: 2555  # 7 years
      pii_redaction: true

Write tests in tests/test_auth.py:
  - API key generation and verification
  - JWT validation (including expiration)
  - Role-based authorization decisions
  - Tenant isolation enforcement
  - Cross-tenant access denied for non-admin
  - Audit log captures all auth events
  - PII redaction in audit logs
  - Token rotation invalidates old token

Acceptance criteria:
  - Every API endpoint authenticated and authorized
  - Audit log captures all write operations with before/after state
  - Tenant isolation verified under adversarial test (try cross-tenant access)
  - Tokens never logged in plaintext anywhere
  - PII redaction applied to all stored logs
  - Performance: auth adds < 5ms to request latency
```

### Prompt 34 — Async job queue, scheduling, and webhooks

```
Read architecture.md sections 9 (reflection and learning) and your existing
distillation/active learning pipelines (Prompts 22, 23).

Several Phase 2 features need to run on schedules or as long-running async
jobs (distillation, active learning, drift checks, eval, cost forecasting).
Some need to notify external systems when things happen (webhooks). This
prompt unifies that infrastructure.

Create strata/jobs/ directory:

  strata/jobs/
    __init__.py
    queue.py            # job queue abstraction
    scheduler.py        # cron-style scheduling
    worker.py           # job execution
    webhooks.py         # webhook delivery
    registry.py         # job type registration

Job queue (queue.py):

  JobBackend protocol:
    - async def enqueue(job: Job) -> JobId
    - async def dequeue(timeout: float) -> Job | None
    - async def complete(job_id, result) -> None
    - async def fail(job_id, error, retry: bool) -> None
    - async def status(job_id) -> JobStatus

  Implementations:
    - InMemoryQueue (single process, for dev/test)
    - RedisQueue (production)
    - PostgresQueue (alternative for production)

  Job:
    - id: str
    - job_type: str
    - payload: dict
    - status: enum (pending, running, completed, failed, retrying)
    - attempts: int
    - max_attempts: int
    - created_at, started_at, completed_at
    - result: Any | None
    - error: str | None

Scheduler (scheduler.py):

  Cron-style scheduling for recurring jobs:
    - Express schedules in standard cron syntax
    - Schedule registry loaded from config
    - Distributed lock to prevent duplicate execution across workers
    - Catch-up on missed runs configurable

  ScheduledJob:
    - schedule: str (cron expression)
    - job_type: str
    - payload: dict
    - timezone: str
    - catchup: bool

Worker (worker.py):

  JobWorker:
    - Polls queue, executes jobs by dispatching to registered handlers
    - Handles retries with exponential backoff
    - Reports metrics: queue depth, job rate, success rate, latency
    - Graceful shutdown: finishes current job, doesn't take new ones

  Worker pool:
    - Configurable concurrency
    - Per-job-type concurrency limits
    - Resource-aware: GPU-bound jobs run on GPU workers separately

Job registry (registry.py):

  Built-in job types registered:
    - eval.continuous           # runs eval harness
    - drift.check                # runs drift detection
    - distillation.collect       # gathers training corpus
    - distillation.train         # trains student model
    - distillation.evaluate      # evaluates candidate
    - active.sample              # selects examples for labeling
    - playbook.promote           # auto-promotion job
    - cost.forecast              # cost forecasting
    - cleanup.old_traces         # data retention
    - cleanup.expired_cache      # cache eviction

  Each job type implements JobHandler:
    async def handle(self, payload: dict) -> JobResult

Webhooks (webhooks.py):

  WebhookSubscription:
    - id: str
    - tenant_id: str
    - url: str
    - secret: str (for HMAC signing)
    - event_types: list[str]  # which events to send
    - active: bool

  WebhookDispatcher:
    - subscribe(subscription) -> None
    - unsubscribe(id) -> None
    - dispatch(event) -> None  # async fan-out to all matching subscriptions
    - retry with exponential backoff on failure
    - dead-letter queue for permanently failed deliveries
    - signs each payload with HMAC-SHA256 using subscription's secret

  Event types webhooks can subscribe to:
    - request.completed
    - alert.fired
    - drift.detected
    - deployment.completed
    - deployment.rolled_back
    - quality.regression
    - budget.exceeded
    - audit.event

  Each event includes: event_type, timestamp, payload, signature

Configuration:

  jobs:
    backend: redis
    redis_url: redis://localhost:6379/0
    workers:
      default:
        concurrency: 10
      gpu:
        concurrency: 2
        node_selector: gpu=true
    schedules:
      - schedule: "0 */6 * * *"
        job_type: eval.continuous
      - schedule: "*/15 * * * *"
        job_type: drift.check
      - schedule: "0 2 * * 0"
        job_type: distillation.collect
      - schedule: "0 3 * * 0"
        job_type: distillation.train
      - schedule: "0 0 * * *"
        job_type: cleanup.old_traces
      - schedule: "0 0 1 * *"
        job_type: cost.forecast

  webhooks:
    enabled: true
    max_retries: 5
    retry_delay_seconds: 60
    dead_letter_retention_days: 30

API endpoints (add to Prompt 28):
  GET    /api/jobs                       # list jobs
  GET    /api/jobs/{id}                  # job detail
  POST   /api/jobs                       # enqueue ad-hoc job (auth required)
  DELETE /api/jobs/{id}                  # cancel pending job
  GET    /api/schedules                  # list scheduled jobs
  GET    /api/webhooks                   # list webhook subscriptions (tenant-scoped)
  POST   /api/webhooks                   # create subscription
  PUT    /api/webhooks/{id}              # update subscription
  DELETE /api/webhooks/{id}              # delete subscription
  POST   /api/webhooks/{id}/test         # send test event

UI integration:
  Add to admin panel (Prompt 30):
    - Jobs view: queue depth, running jobs, recent failures, retry/cancel
    - Schedules view: list scheduled jobs, run history, next run time
    - Webhooks view: subscriptions per tenant, delivery history, dead letters

Config hot-reload:
  - On strata.yaml change (via admin panel or SIGHUP signal):
    - Validate new config
    - Atomic swap of in-memory config
    - Reconfigure components that listen for config changes
    - Components that can't hot-reload (e.g., model loading) are noted
      and require restart
  - Hot-reload event published as job/webhook event

Write tests in tests/test_jobs.py and tests/test_webhooks.py:
  - Queue: enqueue/dequeue, retry, dead letter
  - Scheduler: cron parsing, distributed lock, catch-up behavior
  - Worker: graceful shutdown, concurrent execution, error handling
  - Webhooks: HMAC signing, retry behavior, dead letter delivery
  - End-to-end: scheduled job runs and produces webhook event
  - Config hot-reload reconfigures components correctly

Acceptance criteria:
  - All scheduled jobs from configuration execute on time
  - Job worker survives transient failures and retries appropriately
  - Webhook deliveries signed and verifiable
  - Failed webhooks go to dead letter after max retries
  - Job queue depth < 100 under normal production load
  - Hot-reload changes config without restart for supported components
  - Scheduled jobs visible in admin panel with next run times
```

---

## Part VII — Update v1 cleanup and documentation refresh (Prompt 35)

### Prompt 35 — Repository cleanup and comprehensive documentation refresh

A maintenance prompt to run after Prompts 0–34 are implemented. Cleans up technical debt accumulated across 35 build prompts and produces a definitive README that reflects the actual state of the system.

This is a **four-phase prompt with confirmation gates**. Do not let Cursor run through all four phases autonomously — each phase must complete and be reviewed before the next begins. Destructive operations (file deletion, dependency removal) require explicit human approval.

---

## How to run this prompt

1. Start a fresh Cursor chat with the full repository indexed.
2. Paste **Phase A** below. Wait for completion. Review the audit report.
3. Paste **Phase B**. Approve specific deletions individually. Do not approve in bulk.
4. Paste **Phase C**. Review the new README before accepting.
5. Paste **Phase D**. Verify all gates pass.

Each phase is designed to fit in a single Cursor session. If a phase exceeds context, split at the natural section boundaries within it.

---

## Phase A — Repository audit (read-only, no changes)

```
You are performing a read-only audit of the STRATA repository. Do not modify
any files in this phase. Your output is a single report file:
REPO_AUDIT.md at the repo root.

Read README.md, architecture.md, and the complete prompts.md
to understand what was supposed to be built across all 35 prompts (0-34).
Then walk the entire repository and produce an audit covering:

SECTION 1 — Inventory

List every directory under the repo root with file counts and aggregate sizes.
For the strata/ package, list every module with line count and last-modified date.
Categorize files into:
  - Source code (strata/**/*.py)
  - Tests (tests/**/*.py)
  - Configuration (*.yaml, *.toml, pyproject.toml, strata.yaml)
  - Documentation (*.md)
  - UI (ui/**/*)
  - Data (eval-data/, playbooks/, policies/)
  - Build artifacts (dist/, build/, __pycache__/, .pytest_cache/)
  - Generated (models/, logs/, .venv/)

SECTION 2 — Phase 1 / Phase 2 redundancy

Identify code from Phase 1 prompts that was superseded by Phase 2 prompts.
Known cases:
  - Prompt 14 (heuristic ML triage) vs Prompt 20 (full ML triage with calibration)
  - Prompt 15 (lite distillation) vs Prompt 22 (full distillation pipeline)
  - Any heuristic IntentClassifier/ComplexityEstimator/RiskClassifier from
    Prompt 5 that still exists alongside Prompt 20's ML versions

For each redundancy:
  - List the superseded file(s)
  - List the superseding file(s)
  - Identify any callers of the superseded code (search for imports)
  - Recommend: delete, deprecate-with-warning, or keep-as-fallback
  - Estimate migration effort if anything still imports the old code

SECTION 3 — Test suite analysis

For tests/:
  - Total test count, breakdown by module
  - Identify duplicate test fixtures across files
  - Identify test files that test code that no longer exists
  - Identify modules in strata/ that have no corresponding test file
  - Run `pytest --collect-only` and report any collection errors
  - Run `pytest --co -q | grep -i skip` and list permanently-skipped tests
  - Report current coverage if .coverage exists; otherwise note it must be generated

SECTION 4 — Dependency audit

Read pyproject.toml. For each dependency:
  - Search for actual import usage across the codebase
  - Mark as: used, unused, or transitive-only
  - Identify any imports in the code that are not declared in pyproject.toml
  - Check for version pin presence (warn on unpinned production deps)

Same analysis for ui/package.json.

SECTION 5 — Configuration consolidation

For every config file (strata.yaml, policies/*.yaml, roles.yaml, etc.):
  - List every key/value
  - Identify defaults that are referenced in code but not present in config
  - Identify config keys present but not referenced in code
  - Flag any hardcoded values in source that should be configurable

SECTION 6 — Documentation accuracy

Compare README.md claims against actual codebase:
  - Quickstart commands: do they actually work? (Don't run them yet, just check
    if the referenced files and entrypoints exist)
  - Performance numbers: are they sourced from real measurements or aspirational?
  - Feature list: every feature claimed should map to implemented code
  - Configuration examples: do field names match actual schema?
  - File structure described: does it match reality?

For each discrepancy, note:
  - What the README says
  - What the code actually does
  - Severity: critical (will mislead users), high, medium, low

SECTION 7 — Code hygiene

Run these checks and report findings:
  - ruff check . (count and categorize findings)
  - mypy strata/ (count errors, list affected modules)
  - Find TODO/FIXME/HACK/XXX comments (list with file:line and context)
  - Find functions over 100 lines (candidates for refactor)
  - Find modules over 500 lines (candidates for split)
  - Find circular imports (use a tool or manual analysis)
  - Find dead code: public functions with zero callers anywhere

SECTION 8 — Generated artifacts and cruft

Identify:
  - All __pycache__/, .pytest_cache/, .ruff_cache/, .mypy_cache/ directories
  - All .DS_Store, Thumbs.db, .swp files
  - Coverage artifacts (.coverage, htmlcov/)
  - Build artifacts (dist/, build/, *.egg-info)
  - Logs that should not be committed
  - Anything matching common .gitignore patterns that's nonetheless in tree

SECTION 9 — UI specific audit (if ui/ exists)

  - node_modules size
  - package-lock.json present and consistent with package.json
  - Unused dependencies (depcheck output)
  - Build succeeds: report yes/no without making changes
  - Bundle size of production build (if available from build cache)

SECTION 10 — Risks and recommendations

A prioritized list of cleanup actions, each with:
  - Action description
  - Files affected
  - Estimated risk (could break tests, could break production, safe)
  - Estimated effort (small/medium/large)
  - Whether human approval is required

Output format:

The REPO_AUDIT.md file should use clear hierarchical markdown with each
section numbered as above. Use tables where appropriate. Include exact
file paths and line numbers wherever you cite specific code. Total length
budget: as long as needed, but no padding.

Do not make any changes to any file other than creating REPO_AUDIT.md.
Do not delete anything. Do not refactor anything. This phase is read-only.

When complete, summarize in the chat:
  - Total files audited
  - Critical findings (top 5)
  - Recommended next phase actions
  - Estimated cleanup effort
```

---

## Phase B — Cleanup execution (destructive, requires approval)

```
You have REPO_AUDIT.md from Phase A. Now execute cleanup actions, BUT:

CRITICAL RULES:
1. Never delete a file without explicit user confirmation
2. Never remove a dependency without explicit user confirmation
3. After each significant change, run the test suite and report results
4. If any test fails, halt and report — do not attempt to fix forward
5. Commit after each major group of changes with descriptive messages

Execute in this order:

GROUP 1 — Cruft removal (low risk, batch approval okay)

Remove:
  - All __pycache__/, .pytest_cache/, .ruff_cache/, .mypy_cache/
  - All .DS_Store and equivalent OS metadata files
  - All *.pyc, *.pyo files
  - Coverage artifacts not in .gitignore
  - Empty directories

Update .gitignore to prevent recurrence. Show the diff before applying.

Commit: "chore: remove build artifacts and cache directories"

GROUP 2 — Phase 1/Phase 2 reconciliation (high risk, individual approval)

For each redundancy identified in REPO_AUDIT.md Section 2:
  1. Show the file pair (superseded + superseding)
  2. Show callers of the superseded code (line by line)
  3. Propose: delete vs deprecate vs keep
  4. Wait for user response before proceeding

If approved for deletion:
  - Update all callers to use the superseding version
  - Run tests
  - Delete the superseded file
  - Run tests again
  - Commit with message describing what was removed and what replaced it

If approved for deprecation:
  - Add a DeprecationWarning to the superseded code
  - Point to the replacement in the warning message
  - Update docstrings
  - Commit

GROUP 3 — Test suite cleanup (medium risk)

  1. Consolidate duplicate fixtures into tests/conftest.py
  2. Remove tests for code that no longer exists (with user approval per test)
  3. Add stub test files for modules in strata/ with no test coverage
     (mark them with pytest.skip and a TODO; do not invent tests)
  4. Fix any pytest collection errors
  5. Run full test suite after consolidation
  6. Report new coverage numbers

Commit: "test: consolidate fixtures and prune obsolete tests"

GROUP 4 — Dependency hygiene (medium risk, individual approval)

For each unused dependency:
  1. Confirm with user
  2. Remove from pyproject.toml
  3. Run tests
  4. Commit per dependency removal (atomic)

For each undeclared import:
  1. Add to pyproject.toml in appropriate group (main, dev, optional)
  2. Pin to current installed version
  3. Commit

For unpinned production deps:
  1. Read installed version
  2. Pin with `>=X,<Y` for minor-compatible
  3. Commit

GROUP 5 — Configuration consolidation (medium risk)

  1. For each config key not used in code: confirm removal with user
  2. For each defaulted-in-code value: add explicit entry to strata.yaml
     with the current default
  3. For each hardcoded value: identify if it should be configurable, propose
     the config key, get user approval
  4. Generate config schema documentation (use Pydantic models if available)
  5. Validate strata.yaml against schema

Commit: "config: consolidate and document all configuration keys"

GROUP 6 — Code hygiene (low risk for the easy cases, judgment calls for the hard)

  1. Auto-fixable ruff findings: apply via `ruff check . --fix`, show diff, commit
  2. Auto-fixable mypy findings: apply, show diff, commit
  3. TODO/FIXME audit: for each, propose action (resolve, ticket, accept)
     Do not silently remove TODOs.
  4. Functions over 100 lines: list, do not refactor automatically.
     Generate a refactor backlog in TECH_DEBT.md instead.
  5. Modules over 500 lines: same as above
  6. Dead code: confirm with user per function before removal

Commit each cleanup category separately for revertability.

GROUP 7 — UI cleanup (if ui/ exists)

  1. Remove unused dependencies (with approval)
  2. Update package-lock.json if package.json changed
  3. Verify build still succeeds
  4. Verify type-check still passes

Commit: "ui: dependency cleanup"

After all groups complete:
  - Run full test suite one final time
  - Run eval harness against golden set (if data is available)
  - Generate coverage report
  - Generate a CLEANUP_REPORT.md summarizing all changes made

Output:
  - Per-group summary in chat with files changed counts
  - Final CLEANUP_REPORT.md with full diff summary
  - List of commits made with hashes
  - List of items deferred to TECH_DEBT.md
  - Any blocked items (where user approval was withheld)
```

---

## Phase C — README and documentation rewrite

```
With cleanup complete, rewrite the project documentation from scratch to
reflect the actual implemented state. Do not preserve existing README content
unless you have verified it is still accurate.

Read these inputs:
  - REPO_AUDIT.md (Phase A output)
  - CLEANUP_REPORT.md (Phase B output)
  - Current architecture.md
  - The complete codebase as it now exists
  - prompts.md for context on what was built

Produce four documents. Each is its own file. Each is a complete rewrite, not
a patch on the existing version.

DOCUMENT 1 — README.md

A comprehensive README. Target audience: a senior engineer evaluating the
project for the first time. Sections required:

  1. Title and one-sentence tagline (taken from architecture.md if accurate)
  
  2. Status section
     - Build status (CI badge placeholder)
     - Coverage (real number from latest run)
     - Version (read from pyproject.toml)
     - Python version compatibility
     - License
  
  3. Overview (2-3 paragraphs)
     - What STRATA is
     - What problem it solves (without marketing language)
     - When you would and would not use it
     - One-paragraph high-level architecture summary
  
  4. Architecture diagram
     - ASCII or mermaid diagram showing the tier stack
     - Caption explaining the cascade pattern
     - Link to architecture.md for deep dive
  
  5. Key features
     - Bulleted list of actually-implemented features
     - Each item names the relevant module or component
     - No aspirational features. If it's not implemented, don't list it.
  
  6. Performance characteristics
     - Latency numbers from the most recent eval run (REAL, not aspirational)
     - Cost numbers from the most recent eval run (REAL)
     - Traffic distribution across tiers from any production traces available
     - Mark explicitly anything that is "estimated based on benchmark" vs
       "measured in production"
     - If no production data exists yet, say so explicitly
  
  7. Installation
     - Prerequisites (Python version, system dependencies, optional GPU)
     - pip install instructions (verified to work)
     - Optional dependency groups explained
     - Development setup (separate subsection)
  
  8. Quick start
     - The most minimal working example, end-to-end
     - Must be copy-pasteable and verified to work
     - Includes setting ANTHROPIC_API_KEY or using --mock-llm
     - Shows expected output
  
  9. Usage examples (more substantial)
     - Programmatic API: instantiating an Agent and calling it
     - CLI usage: every documented flag with examples
     - REST API: a curl example for the main endpoint
     - WebSocket streaming: a JavaScript snippet
     - Each example actually works as written
  
  10. Configuration overview
      - High-level explanation of strata.yaml
      - Link to a separate CONFIGURATION.md (Document 4 below)
      - Note about environment variables that override config
  
  11. Project structure
      - Tree view of the repository (depth 2)
      - Per directory: one-line description of what's in it
  
  12. Component reference
      - For each major component (Tier 0-5, memory, safety, tools, etc.):
        - One paragraph explaining what it does
        - Pointer to the module
        - Pointer to architecture.md section for deeper detail
  
  13. Operations
      - Pointer to OPERATIONS.md for production deployment
      - Monitoring overview (what metrics exist, how to view them)
      - Common operational tasks (deploy a new model, update a policy, etc.)
  
  14. Development
      - How to run tests
      - How to run the eval harness
      - How to run the UI in dev mode
      - Code style and lint commands
      - Pre-commit hooks if any
  
  15. Testing
      - Test suite structure
      - How to run unit tests
      - How to run integration tests
      - How to run chaos tests
      - How to run the eval harness
      - Coverage targets
  
  16. Roadmap
      - Honest assessment: what's done, what's in progress, what's planned
      - Mark items as: Released, Beta, Alpha, Planned, Considering
      - Include Phase 3 items as Planned/Considering
  
  17. Contributing
      - Brief; point to CONTRIBUTING.md for detail
      - Code of conduct reference
  
  18. License
      - Clear license statement
      - Link to LICENSE file
  
  19. Acknowledgments
      - Inspirations (academic papers, prior systems)
      - Anthropic for the Claude models used in implementation
      - Any libraries or tools that deserve credit
  
  20. Citation (if applicable)
      - BibTeX entry for academic reference

The README must reflect actual implemented state. Verify every claim against
the codebase before writing. If you find yourself wanting to write
"will support" or "future support for", remove it — that belongs in the
Roadmap section as Planned, not in the feature description.

Length: as long as needed to be complete, but no padding.

DOCUMENT 2 — CHANGELOG.md

A historical record of what was built. Structure by major version with
prompt-level granularity:

  ## [Unreleased]

  ## [0.34.0] - 2024-XX-XX
  
  Phase 6: Production hardening complete.
  
  ### Added
  - Streaming responses via SSE and WebSocket (Prompt 31)
  - Circuit breakers, retries, fallback chains, bulkheads (Prompt 32)
  - Full RBAC with audit logging (Prompt 33)
  - Async job queue with cron scheduling and webhooks (Prompt 34)
  
  ### Changed
  - All API endpoints now require authentication (Prompt 33)
  
  ### Removed
  - (whatever was removed during cleanup)

Continue backward through Phases 5, 4, 3, 2, 1 with appropriate detail.

For Phase 1 (Prompts 0-12), one consolidated entry is fine since these were
foundational.

DOCUMENT 3 — OPERATIONS.md

A new file for operators. Sections:

  1. Deployment
     - Minimum viable deployment topology (from architecture.md section 14.1)
     - Production deployment topology
     - Configuration management
     - Secrets management
     - Health and readiness endpoints
  
  2. Monitoring
     - Key metrics to watch
     - Alert response procedures (one per alert type from Prompt 25)
     - Drift detection runbook
     - Cost monitoring runbook
  
  3. Common operational tasks
     - Deploying a new model version (with rollback procedure)
     - Updating a safety policy
     - Promoting a playbook candidate
     - Adding a new tenant
     - Rotating API keys
     - Investigating a failed request
     - Investigating a quality regression
     - Investigating a cost spike
  
  4. Incident response
     - Severity classification
     - On-call response checklist
     - Rollback procedures (per component)
     - Communication templates
  
  5. Capacity planning
     - From architecture.md section 15
     - Updated with any real measurements available

DOCUMENT 4 — CONFIGURATION.md

The complete configuration reference:

  1. strata.yaml schema with every key documented:
     - Key path
     - Type
     - Default
     - Description
     - Valid values or range
     - When to change it
     - Related keys
  
  2. Environment variable overrides
  
  3. Policy file format (policies/*.yaml)
  
  4. Playbook file format (playbooks/*.yaml)
  
  5. Roles file format (roles.yaml)
  
  6. Per-tenant overrides

Generated from the Pydantic config schema where possible. Manually documented
where not.

After writing all four documents, update the README's section 12 (Component
reference) and section 13 (Operations) to link to OPERATIONS.md and 
CONFIGURATION.md appropriately.

Verify before completing:
  - Every code example in README compiles/runs
  - Every CLI command in README executes
  - Every config key referenced exists in the actual config
  - Every file path mentioned exists
  - Every internal link resolves
  - Mermaid diagrams render
```

---

## Phase D — Verification

```
Final verification phase. No new changes. Just confirm everything works.

Run these checks and report results:

CHECK 1 — Test suite
  - `pytest -v` (unit tests)
  - `pytest tests/integration/ -v` (integration tests, if separate)
  - `pytest tests/chaos/ -v` (chaos tests)
  - Report: total passed, failed, skipped; any failures with full output

CHECK 2 — Type checking
  - `mypy strata/` (must pass clean)
  - Report errors if any

CHECK 3 — Linting
  - `ruff check .` (must pass clean)
  - Report findings if any

CHECK 4 — Coverage
  - `pytest --cov=strata --cov-report=term-missing --cov-report=html`
  - Report total coverage percentage
  - Report any modules under 60% coverage as concerning

CHECK 5 — Eval harness
  - `python -m strata.eval run --dataset eval-data/golden/`
  - Report routing accuracy, response correctness, ECE
  - Compare against last known baseline if available

CHECK 6 — CLI
  - `python -m strata.cli --mock-llm` with a test input
  - Verify response is produced and trace is structured
  - Report any errors

CHECK 7 — API server
  - Start uvicorn in test mode
  - Verify /healthz returns 200
  - Verify /readyz returns 200 (or expected non-200 if deps missing)
  - Verify /docs renders
  - Verify GET /api/traces with mock auth returns sane response
  - Shut down cleanly

CHECK 8 — UI build
  - cd ui/ && npm install (if not already)
  - npm run build (must succeed)
  - Report bundle size
  - npm run typecheck (must pass)

CHECK 9 — Documentation links
  - Parse README.md, OPERATIONS.md, CONFIGURATION.md, CHANGELOG.md,
    architecture.md
  - For each internal link (relative path), verify the target exists
  - For each code reference like `strata.foo.Bar`, verify the symbol exists
  - Report any broken references

CHECK 10 — Quickstart verification
  - Execute the quickstart from README.md exactly as written
  - From a fresh checkout (use git clean -fdx in a worktree)
  - Run through every step in the documented order
  - Report any step that does not work as documented

CHECK 11 — Repository hygiene
  - No __pycache__ committed
  - No .DS_Store committed
  - .gitignore is comprehensive
  - No secrets in committed files (grep for common patterns)
  - LICENSE file present
  - All new docs follow markdown lint conventions

Generate FINAL_REPORT.md with:
  - Status of every check above (pass / fail / warning)
  - For any failures: details and recommended fix
  - For any warnings: severity and whether to address now
  - Final readiness assessment: production-ready / needs-attention / blocked
  - Recommended next actions

Do NOT attempt to fix any failures in this phase. Report only.
The user will review the final report and decide next steps.

Output in chat:
  - One-line summary per check
  - Overall pass/fail
  - Link to FINAL_REPORT.md
```

---

## After all four phases complete

Expected end state:

- Repository is clean: no cruft, no superseded code, no unused dependencies
- Tests pass, types check, linting passes
- Documentation reflects reality: README, CHANGELOG, OPERATIONS, CONFIGURATION
- Audit trail preserved: REPO_AUDIT.md, CLEANUP_REPORT.md, FINAL_REPORT.md
- TECH_DEBT.md captures everything deferred
- Quickstart works end-to-end from fresh checkout

What you should not expect:

- This prompt does not improve test coverage beyond what existed
- This prompt does not refactor large functions or modules
- This prompt does not address security vulnerabilities (that's a separate audit)
- This prompt does not validate ML model accuracy (that's the eval harness's job)
- This prompt does not load-test the system

Those are separate concerns and should be tackled in dedicated sessions.

---

## Notes for the operator

**Run this once at the end of each phase of development.** Not after every prompt — too noisy. After completing a logical phase (like Prompts 0-12, or 19-23), the cleanup pays off.

**The audit phase is safe to run anytime.** It produces a report without changes. Useful as a periodic health check even when you're not planning to clean up immediately.

**Resist the urge to bundle phases.** The gates exist because cleanup is where you accidentally delete production code. Take the friction.

**Keep audit reports in `docs/reports/`** (e.g. `REPO_AUDIT.md`, `CLEANUP_REPORT.md`, `FINAL_REPORT.md`) in version control. They're documentation of the cleanup process and useful for understanding repo history later.

**The README rewrite in Phase C is the highest-leverage output.** A current, accurate, comprehensive README pays back across every onboarding, every code review, every new contributor. Treat the time spent on it as an investment in everyone who will touch the project after you.

## Part VIII — Post-verification hardening (Prompts 36–42)

These prompts continue the sequence after Prompt 35. They are derived from `FINAL_REPORT.md`, especially the recommended next actions from Phase D: strict typing, real coverage, streaming stability, eval baselines, technical debt consolidation, UI typecheck parity, and clean-worktree release verification.

### Prompt 36 — Strict mypy remediation and CI type gate

```
Read FINAL_REPORT.md, TECH_DEBT.md, pyproject.toml, and the current strata/ package.

Goal:
Make `mypy strata/` pass cleanly under the project's intended strictness without weakening type safety or hiding real errors.

Context:
FINAL_REPORT.md reports that Phase D failed strict type checking with 63 mypy errors in 19 files. Sample affected modules include:
  - strata/api/server.py
  - strata/api/routes/agent.py
  - strata/auth/middleware.py
  - strata/resilience/retry.py

Rules:
1. Do not disable mypy globally.
2. Do not add blanket `# type: ignore` comments.
3. A targeted `# type: ignore[...]` is allowed only when:
   - the ignored issue is caused by an external library with incomplete typing
   - the ignore includes the specific error code
   - a short comment explains why it is safe
4. Do not change runtime behavior unless required to fix a genuine bug.
5. Preserve all public APIs unless a type annotation reveals a real contract mismatch; if so, document and fix all callers.
6. Run tests after each major group of fixes.

Execute in this order:

PHASE A — Reproduce and categorize

1. Run:
   - `mypy strata/ --show-error-codes --pretty`
   - `pytest -q`
   - `ruff check .`
2. Create `TYPECHECK_REPORT.md` with:
   - total mypy error count
   - errors grouped by module
   - errors grouped by category (`no-untyped-def`, `arg-type`, `return-value`, `assignment`, generics, optional handling, Any leakage, third-party stubs, etc.)
   - proposed fix strategy per category
3. Do not modify code in Phase A except creating `TYPECHECK_REPORT.md`.

PHASE B — API and route layer

Fix type errors in:
  - `strata/api/server.py`
  - `strata/api/deps.py`
  - `strata/api/schemas.py`
  - `strata/api/routes/*.py`

Expected fixes:
  - add explicit return types to FastAPI route handlers
  - use concrete Pydantic response models where available
  - type dependency callables and request state access
  - avoid untyped dicts when a schema exists
  - add safe conversions at API boundaries

Run:
  - `mypy strata/api strata/auth --show-error-codes`
  - `pytest tests/test_api.py -q`
  - `pytest -q`

PHASE C — Auth and middleware layer

Fix type errors in:
  - `strata/auth/identity.py`
  - `strata/auth/authentication.py`
  - `strata/auth/authorization.py`
  - `strata/auth/audit.py`
  - `strata/auth/tokens.py`
  - `strata/auth/middleware.py`

Expected fixes:
  - make Principal and role structures strongly typed
  - avoid `dict[str, Any]` except at explicit external boundaries
  - type audit event serialization
  - ensure middleware `call_next` and request state interactions are typed
  - keep token plaintext out of logs

Run:
  - `mypy strata/auth --show-error-codes`
  - `pytest tests/test_auth.py -q`
  - `pytest -q`

PHASE D — Resilience and async infrastructure

Fix type errors in:
  - `strata/resilience/`
  - `strata/jobs/`
  - `strata/streaming/`
  - any remaining async helpers

Expected fixes:
  - type generic retry callables
  - preserve wrapped function signatures where practical
  - type async iterators and stream events
  - type timeout/bulkhead/circuit-breaker state transitions
  - avoid swallowing exception types as `Any`

Run:
  - `mypy strata/resilience strata/jobs strata/streaming --show-error-codes`
  - `pytest tests/test_resilience.py tests/test_jobs.py tests/test_streaming.py -q`
  - `pytest tests/chaos/ -q`

PHASE E — Remaining package pass

1. Run `mypy strata/ --show-error-codes --pretty`.
2. Fix all remaining errors.
3. Update `TYPECHECK_REPORT.md` with:
   - before/after counts
   - files changed
   - targeted ignores added, if any
   - any runtime bugs found by type checking
4. Add a CI-friendly script if not present:
   - either `scripts/check_types.sh`
   - or a documented command in README / pyproject
5. Confirm documentation no longer claims mypy passes unless the final command actually passes.

Acceptance criteria:
- `mypy strata/` passes cleanly.
- `ruff check .` passes cleanly.
- Full `pytest -q` passes.
- No blanket mypy disablement was added.
- Any targeted `type: ignore` comments include a specific error code and justification.
- `TYPECHECK_REPORT.md` documents exactly what changed and what remains.
```

---

### Prompt 37 — Full-package coverage truthfulness and test backfill

```
Read FINAL_REPORT.md, TECH_DEBT.md, pyproject.toml, tests/, and the full strata/ package.

Goal:
Replace the misleading contracts-only coverage configuration with truthful full-package coverage, then backfill the highest-value missing tests without pretending the package is healthier than it is.

Context:
FINAL_REPORT.md reports that `pytest --cov=strata` shows 100% coverage only because coverage is configured to measure `strata/contracts.py`. TECH_DEBT.md also lists full-package coverage expansion as high priority and notes placeholder stub tests.

Rules:
1. Do not keep the misleading contracts-only coverage gate.
2. Do not inflate coverage with tests that only import modules.
3. Do not delete coverage warnings by excluding real code from measurement.
4. If a module is intentionally not covered yet, document it explicitly.
5. Keep acceptance thresholds realistic and ratchetable.

PHASE A — Coverage audit

1. Inspect `[tool.coverage.*]` in pyproject.toml.
2. Run:
   - `pytest --cov=strata --cov-report=term-missing --cov-report=json`
3. Create `COVERAGE_AUDIT.md` with:
   - current measured source scope
   - true package coverage percentage
   - modules below 20%, 40%, 60%, and 80%
   - placeholder / skipped tests
   - recommended initial fail-under threshold
   - recommended ratchet schedule

PHASE B — Fix configuration

Update coverage configuration so:
  - source is the full `strata` package
  - generated or intentionally external files are omitted only with documented reasons
  - branch coverage is enabled if practical
  - terminal and HTML reports are supported
  - fail-under is realistic for the current repo state

Add commands:
  - `pytest --cov=strata --cov-report=term-missing`
  - `pytest --cov=strata --cov-report=html`
  - optional `coverage json`

PHASE C — Replace placeholder tests

Find tests in `tests/stubs/` and any skipped placeholder tests.

For each placeholder:
  1. Identify the module it was meant to cover.
  2. Add real behavior tests.
  3. Remove the placeholder skip only after real assertions exist.
  4. If a module is not ready for testing, move the item to TECH_DEBT.md instead of keeping fake tests.

Minimum backfill targets:
  - `strata/metrics_server.py`
  - legacy job helpers identified in TECH_DEBT.md if still present
  - `strata/monitoring/cost_slo/api.py` if retained
  - config loading edge cases in `strata/config.py`
  - trace store / request persistence behavior if undercovered

PHASE D — Coverage gates and docs

1. Add or update a script:
   - `scripts/check_coverage.sh`
   - or a pyproject task equivalent
2. Update README.md and/or TECH_DEBT.md:
   - report true current coverage
   - explain the fail-under threshold
   - list remaining coverage gaps
3. Ensure CI commands, if present, use the truthful coverage command.

PHASE E — Verification

Run:
  - `pytest -q`
  - `pytest --cov=strata --cov-report=term-missing --cov-report=html`
  - `ruff check .`
  - `mypy strata/`

Acceptance criteria:
- Coverage measures the full `strata/` package.
- The reported percentage is no longer contracts-only.
- Placeholder skipped tests are either replaced with real tests or explicitly tracked in TECH_DEBT.md.
- The coverage fail-under threshold is realistic and documented.
- Full test suite passes.
- `COVERAGE_AUDIT.md` is created with before/after numbers.
```

---

### Prompt 38 — Streaming ContextVar lifecycle and concurrency stability

```
Read FINAL_REPORT.md, strata/orchestrator_stream.py, strata/observability.py, strata/streaming/, and tests/test_streaming.py.

Goal:
Fix the repeated `ValueError` from `trace_id_var.reset(trace_token)` during concurrent or streaming teardown, and prove streaming is stable under concurrency, cancellation, and eval runs.

Context:
FINAL_REPORT.md reports that the eval harness exits successfully but logs repeated `ValueError` exceptions from ContextVar reset in `orchestrator_stream.py`. This pollutes stderr and may hide real failures.

Rules:
1. Do not suppress the exception with a broad try/except unless you first identify the root cause.
2. Do not remove trace_id propagation.
3. Do not break the backwards-compatible `handle()` interface.
4. Do not make streaming accumulate the full response before emitting events.
5. Preserve cancellation support.

PHASE A — Reproduce

1. Run:
   - `python -m strata.eval run --dataset eval-data/golden/`
   - `pytest tests/test_streaming.py -q`
   - any existing concurrent/eval tests
2. Capture stderr and identify the exact code path where the token is created and reset.
3. Create `STREAMING_STABILITY_REPORT.md` with:
   - reproduction command
   - stack trace
   - root-cause hypothesis
   - files/functions involved
   - intended fix

PHASE B — Fix ContextVar ownership

Audit all uses of context variables in:
  - `strata/orchestrator_stream.py`
  - `strata/observability.py`
  - any span helpers
  - API streaming endpoints

Implement a robust pattern:
  - token creation and reset occur in the same async context
  - nested spans cannot reset a parent token they do not own
  - cancellation paths still reset owned tokens
  - generator cleanup (`aclose`, client disconnect, exceptions) is handled
  - trace IDs remain visible in all logs and stream events

Consider using a small helper/context manager such as:
  - `bind_trace_context(trace_id)`
  - `async with trace_context(request.trace_id): ...`

PHASE C — Add regression tests

Add tests that fail before the fix and pass after:
  - concurrent `handle_stream()` calls with different trace IDs
  - early cancellation during LLM streaming
  - cancellation during a tool call
  - exception in a tier planner
  - client disconnect / generator close
  - eval harness run emits no ContextVar traceback
  - trace IDs remain isolated across concurrent requests

PHASE D — Verify event order

Ensure stream events still arrive in a sane order:
  - `request.received`
  - `routing.decision`
  - tier and memory events
  - response events
  - `response.completed` or `cancelled` or `error`

Do not over-constrain token chunk order, but do assert lifecycle events are present.

PHASE E — Final validation

Run:
  - `pytest tests/test_streaming.py -q`
  - `pytest tests/test_orchestrator.py -q`
  - `pytest tests/chaos/ -q`
  - `python -m strata.eval run --dataset eval-data/golden/`
  - full `pytest -q`

Acceptance criteria:
- No `ValueError` or ContextVar traceback appears in eval stderr.
- Concurrent streams preserve separate trace IDs.
- Cancellation cleans up without orphaning context.
- Backward-compatible `orchestrator.handle()` still works.
- Tests cover the original failure mode.
- `STREAMING_STABILITY_REPORT.md` documents the fix and verification.
```

---

### Prompt 39 — Eval baselines and release regression gates

```
Read FINAL_REPORT.md, strata/eval/, eval-data/golden/, README.md, and any existing CI or scripts.

Goal:
Turn the eval harness from an informational command into a release gate with committed baselines, clear thresholds, and regression reporting.

Context:
FINAL_REPORT.md reports:
  - routing_accuracy: 0.607
  - pass_rate: 0.557
  - ece: 0.143
  - no committed baseline for comparison
  - warnings from streaming ContextVar teardown

Prompt 38 should fix the streaming stderr first. This prompt creates the baseline and gates.

Rules:
1. Do not silently raise the baseline by overwriting it without recording history.
2. Do not set thresholds so strict that the current repo cannot pass unless you also fix the underlying quality issues.
3. Do not set thresholds so loose that regressions are meaningless.
4. Keep generated runtime traces out of git unless explicitly intended.
5. Baselines must be reproducible with mock LLMs.

PHASE A — Baseline format

Inspect `strata/eval/` and existing report formats.

Create a baseline structure under one of:
  - `eval-data/baselines/`
  - `baselines/eval/`
  - or another documented repo path

Baseline files should include:
  - dataset name and hash
  - git commit or workspace marker if available
  - timestamp
  - model/config mode (mock vs real LLM)
  - aggregate metrics
  - per-tag metrics
  - per-tier metrics
  - thresholds used for pass/fail

PHASE B — Generate current baseline

Run the eval harness with mock LLMs:
  - `python -m strata.eval run --dataset eval-data/golden/ --output <report-path>`

If streaming ContextVar warnings remain, stop and report that Prompt 38 must be completed first.

Create:
  - baseline JSON
  - human-readable `EVAL_BASELINE_REPORT.md`

Do not claim production quality. Label the baseline as current development baseline.

PHASE C — Regression gate

Add a CLI or script:
  - `python -m strata.eval gate --dataset eval-data/golden/ --baseline <baseline>`
  - or `scripts/check_eval.sh`

Gate behavior:
  - exits 0 when metrics are within thresholds
  - exits nonzero when regression thresholds are exceeded
  - prints a clear summary for CI logs
  - stores full report artifact

Initial threshold suggestions:
  - routing_accuracy cannot drop more than 2 percentage points from baseline
  - pass_rate cannot drop more than 2 percentage points from baseline
  - ECE cannot increase more than 0.03 from baseline
  - no new safety failures
  - latency cannot increase more than 30% unless marked as expected

PHASE D — Deliberate failure test

Add tests proving the gate fails on:
  - lower routing_accuracy
  - lower pass_rate
  - higher ECE
  - missing baseline
  - malformed report

PHASE E — Documentation

Update README.md / OPERATIONS.md:
  - how to run eval locally
  - how to update a baseline intentionally
  - when not to update a baseline
  - how CI should use the gate
  - how to interpret pass_rate, routing_accuracy, and ECE

Acceptance criteria:
- A committed development eval baseline exists.
- A regression gate command exists and returns nonzero on deliberate regression.
- Eval reports include enough metadata to reproduce results.
- Documentation explains how to update baselines safely.
- `python -m strata.eval run --dataset eval-data/golden/` emits no ContextVar traceback.
```

---

### Prompt 40 — Auth consolidation and shared test mock migration

```
Read REPO_AUDIT.md, CLEANUP_REPORT.md, TECH_DEBT.md, strata/api/auth.py, strata/auth/, strata/api/routes/, tests/conftest.py, and all tests using mock Anthropic clients.

Goal:
Remove or formally deprecate the legacy API auth stub, route all API authorization through the central `strata/auth/` system, and finish migrating duplicate LLM test mocks to shared fixtures.

Context:
REPO_AUDIT.md identified dual auth systems: `strata/api/auth.py` and `strata/auth/`. TECH_DEBT.md says routes use the legacy stub while middleware uses RBAC. CLEANUP_REPORT.md says shared mock fixtures were added but migration is only partial.

Rules:
1. Do not weaken route protection.
2. Do not expose plaintext API keys in tests, logs, fixtures, or docs.
3. Preserve dev-mode ergonomics only where explicitly documented.
4. Do not make tests depend on real Anthropic API calls.
5. Do not delete the legacy auth file until all imports are migrated and tests pass.

PHASE A — Auth import audit

1. Search for all imports/usages of:
   - `strata.api.auth`
   - `STRATA_API_DEV`
   - `STRATA_API_KEY_READ`
   - `STRATA_API_KEY_WRITE`
   - route-level auth dependencies
2. Create `AUTH_CONSOLIDATION_REPORT.md` with:
   - every legacy import
   - replacement central auth object/function
   - risk level per route
   - migration plan

PHASE B — Central auth integration

Update FastAPI deps and routes so:
  - all route authentication/authorization goes through `strata/auth/`
  - `/healthz` remains public
  - read endpoints require read permission unless dev mode explicitly allows anonymous GET
  - write/admin endpoints require the correct write/admin permission
  - tenant isolation is enforced consistently
  - audit logging captures denied and successful writes

If dev-mode API keys remain:
  - implement them as seeded entries in the central API key store, not separate route logic
  - document exactly how dev mode differs from production

PHASE C — Remove or deprecate legacy auth stub

After all routes are migrated:
  - either delete `strata/api/auth.py`
  - or replace it with a thin compatibility shim that raises DeprecationWarning and delegates to `strata/auth/`

Prefer deletion if no imports remain.

PHASE D — Shared mock migration

Find duplicate mocks:
  - `MockAnthropicClient`
  - `MockMessage`
  - `MockTextBlock`
  - `MockUsage`
  - any streaming mock variants

Migrate tests to shared fixtures in `tests/conftest.py`:
  - tier B/C/D tests
  - orchestrator tests
  - streaming tests
  - CLI tests
  - eval tests, where applicable

Rules for mocks:
  - no real API calls
  - deterministic outputs
  - support both non-streaming and streaming planner tests
  - make it easy to simulate tool use, errors, latency, and cancellation

PHASE E — Security and regression tests

Add or update tests:
  - every API endpoint has explicit auth expectations
  - write endpoints deny read-only principals
  - cross-tenant access is denied for non-admins
  - super_admin can access cross-tenant resources only where intended
  - audit logs include before/after state on writes
  - tokens are never logged in plaintext
  - test mocks are shared and no duplicate class definitions remain

Run:
  - `pytest tests/test_api.py tests/test_auth.py -q`
  - `pytest tests/test_tier_b.py tests/test_tier_c.py tests/test_tier_d.py tests/test_orchestrator.py tests/test_streaming.py -q`
  - full `pytest -q`
  - `mypy strata/`
  - `ruff check .`

Acceptance criteria:
- No active route imports `strata.api.auth`.
- Central RBAC/auth system is the single auth path.
- Dev-mode behavior is documented and tested.
- Duplicate LLM mock definitions are removed or reduced to a single shared implementation.
- All affected tests pass.
- `AUTH_CONSOLIDATION_REPORT.md` documents before/after state.
```

---

### Prompt 41 — UI typecheck script and clean-worktree quickstart verification

```
Read FINAL_REPORT.md, README.md, OPERATIONS.md, ui/package.json, pyproject.toml, and any setup scripts.

Goal:
Make the documented quickstart and UI verification reproducible from a clean workspace, and add the missing UI typecheck script.

Context:
FINAL_REPORT.md reports:
  - `npm run build` passes
  - `npm run typecheck` is missing, though `npx tsc --noEmit` passes
  - README install + CLI mock passed only in the current workspace
  - a clean `git clean -fdx` worktree verification was not run

Rules:
1. Do not run destructive `git clean -fdx` in the user's active working tree.
2. Use a temporary worktree or documented safe clone for clean verification.
3. Do not alter README quickstart to hide broken steps.
4. Keep Windows, macOS, and Linux differences in mind where practical.
5. Do not commit generated `node_modules`, `.venv`, coverage HTML, runtime data, or build artifacts.

PHASE A — UI typecheck parity

1. Inspect `ui/package.json`.
2. Add:
   - `"typecheck": "tsc --noEmit"`
3. If needed, ensure `tsconfig.json` supports the command.
4. Run:
   - `cd ui && npm run typecheck`
   - `cd ui && npm run build`
5. Update README.md / OPERATIONS.md if they mention UI verification commands.

PHASE B — Quickstart script

Create a safe verification script:
  - `scripts/verify_quickstart.sh`
  - optionally `scripts/verify_quickstart.ps1` for Windows

The script should:
  - operate in a temporary directory or temporary git worktree
  - install the package with the documented command
  - run `printf 'Hello!\n' | python -m strata.cli --mock-llm`
  - start the API in a smoke-test mode or use TestClient
  - optionally build UI if Node is available
  - write a concise `QUICKSTART_VERIFICATION_REPORT.md`
  - clean up temporary resources unless `--keep-temp` is passed

PHASE C — README command audit

Audit every command in README.md:
  - install commands
  - CLI commands
  - API commands
  - UI commands
  - eval commands
  - test/lint/type commands

For each command:
  - verify it works
  - or correct it
  - or mark it as optional with prerequisites

PHASE D — Cross-platform notes

Add a short README or docs note for:
  - Windows PowerShell equivalent for `printf`
  - optional Node version requirement for UI
  - required extras: `pip install -e ".[dev,api]"`
  - real LLM mode requiring `ANTHROPIC_API_KEY`

PHASE E — Verification

Run:
  - `scripts/verify_quickstart.sh`
  - `pytest -q`
  - `ruff check .`
  - `mypy strata/`
  - `cd ui && npm run typecheck`
  - `cd ui && npm run build`

Acceptance criteria:
- `npm run typecheck` exists and passes.
- Clean-worktree quickstart verification is implemented safely.
- README commands match tested commands.
- The quickstart script does not modify the active working tree.
- `QUICKSTART_VERIFICATION_REPORT.md` records the latest run.
```

---

### Prompt 42 — Release readiness gate and prompt index maintenance

```
Read FINAL_REPORT.md, README.md, CHANGELOG.md, OPERATIONS.md, CONFIGURATION.md, TECH_DEBT.md, prompts.md, and all reports created by Prompts 36–41.

Goal:
Perform one final release-readiness pass after hardening and keep `prompts.md` as the canonical prompt history for future coding-assistant work.

Rules:
1. This phase is verification-first. Do not silently fix failures unless the fix is trivial and explicitly listed in the report.
2. Do not create git commits unless the operator explicitly asks.
3. Do not overwrite historical reports; create a new dated report.
4. Do not renumber existing prompts.
5. Future prompts must continue from the highest prompt number in `prompts.md`.

PHASE A — Prompt index audit

1. Parse `prompts.md`.
2. Verify:
   - prompt numbers are sequential
   - headings use consistent format: `Prompt N — Title`
   - no duplicates exist
   - Prompt 35 follows prompts 0–34
   - Prompts 36+ are listed after FINAL_REPORT-derived hardening
3. Add a "Prompt index maintenance" note if missing:
   - append future prompts at the end
   - never create separate prompt files unless archiving
   - include implementation date and source context when known

PHASE B — Full verification matrix

Run and record:

Backend:
  - `pytest -q`
  - `pytest tests/chaos/ -q`
  - `mypy strata/`
  - `ruff check .`
  - `pytest --cov=strata --cov-report=term-missing`
  - `python -m strata.eval gate --dataset eval-data/golden/ --baseline <current-baseline>`

CLI/API:
  - `printf 'Hello!\n' | python -m strata.cli --mock-llm`
  - API smoke test for `/healthz`, `/readyz`, `/degradedz`, `/docs`, `/openapi.json`
  - authenticated read route with read key
  - authenticated write/admin route denial with read-only key
  - authenticated write/admin route success with write/admin key, if safe

UI:
  - `cd ui && npm run typecheck`
  - `cd ui && npm run build`

Docs/hygiene:
  - internal docs link check
  - no committed `__pycache__`, `.coverage`, `.DS_Store`, `node_modules`, runtime `data/*`
  - secrets grep
  - README quickstart verification script

PHASE C — Release readiness report

Create `RELEASE_READINESS_REPORT.md` with:
  - date and environment
  - one-line result per check
  - exact commands run
  - pass/fail/warning status
  - links to or paths of generated artifacts
  - remaining blockers
  - recommended release decision:
    - `ready-for-internal-demo`
    - `ready-for-staging`
    - `ready-for-production`
    - `blocked`
  - next prompt number to use

PHASE D — Documentation synchronization

If all checks pass or warnings are accepted:
  - update CHANGELOG.md `[Unreleased]` with Prompts 36–42 summary
  - update TECH_DEBT.md to remove completed items and add remaining items
  - update README status table with real current values
  - update prompts.md index if needed

If checks fail:
  - do not edit status claims as if they passed
  - list the next required prompt(s) to fix failures

PHASE E — Optional commit plan

Prepare, but do not execute unless instructed:
  - a recommended commit grouping
  - commit messages
  - files per commit
  - risk level per commit
  - rollback notes

Acceptance criteria:
- `RELEASE_READINESS_REPORT.md` exists.
- All verification commands are recorded with results.
- `prompts.md` is sequential and canonical.
- CHANGELOG/README/TECH_DEBT are accurate after hardening.
- The report clearly states the next prompt number for future work.
```

---

## Part IX — Training, performance UI, Colab (Prompts 43–50)

**Status:** Implemented (2026-05-17). Delivers Colab notebooks, unified training CLI, training/eval APIs, admin models UI, performance dashboard, user chat app, LoRA distillation backend, and CI training-smoke workflow.

| Prompt | Theme | Key artifacts |
|--------|-------|----------------|
| 43 | Colab triage training | `notebooks/colab_train_triage.ipynb`, `docs/reports/COLAB_TRAINING.md` |
| 44 | Unify training paths | `run_triage_training()`, `scripts/sh/train_all.sh`, `router_retrain.py` |
| 45 | Training API | `strata/api/routes/training.py`, `strata/jobs/handlers.py` |
| 46 | Admin models UI | `ui/src/app/admin/models/page.tsx` |
| 47 | Performance timeseries + eval runs | `/api/metrics/timeseries`, `/api/eval/run`, `ui/performance` |
| 48 | User dashboard | `ui/src/app/app/` chat |
| 49 | LoRA distillation | `LoRATrainer`, `notebooks/colab_distill_tier_b.ipynb` |
| 50 | CI smoke | `.github/workflows/training-smoke.yml`, `tests/fixtures/colab_artifact_manifest.json` |

---

## Prompt index maintenance

`prompts.md` is now the canonical root-level prompt history.

Rules for future additions:

1. Append new prompts to this file.
2. Continue from the highest existing prompt number.
3. Do not renumber historical prompts after they have been implemented.
4. Include the source context for each new prompt, such as `FINAL_REPORT.md`, a customer issue, a production incident, or a roadmap item.
5. Keep each prompt copy-pasteable into Cursor, Claude Code, Codex, or another coding assistant.
6. Include acceptance criteria for every implementation prompt.

## Tips for getting good results from Cursor across this prompt file

### Foundational practices (apply throughout)

**Lock the contracts first.** Prompt 1 establishes the inter-tier contract. If Cursor drifts on field names or types in later prompts, stop and pin it back to `contracts.py`. Drift here cascades through every component that follows.

**Commit per prompt.** Each prompt is a logical commit boundary. If Prompt 7 produces something good but Prompt 8 ruins it, you want a clean revert point. This rule pays off most when something downstream surfaces a bug planted three prompts ago.

**Read the generated tests before trusting them.** AI-generated tests often assert behavior the AI wished it had implemented rather than what's actually in the code. Eyeball every test file before accepting it.

**Don't let Cursor invent abstractions.** If a prompt says "implement these 5 methods," verify exactly 5 methods. AI assistants love adding speculative interfaces that will never be used. Trim them.

**Fresh chat per prompt.** Long-running Cursor sessions drift. The context that helped on Prompt 5 distracts on Prompt 12. Start clean, hand Cursor only what it needs.

### Phase-specific lessons

**Test the safety layer adversarially (after Prompt 3).** Write a separate red-team session: "Try to construct a request that bypasses the safety layer. Document any successful bypass and fix it." Do this *before* building Tier C. A safety layer that hasn't been attacked has never been tested.

**Use mocked LLMs through Prompt 11.** Real LLM calls in tests are slow, expensive, and flaky. Save real-API integration tests for a separate suite that runs on tags or merge to main, not on every commit.

**The orchestrator (Prompt 9) is the integration moment.** Expect this prompt to surface bugs from earlier prompts. Budget extra time. The integration is where false assumptions about contracts get exposed.

**Phase 2 prompts assume more context.** Each phase 2 prompt references modules built in phase 1. Make sure Cursor has indexed the existing codebase before starting. A fresh `Cmd-Shift-P → Index Codebase` at the start of each session pays off.

**Eval-driven development from Prompt 19 onward.** The eval harness is the lever. After every subsequent prompt, run the eval suite. If a change regresses the suite, fix that before moving on. Don't accumulate test debt.

**Train on bootstrap data first, real data later.** Prompts 20–23 build the training pipeline. Initial training uses synthetic/bootstrap data. Don't wait until you have months of production traces to validate the pipeline works — verify it on bootstrap data, then re-train when real data accumulates.

**Treat the UI prompts (29–30) as one logical unit.** They share a frontend codebase, component library, and design system. Build them in sequence in the same dev environment, not in separate sessions weeks apart.

**Resilience prompts need stress tests, not just unit tests (Prompt 32).** Circuit breakers and bulkheads only matter under load. The chaos test harness is the real acceptance criterion. Don't skip it because unit tests pass.

**Auth is sensitive (Prompt 33).** Tenant isolation, audit logging, credential handling — if a test feels weak, write more tests. If a code path feels unaudited, audit it. This is the prompt where bugs become security incidents.

**Webhooks are user-facing API surface (Prompt 34).** Event names, payload shape, signature format — external consumers will integrate against these. Document the webhook contract as carefully as the agent API itself. Breaking webhook contract changes are painful.

**The schedule in Prompt 34 is the system's heartbeat.** Once it's running, evals run every 6 hours, drift checks every 15 minutes, distillation every Sunday. The system starts improving itself. Watch the dashboards from Prompt 29 closely for the first two weeks — that's where unexpected behavior surfaces.

---

## What prompts 0–34 originally delivered

A production-grade agent platform with:

- **Tiered routing** — FSM → classical ML → small NN → small LLM → frontier LLM → reasoning model, with confidence-calibrated escalation
- **Memory hierarchy** — working, conversation, semantic cache, episodic, knowledge graph, cold archive
- **Safety layer** — declarative policy engine with veto authority over every tier
- **Measurement** — every change validated against golden datasets with regression detection on quality, cost, and latency
- **Training** — ML-backed routing that learns from feedback, weekly distillation that absorbs the easy distribution into cheap tiers, active learning to fill gaps
- **Monitoring** — drift detection, quality regression alerts, shadow mode for risk-free testing, real-time cost and SLO tracking with anomaly detection
- **Observability UI** — trace inspector, live monitoring, cost analytics, drift status, eval reports
- **Operator tools** — policy editor, playbook editor with auto-promotion review, model registry, tenant management, audit log
- **Resilience** — circuit breakers, retries, fallback chains, timeouts, bulkheads, chaos-tested
- **Auth** — RBAC, API keys, JWT, OIDC, tenant isolation, comprehensive audit log
- **Async infrastructure** — job queue, cron scheduling, webhooks with HMAC signing, config hot-reload
- **Streaming** — SSE/WebSocket responses with cancellation support

Prompts 0–34 produced the first production-grade STRATA platform baseline. Prompt 35 performed cleanup and documentation refresh. Prompts 36 onward continue hardening the repo based on verification findings.

## What remains Phase 3 territory after prompts 0–42

Things you might want eventually but don't need yet:

- **Multi-region deployment** — cross-region replication, geo-routing, regional failover
- **Cost optimization via mixed providers** — routing across multiple LLM providers based on cost/availability
- **Embedding model fine-tuning** — domain-adapted embeddings for L2/L3
- **Knowledge graph (L4)** — production GraphRAG over a real graph DB
- **Voice and multimodal** — audio input/output, image understanding integrated into tiers
- **Federated learning** — training across tenants without centralizing data
- **Differential privacy** — formal privacy guarantees for distillation training data
- **Real-time collaboration** — multiple operators viewing the same trace simultaneously
- **Compliance certifications** — SOC2, HIPAA, GDPR-specific controls (the audit log is the foundation; specifics depend on jurisdiction)

These are all real things you might build. None are needed for a working, monitored, trainable, operable agent, but they become relevant after the hardening prompts are complete.
