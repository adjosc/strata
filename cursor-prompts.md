# STRATA: Cursor Implementation Prompts

A sequenced set of prompts to drive Cursor (or any agentic coding assistant) through a from-scratch implementation of the STRATA architecture. Each prompt is scoped to a single coherent unit of work, references the design documents, and has explicit acceptance criteria.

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

---

## Prompt 0 — Project scaffolding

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

## Prompt 1 — Core contracts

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

## Prompt 2 — Tool registry and permission gate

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

## Prompt 3 — Safety policy engine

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

## Prompt 4 — Memory hierarchy (L0–L2)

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

## Prompt 5 — Triage router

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

## Prompt 6 — Tier 0 ingress and exact-match cache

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

## Prompt 7 — Tier C planner (frontier LLM with tool use)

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

## Prompt 8 — Playbook executor (Tier A)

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

## Prompt 9 — Orchestrator and control flow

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

## Prompt 10 — Tier B (small LLM) and Tier D (reasoning)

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

## Prompt 11 — Reflection loop and learning hooks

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

## Prompt 12 — Observability and CLI demo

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

## Optional follow-up prompts (advanced features)

These add depth but aren't required for a working MVP.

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

## Tips for getting good results from Cursor on this project

**Lock the contracts first.** Prompt 1 establishes the inter-tier contract. If Cursor drifts on field names or types in later prompts, stop and pin it back to contracts.py. Drift here cascades.

**Test the safety layer adversarially.** When Prompt 3 is done, write a separate red-team prompt: "Try to construct a request that bypasses the safety layer. Document any successful bypass and fix it." Do this *before* building Tier C.

**Use mocked LLMs through Prompt 11.** Real LLM calls in tests are slow, expensive, and flaky. Save real-API integration tests for a separate suite that runs less often.

**Don't let Cursor invent abstractions.** If a prompt says "implement these 5 methods," verify exactly 5 methods. AI assistants love adding speculative interfaces. Trim them.

**Commit per prompt.** If Prompt 7 produces something good but Prompt 8 ruins it, you want a clean revert point.

**The orchestrator (Prompt 9) is the integration moment.** Expect this prompt to surface bugs from earlier prompts. Budget extra time for it.

**Read the generated tests before trusting them.** AI-generated tests often assert behavior the AI wished it had implemented rather than what's actually in the code. Eyeball them.
