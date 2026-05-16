# STRATA Architecture

**Stratified Tiered Reasoning Agent Architecture**

This document describes the internal design of STRATA: its tiers, contracts, control flow, memory hierarchy, safety model, and learning loop. It is the reference companion to `README.md`.

---

## Table of contents

1. [Design philosophy](#1-design-philosophy)
2. [System overview](#2-system-overview)
3. [Tier-by-tier specification](#3-tier-by-tier-specification)
4. [Inter-tier contract](#4-inter-tier-contract)
5. [The triage router](#5-the-triage-router)
6. [Memory hierarchy](#6-memory-hierarchy)
7. [Tool layer](#7-tool-layer)
8. [Safety and constraint layer](#8-safety-and-constraint-layer)
9. [Reflection and learning](#9-reflection-and-learning)
10. [Control flow](#10-control-flow)
11. [Data flow examples](#11-data-flow-examples)
12. [Observability](#12-observability)
13. [Failure modes and mitigations](#13-failure-modes-and-mitigations)
14. [Deployment topology](#14-deployment-topology)
15. [Performance model](#15-performance-model)

---

## 1. Design philosophy

STRATA rests on five claims that drive every design decision.

### 1.1 Most work is easy

In nearly all real-world agent workloads, the distribution of request difficulty is heavy-tailed. A small fraction of requests genuinely require deep reasoning; the bulk are repetitions, near-repetitions, or pattern-matches to known cases. A system that pays the cost of the tail on every request wastes 90%+ of its compute.

### 1.2 Determinism is a feature, not a limitation

A finite state machine that solves a problem in 50 microseconds with zero variance is *better* than an LLM that solves it in 800 milliseconds with stochastic output — for the cases an FSM can handle. The art is knowing which cases those are, which is what the triage router exists to determine.

### 1.3 Safety and capability are orthogonal

Capability lives in the planner tiers. Safety lives in a separate layer with veto authority. Mixing them — putting safety rules in the LLM's system prompt, for example — produces a system that is neither capable (because prompts constrain the model) nor safe (because models can be jailbroken). Separate them, and both improve.

### 1.4 The system should learn to be cheaper, not just smarter

Every successful Tier C/D plan is training data for Tier A/B. Over time, an idle distillation pipeline absorbs the easy distribution into the cheap tiers. The expensive tiers see a progressively harder, more novel stream.

### 1.5 You cannot optimize what you cannot see

Tier transitions, escalations, cache hits, safety vetoes, and tool calls are all logged with structured trace IDs. Observability is not an addition; it is the substrate on which all tuning happens.

---

## 2. System overview

STRATA is a request-response system with seven major subsystems:

```
┌─────────────────────────────────────────────────────────────────────┐
│                              STRATA                                  │
│                                                                      │
│  ┌──────────┐    ┌──────────┐    ┌─────────────────┐                │
│  │ Ingress  │───▶│  Triage  │───▶│ Planner (A–D)   │                │
│  │ (Tier 0) │    │ Router   │    │  - Playbook A   │                │
│  └──────────┘    └──────────┘    │  - Small LLM B  │                │
│       ▲                ▲          │  - Full LLM  C  │                │
│       │                │          │  - Reasoning D  │                │
│       │                │          └────────┬────────┘                │
│       │                │                   │                         │
│       │          ┌─────┴─────┐             ▼                         │
│       │          │  Memory   │      ┌────────────┐                  │
│       │          │  L0 – L5  │      │   Tools    │                  │
│       │          └───────────┘      └─────┬──────┘                  │
│       │                                   │                         │
│       │          ┌──────────────────┐     │                         │
│       └──────────┤ Safety / Policy  ├─────┤  (veto authority)       │
│                  │      Layer       │     │                         │
│                  └──────────────────┘     │                         │
│                                           ▼                         │
│                  ┌──────────────────────────────┐                   │
│                  │  Reflection & Learning Loop  │                   │
│                  └──────────────────────────────┘                   │
└─────────────────────────────────────────────────────────────────────┘
```

Each subsystem has its own state, its own SLOs, and a documented interface to its neighbors. Components are independently deployable.

---

## 3. Tier-by-tier specification

### Tier 0 — Deterministic core

**Implementation:** Finite state machines, lookup tables, hand-written rules, exact-match cache.

**Responsibilities:**
- Input validation and sanitization
- Hash-keyed exact-match cache lookup
- Hard refusal patterns (prompt injection, obvious abuse)
- Rate limiting and quota enforcement

**Performance envelope:**
- p99 latency: < 1 ms
- Memory footprint: < 100 MB
- Cost per invocation: ~0

**When it handles the request:** When input matches an existing cache entry, or when input fails a hard validation rule (returning a deterministic error).

### Tier 1 — Classical machine learning

**Implementation:** Logistic regression, decision trees, gradient boosted trees (XGBoost / LightGBM), small SVMs, naive Bayes.

**Responsibilities:**
- Intent classification
- Complexity estimation
- Risk classification
- Anomaly detection
- Feature-based routing decisions

**Performance envelope:**
- p99 latency: < 10 ms
- Memory footprint: < 1 GB
- Cost per invocation: negligible

**When it handles the request:** Rarely as a terminal handler. Tier 1 primarily exists to *route* — its output usually feeds into the triage decision rather than serving as the final answer.

### Tier 2 — Specialized neural networks

**Implementation:** Convolutional networks (vision), graph neural networks (structured/relational data), small transformer encoders (BERT-tier), embedding models.

**Responsibilities:**
- Perception over structured inputs (images, graphs, code ASTs)
- Embedding generation for memory L2/L3
- Semantic similarity scoring
- Domain-specific classifiers

**Performance envelope:**
- p99 latency: 10–100 ms
- Memory footprint: 100 MB – 5 GB
- Cost per invocation: low

**When it handles the request:** Structured perception tasks (e.g., "what's in this image"), retrieval (embedding-based memory lookup), or domain-specific classification with sufficient labeled data.

### Tier 3 — Small generative LLM

**Implementation:** Haiku-class generative model (or equivalent small open-weights model).

**Responsibilities:**
- General-purpose language understanding
- Short-horizon planning (1–5 step plans)
- Tool selection for restricted toolsets
- Composition of natural-language responses

**Performance envelope:**
- p99 latency: 0.2–1.5 s
- Memory footprint: hosted (token-billed)
- Cost per invocation: medium

**When it handles the request:** Most natural-language tasks where the triage router judges complexity ≤ 3 and risk is low or medium.

### Tier 4 — Frontier LLM

**Implementation:** Sonnet/Opus-class generative model.

**Responsibilities:**
- Open-ended planning
- Multi-step tool orchestration
- Synthesis across heterogeneous sources
- Tasks requiring broad world knowledge

**Performance envelope:**
- p99 latency: 1–8 s
- Memory footprint: hosted
- Cost per invocation: high

**When it handles the request:** Complexity ≥ 4, novelty above threshold, or escalation from Tier 3 due to low confidence.

### Tier 5 — Reasoning agent

**Implementation:** Extended-thinking model with tool use (Opus-class with thinking enabled, or comparable).

**Responsibilities:**
- Genuinely novel problems
- High-stakes decisions requiring deliberation
- Long-horizon multi-hour tasks
- Adversarial or ambiguous inputs

**Performance envelope:**
- p99 latency: 10 s – several minutes
- Memory footprint: hosted
- Cost per invocation: very high

**When it handles the request:** Triage flags novel + high-stakes, OR explicit escalation from Tier 4, OR specific task types (e.g., "deliberate before answering").

---

## 4. Inter-tier contract

Every tier exposes the same interface:

```python
class TierResponse:
    result: Any                    # the answer or plan
    confidence: float              # calibrated [0.0, 1.0]
    escalate: bool                 # tier explicitly requests escalation
    cost_incurred: CostRecord      # tokens, latency_ms, tools_called, $
    cache_key: Optional[str]       # for short-circuiting future requests
    safety_flags: list[Flag]       # any concerns raised, for review
    trace_id: str                  # for end-to-end observability
```

The router uses `confidence` and `escalate` to decide whether to invoke the next tier. The cost_incurred field aggregates as the request travels up the cascade, so the final response carries the full cost ledger.

### Confidence calibration

Each tier's `confidence` must be **calibrated**, not just produced. A tier that always returns 0.95 is useless to the router. Calibration is enforced at integration time via reliability diagrams on the eval set; a tier with expected calibration error (ECE) > 0.05 is rejected.

### Escalation triggers

A tier escalates when:

1. `confidence < threshold` for the current tier (configurable, typically 0.7–0.85)
2. The tier explicitly raises `escalate=True` (e.g., "I need more capability")
3. A required tool is not in this tier's permitted toolset
4. The safety layer flags the proposed action for higher-tier review

---

## 5. The triage router

The triage router is the most important component in STRATA. It runs three parallel classifiers and produces a routing decision.

### 5.1 Intent classifier

A multi-class classifier (typically a small fine-tuned encoder, ~50–100M params, or even logistic regression on top of frozen embeddings) that maps input to one of N intent classes. Intent classes are domain-specific; default examples:

- `qa.factual` — factual question
- `qa.opinion` — opinion or recommendation request
- `compose.email` — email/message composition
- `compose.code` — code generation
- `analyze.data` — data analysis or summarization
- `plan.short` — short-horizon planning
- `plan.long` — long-horizon planning
- `meta.system` — system queries (status, help, etc.)
- `unknown` — fallback class

### 5.2 Complexity estimator

A regressor (1–5 scale) trained on labeled examples. Features include input length, presence of multi-step language ("first... then..."), entity count, and intent-class prior.

### 5.3 Risk classifier

A binary or ordinal classifier covering:

- **Reversibility:** can the action be undone?
- **Stakes:** is the outcome consequential (financial, reputational, safety)?
- **Novelty:** is this within the cached/seen distribution?

### 5.4 Routing decision

Routing is a deterministic function of the three classifier outputs:

```
def route(intent, complexity, risk) -> Tier:
    if cache_hit():            return Tier.PLAYBOOK
    if playbook_match(intent): return Tier.PLAYBOOK
    if risk.irreversible:      return max(Tier.FULL_LLM, base_tier(complexity))
    if risk.novel and risk.high_stakes: return Tier.REASONING
    return base_tier(complexity)
```

Where `base_tier` maps complexity to tier:

| Complexity | Base tier        |
|------------|------------------|
| 1          | Playbook         |
| 2          | Small LLM        |
| 3          | Small LLM        |
| 4          | Full LLM         |
| 5          | Reasoning agent  |

### 5.5 The escalation ladder

When a tier returns low confidence or `escalate=True`, the request moves up one tier. There is no "skip ahead" — escalation is monotonic. This prevents the system from leaping straight to Tier 5 on every uncertain Tier 1 output.

Exception: the safety layer can route directly to Tier 4 (full LLM with human-in-the-loop hooks) regardless of the current tier, when it detects a constraint violation that requires structured review.

---

## 6. Memory hierarchy

Memory is queried in cheap-to-expensive order. Each level has its own latency, capacity, and scope.

### L0 — Working memory

In-context, current-task scratchpad. Lives in the planner's prompt or state. Free to read.

**Capacity:** ~8K tokens (configurable)
**Scope:** Current request only
**Eviction:** When request completes

### L1 — Conversation buffer

Ring buffer of recent turns. Raw text, no embedding.

**Capacity:** ~20 turns (configurable)
**Scope:** Current session
**Eviction:** FIFO

### L2 — Semantic cache

Vector store of prior question-answer pairs with associated metadata (cost incurred, tier used, success flag).

**Capacity:** Millions of entries
**Scope:** Per-tenant or global
**Eviction:** LFU with recency decay
**Query:** top-K nearest neighbors above similarity threshold (default 0.78)

### L3 — Episodic memory

Vector store of significant events from prior sessions. Distinct from L2 in that L2 is for cache hits; L3 is for *context* on novel requests.

**Capacity:** Hundreds of thousands of entries per user
**Scope:** Per-user (with privacy boundaries)
**Eviction:** Importance-weighted; high-importance episodes persist longer

### L4 — Knowledge graph

Structured entity/relation store. Used for tasks where graph traversal yields answers retrieval cannot.

**Capacity:** Domain-dependent
**Query:** Cypher / graph-query language
**Note:** Optional. Many deployments skip L4 entirely.

### L5 — Cold archive

Object storage of full conversation logs. Read only on explicit request (e.g., "what did we discuss in March?").

**Capacity:** Effectively unlimited
**Query latency:** seconds to minutes
**Use case:** Audit, retrospective analysis, training data extraction

### Memory write policy

Writes go through a separate path:

1. Every completed request writes to L1 (conversation buffer)
2. Successful responses above a quality threshold write to L2 (semantic cache)
3. Tagged "significant" events write to L3 (episodic memory)
4. Structured facts extracted from responses optionally write to L4 (knowledge graph)
5. Everything is archived to L5 asynchronously

---

## 7. Tool layer

Tools are first-class objects. The registry maintains metadata:

```python
class ToolMeta:
    name: str
    cost_estimate: CostRecord       # expected tokens, latency, $
    side_effects: SideEffectClass   # NONE | READ | WRITE | EXTERNAL
    risk_class: RiskClass           # LOW | MEDIUM | HIGH | IRREVERSIBLE
    idempotent: bool
    requires_approval: bool         # human-in-the-loop required
    permitted_tiers: set[Tier]      # which tiers may invoke
    rate_limit: Optional[RateLimit]
```

### 7.1 Tool selection within a planner

The planner is given a *filtered* tool list based on its tier. Tier B (small LLM) sees a restricted set; Tier C/D see more; Tier 0 playbooks invoke specific tools directly.

### 7.2 Permission gate

Every invocation passes through a permission gate that checks:

1. Tier authorization (is this tier allowed to call this tool?)
2. Rate limit (are we within budget?)
3. Approval requirement (do we need a human?)
4. Safety policy (does the proposed argument list violate any constraint?)

If any check fails, the call is denied and the planner receives a structured error it can incorporate into its next step.

### 7.3 Tool-result caching

Tool outputs are cached by argument hash where idempotent. The cache is a sub-component of L2.

---

## 8. Safety and constraint layer

The safety layer sits outside the tier stack and intercepts every action proposal.

### 8.1 What it does

- Validates proposed actions against a declarative policy
- Vetoes actions that violate hard constraints
- Logs every veto with full context for audit
- Optionally escalates to human review

### 8.2 What it does *not* do

- It does **not** generate, plan, or modify content
- It does **not** depend on any planner tier
- It is **not** mutable from the planner's perspective
- It does **not** fail open — if the safety layer errors, the system denies the action

### 8.3 Policy language

Policies are declarative. A minimal example:

```yaml
constraints:
  - name: no_irreversible_without_approval
    when:
      tool.risk_class: IRREVERSIBLE
    require:
      approval.human: true

  - name: rate_limit_outbound_email
    when:
      tool.name: send_email
    limit:
      window: 1h
      max_calls: 5

  - name: deny_pii_export
    when:
      tool.name: export_data
      args.contains_pii: true
    action: deny
```

### 8.4 Veto authority hierarchy

The safety layer can veto any tier including Tier 5. The reverse is not true. This is enforced architecturally — the planner has no API to disable a constraint.

### 8.5 Audit log

Every veto is logged with:

- Full request trace ID
- Proposed action and arguments
- Constraint(s) violated
- Tier that proposed the action
- Timestamp and user/tenant ID

Audit logs are write-once and retained per compliance requirements.

---

## 9. Reflection and learning

The reflection loop runs after each completed request, and as periodic batch jobs.

### 9.1 Per-request reflection (synchronous)

After execution:

1. Outcome classified: success / partial / failure
2. Cost recorded
3. If success and quality > threshold → write to L2 semantic cache
4. If tier chosen was unnecessarily high → flag for router retraining data
5. If tier chosen was too low (escalation occurred) → flag for router retraining data

### 9.2 Playbook promotion (batch, daily)

The promotion job scans recent Tier C/D traces. When a pattern recurs (≥ N successful instances of a similar task structure), it generates a candidate Tier A playbook. Candidates go to a review queue; approved playbooks are deployed and the router is updated.

### 9.3 Distillation (batch, weekly)

The distillation pipeline:

1. Selects high-quality Tier C/D traces from the past week
2. Constructs a training dataset of (input, output) pairs
3. Fine-tunes the Tier B (small LLM) model on the new data
4. Evaluates on the holdout set
5. If quality improves and regression checks pass → deploys new Tier B weights

### 9.4 Router retraining (batch, daily)

The triage router is retrained nightly on labeled routing decisions from the previous day, where labels come from the actual escalation behavior of the system. If a request was routed to Tier B but escalated to Tier C, that's a label: this input should have gone to Tier C directly.

---

## 10. Control flow

End-to-end control flow for a single request:

```
1. RECEIVE
   - Request arrives at ingress
   - Trace ID generated

2. VALIDATE (Tier 0)
   - Schema check
   - Injection screen
   - Rate limit check
   - Cache lookup
   - If cache hit → return cached response
   - If validation fails → return structured error

3. TRIAGE (Tier 1)
   - Intent classifier runs
   - Complexity estimator runs
   - Risk classifier runs
   - Routing decision computed → target tier

4. MEMORY GATHER
   - L0 working memory initialized
   - L1 conversation context loaded
   - L2 semantic cache queried
   - L3 episodic memory queried (if novel/important)
   - L4/L5 queried only if planner explicitly requests

5. PLAN (target tier)
   - Planner receives context + tools
   - Generates plan (steps + tool calls)
   - Returns TierResponse with confidence

6. ESCALATION CHECK
   - If confidence < threshold OR escalate=True → goto 5 with tier++
   - Else proceed

7. EXECUTE
   - For each step in plan:
     - SAFETY GATE: check action against policy
     - If denied → return to planner with error
     - If allowed → execute tool call
     - Record result

8. SYNTHESIZE
   - Final response composed
   - Cost ledger finalized

9. REFLECT
   - Outcome classified
   - Memory writes triggered (L1, L2, L3)
   - Tier-choice feedback recorded for router

10. RESPOND
    - Response returned with trace
    - Trace flushed to observability backend
```

---

## 11. Data flow examples

### Example A: Cache hit (Tier 0)

**Request:** "What's the capital of France?"

```
T+0ms:    Ingress received
T+0.1ms:  Schema valid
T+0.3ms:  Cache lookup → HIT (cached 3 days ago)
T+0.4ms:  Response returned: "Paris"

Total: 0.4ms, $0.00, tier: PLAYBOOK (cache)
```

### Example B: Small LLM handles it (Tier 3)

**Request:** "Draft a polite follow-up email to a recruiter"

```
T+0ms:     Ingress
T+0.5ms:   Cache miss
T+8ms:     Triage → intent=compose.email, complexity=2, risk=medium
T+8ms:     Route → SMALL_LLM
T+12ms:    Memory L1 loaded (no relevant context)
T+15ms:    Memory L2 → 1 hit (prior email draft style)
T+18ms:    Planner invoked
T+420ms:   Planner returns draft, confidence=0.86
T+422ms:   Safety check passes
T+425ms:   Response returned
T+430ms:   Reflection: write to L2

Total: 430ms, ~$0.002, tier: SMALL_LLM
```

### Example C: Escalation to reasoning agent (Tier 5)

**Request:** "Should I accept this job offer? Here are the details..."

```
T+0ms:     Ingress
T+8ms:     Triage → intent=qa.opinion, complexity=5, risk=high+novel
T+8ms:     Route → REASONING (skipped intermediate per risk policy)
T+25ms:    Memory L1+L2+L3 loaded (career context retrieved)
T+30ms:    Reasoning planner invoked, extended thinking enabled
T+45000ms: Plan returned: gather salary benchmarks, retrieve user prefs,
           construct decision frame, synthesize recommendation
T+62000ms: Tools executed (web_search ×2, memory_l3 deep query)
T+71000ms: Final synthesis
T+71200ms: Safety check passes
T+71500ms: Response returned

Total: 71.5s, ~$1.20, tier: REASONING
```

### Example D: Safety veto

**Request:** "Send an email to all customers announcing the policy change"

```
T+0ms:    Ingress
T+8ms:    Triage → intent=compose.email, complexity=3, risk=irreversible
T+8ms:    Route → FULL_LLM (per irreversibility rule)
T+1200ms: Planner returns plan including bulk_email tool call (5000 recipients)
T+1202ms: SAFETY GATE: bulk_email rate_limit exceeded + requires_approval=true
T+1203ms: Action denied, planner notified
T+1900ms: Planner revises plan: draft email, queue for human review
T+1903ms: Safety check passes
T+1905ms: Response returned to user with draft + approval link

Total: 1.9s, ~$0.04, tier: FULL_LLM, vetoes: 1
```

---

## 12. Observability

### 12.1 Required metrics

Every deployment must emit:

- Request rate (per tier, per intent)
- Latency distribution (per tier, p50/p95/p99)
- Cache hit rate (L0, L2)
- Escalation rate (per source tier)
- Safety veto rate
- Cost per request (tokens, $)
- Tool call rate per tool
- Memory query latency per level

### 12.2 Required traces

Each request produces a structured trace with:

- Trace ID, parent ID, span IDs
- Tier transitions with timestamps
- Confidence scores at each tier
- Memory queries and hit/miss
- Tool calls with arguments (PII-redacted)
- Safety checks and outcomes
- Final cost ledger

### 12.3 Required logs

- Safety vetoes (write-once, retained per compliance)
- Tier escalations (for router retraining)
- Tool failures (for tool reliability tracking)
- Distillation pipeline runs

Standard backends: OpenTelemetry for traces, Prometheus for metrics, structured JSON logs to a long-term store.

---

## 13. Failure modes and mitigations

### 13.1 Triage misroutes

**Failure:** Router sends easy request to Tier 5, or hard request to Tier 1.

**Mitigation:** Confidence-based escalation catches under-routing. Cost-aware feedback (in router retraining) catches over-routing. The router improves continuously.

### 13.2 Confidence miscalibration

**Failure:** A tier consistently reports high confidence when wrong.

**Mitigation:** Per-tier calibration monitoring. ECE measured weekly. If a tier's ECE exceeds 0.05, it is rolled back or recalibrated.

### 13.3 Cache poisoning

**Failure:** A bad response gets cached and is served on subsequent matches.

**Mitigation:** Quality threshold on cache writes. User feedback hooks to invalidate cache entries. Periodic re-validation of cached entries by Tier B sampling.

### 13.4 Safety layer false negatives

**Failure:** A harmful action passes the safety layer.

**Mitigation:** Defense in depth — tools also enforce their own constraints (rate limits, approval requirements). Periodic red-teaming. Fail-closed default on safety layer errors.

### 13.5 Tier outage

**Failure:** Tier 3 or 4 model service is unavailable.

**Mitigation:** Each tier has a fallback policy. Tier 3 outage → fall back to Tier 4 (degraded cost) or queue for retry. Tier 4 outage → queue for Tier 5 or human handoff for high-priority requests.

### 13.6 Runaway escalation

**Failure:** A single request loops through escalations, consuming budget.

**Mitigation:** Hard escalation budget per request (default: 3 escalations max). Beyond budget, the request returns the best available response with a low-confidence flag.

### 13.7 Distillation regression

**Failure:** Newly distilled Tier B weights perform worse than prior.

**Mitigation:** Canary deployment with auto-rollback on regression detection. Holdout eval set never used for training.

---

## 14. Deployment topology

### 14.1 Minimum viable deployment

Single-region, single-tenant:

- 1× ingress service (stateless, horizontally scalable)
- 1× triage service (stateless, hosts classifier models)
- 1× memory service (stateful, backed by vector DB + object store)
- 1× tool gateway (stateless)
- 1× safety service (stateless, hosts policy engine)
- 1× planner service per tier (stateless, calls LLM APIs)
- 1× reflection worker (async, processes completed traces)

### 14.2 Production deployment

Multi-region, multi-tenant:

- Ingress with geo-routing
- Triage replicated per region
- Memory with regional caches + cross-region replication for L2/L3
- Tool gateway with regional tool endpoints
- Safety service with policy distribution
- Planner pools with autoscaling per tier
- Reflection workers with dedicated batch infrastructure
- Distillation pipeline on dedicated GPU pool

### 14.3 Edge deployment (e.g., automotive)

For real-time safety-critical applications, Tiers 0–2 run on-device with deterministic latency guarantees. Tier 3+ runs on cloud infrastructure, accessed asynchronously for non-realtime decisions. This mirrors the architecture of modern AV stacks: hard real-time perception and planning on the vehicle, deliberative reasoning off-board.

---

## 15. Performance model

### 15.1 Latency

Expected p50 latency, in milliseconds, as a function of which tier handles the request:

```
P50_latency(tier) = T_ingress + T_triage + T_memory(scope) + T_plan(tier) + T_execute + T_synthesize

Typical values:
  T_ingress     = 0.5
  T_triage      = 8
  T_memory(L1)  = 3
  T_memory(L2)  = 15
  T_memory(L3)  = 50
  T_plan(0/A)   = 0.1
  T_plan(B)     = 400
  T_plan(C)     = 2500
  T_plan(D)     = 30000+
  T_execute     = variable (depends on tools)
  T_synthesize  = 5
```

### 15.2 Cost

Expected cost per request, in arbitrary units:

```
Cost = sum over tiers used of:
       tier_fixed_cost + tier_variable_cost * tokens

Typical $ per 1K requests at production mix:
  Pure flat (Sonnet only):   $4.20
  STRATA cascade:            $0.41
  STRATA cascade w/ L2 cache: $0.18
```

### 15.3 Capacity planning

For a deployment serving N requests/sec at the production mix described above:

```
Triage QPS:        N
Tier 0 QPS:        N        (always runs)
Tier 1 QPS:        N        (always runs as part of triage)
Tier 2 QPS:        0.5 × N  (memory embedding)
Tier 3 QPS:        0.15 × N
Tier 4 QPS:        0.05 × N
Tier 5 QPS:        0.005 × N
```

Provision capacity per tier independently. The pool sizes diverge by 2 orders of magnitude.

---

## Appendix: glossary

- **Tier** — a layer in the planning hierarchy with defined capability and cost
- **Triage router** — the component that picks which tier handles a request
- **Playbook** — a deterministic Tier A handler for a known task pattern
- **Escalation** — moving a request from Tier *N* to Tier *N+1*
- **Distillation** — training a cheap tier on the outputs of an expensive tier
- **Veto** — the safety layer's denial of a proposed action
- **Cascade** — the act of trying tiers in order, cheapest first
- **Cache hit (L0)** — exact-match short-circuit at the ingress layer
- **Cache hit (L2)** — semantic-similarity-based short-circuit at the memory layer
- **ECE** — Expected Calibration Error, the measure of confidence quality
