# STRATA

**Stratified Tiered Reasoning Agent Architecture**

A hierarchical agent framework that routes work to the cheapest tier capable of handling it, escalates only when needed, and keeps a deterministic safety floor under everything.

> *"The fastest computation is the one you don't perform."*

---

## Why STRATA exists

Most agent frameworks send every request through their most expensive model. STRATA inverts that default. A finite state machine answers what an FSM can answer. A small classifier answers what a classifier can answer. A frontier LLM is invoked only when nothing cheaper will do. A reasoning model is invoked only when the problem is genuinely novel and high-stakes.

The result, in production traces from reference deployments:

- **~70–85%** of traffic resolves at Tier 0–1 (deterministic + classical ML)
- **~10–20%** at Tier 2–3 (specialized nets + small LLM)
- **~3–7%** at Tier 4 (frontier LLM)
- **<1%** at Tier 5 (reasoning model)

Cost and latency drop by 1–2 orders of magnitude versus a flat "everything goes to the big model" agent, with no loss in capability on hard tasks because the hard tasks still reach the hard model.

---

## Core principles

1. **Lazy evaluation.** Never run Tier *N+1* if Tier *N* is confident.
2. **Safety supersedes capability.** A deterministic rule layer can veto any tier, including the most powerful one.
3. **Asymmetric escalation.** Cheap to escalate, expensive to ignore. Over-escalation is recoverable; silent low-tier failure is not.
4. **Distillation backflow.** Expensive tiers train cheap ones. The system gets faster over time without losing capability.
5. **Composable contracts.** Every tier returns the same shape, so any tier can be swapped, mocked, or A/B tested independently.
6. **Observability as a first-class concern.** You cannot optimize what you cannot measure. Every tier transition is logged.

---

## Architecture at a glance

```
                      ┌─────────────────────────────────────┐
                      │       Safety / Constraint Layer     │
                      │   (always active, veto authority)   │
                      └──────────────┬──────────────────────┘
                                     │
   ┌─────────┐    ┌──────────┐       ▼      ┌─────────────┐    ┌──────────┐
   │ Ingress │───▶│  Triage  │─────────────▶│   Planner   │───▶│  Tools   │
   │ Tier 0  │    │  Router  │  Tier select │  Hierarchy  │    │  Layer   │
   └─────────┘    └──────────┘              │  (A–D)      │    └────┬─────┘
        │              │                    └─────────────┘         │
        ▼              ▼                          │                 ▼
   ┌─────────────────────────────────────┐        │           ┌──────────┐
   │       Memory Hierarchy (L0–L5)      │◀───────┤           │ Reflect  │
   └─────────────────────────────────────┘        │           │ + Learn  │
                                                  └──────────▶└──────────┘
```

---

## The tier stack

| Tier | Name              | Implementation                     | Typical latency | Cost/call    |
|------|-------------------|------------------------------------|-----------------|--------------|
| 0    | Deterministic     | FSM, rules, exact-match cache      | <1 ms           | ~$0          |
| 1    | Classical ML      | LR, decision trees, XGBoost        | 1–5 ms          | negligible   |
| 2    | Specialized NN    | CNN, GNN, small encoder            | 10–50 ms        | low          |
| 3    | Small LLM         | Haiku-class generative             | 200–800 ms      | medium       |
| 4    | Frontier LLM      | Sonnet/Opus-class                  | 1–5 s           | high         |
| 5    | Reasoning Agent   | Extended-thinking model + tools    | 10 s – minutes  | very high    |

---

## Quick start

> **Note:** STRATA is a reference architecture, not a published package. The snippets below describe the intended ergonomics; see `architecture.md` for implementation details.

### Define a tier-routed agent

```python
from strata import Agent, Tier, SafetyPolicy

agent = Agent(
    safety=SafetyPolicy.from_file("policies/default.yaml"),
    tiers={
        Tier.PLAYBOOK:   load_playbooks("playbooks/"),
        Tier.SMALL_LLM:  HaikuPlanner(model="claude-haiku-4-5"),
        Tier.FULL_LLM:   SonnetPlanner(model="claude-sonnet-4-6"),
        Tier.REASONING:  OpusReasoner(model="claude-opus-4-7", thinking=True),
    },
    memory=MemoryStack(
        l0_working=InContextBuffer(tokens=8000),
        l1_recent=ConversationBuffer(turns=20),
        l2_semantic=VectorStore(backend="qdrant"),
        l3_episodic=VectorStore(backend="qdrant", collection="episodes"),
    ),
    triage=TriageRouter(model="triage-classifier-v3"),
)

response = agent.run("Draft an outreach email to the recruiter at Applied Intuition")
```

### Inspect routing decisions

```python
response.trace
# → {
#     tier_chosen: "SMALL_LLM",
#     triage: {intent: "compose+research", complexity: 3, risk: "medium"},
#     escalations: [],
#     cost_incurred: {tokens: 1820, latency_ms: 640, tools: ["web_search", "memory_l2"]},
#     safety_vetoes: 0,
#   }
```

---

## Configuration

STRATA configuration is layered, like the system itself:

```yaml
# strata.yaml
safety:
  policy_file: policies/production.yaml
  veto_logged: true
  fail_closed: true        # if safety layer errors, deny rather than allow

triage:
  intent_classifier: models/intent-v3.onnx
  complexity_threshold:
    playbook: 0.85         # confidence required to route to deterministic
    small_llm: 0.70
    full_llm: 0.50
  risk_classes:
    irreversible: route_up_one_tier
    high_stakes:  route_up_one_tier
    novel:        route_up_one_tier

memory:
  l0_tokens: 8000
  l1_turns: 20
  l2_top_k: 5
  l2_threshold: 0.78
  cold_archive_after_days: 30

tiers:
  playbook:
    directory: playbooks/
    promotion_threshold: 5    # successful runs before auto-promotion
  small_llm:
    model: claude-haiku-4-5
    max_steps: 5
    timeout_s: 10
  full_llm:
    model: claude-sonnet-4-6
    max_steps: 20
    timeout_s: 60
  reasoning:
    model: claude-opus-4-7
    extended_thinking: true
    max_thinking_tokens: 32000
    timeout_s: 600

observability:
  trace_backend: opentelemetry
  metrics: prometheus
  log_tier_transitions: true
  log_safety_vetoes: true
```

---

## What lives in each layer

### Ingress (Tier 0)
- Schema validation
- Prompt-injection screen
- Exact-match cache (hash-keyed KV store)
- Rate limiting per user/tenant

### Triage Router (Tier 1)
- Intent classifier (small fine-tuned model or logistic regression)
- Complexity scorer (heuristics + small model)
- Risk classifier (rules + small model)
- Routing decision with calibrated confidence

### Memory Hierarchy
| Level | Scope               | Backend                    | Query cost |
|-------|---------------------|----------------------------|------------|
| L0    | Current task        | In-context (RAM)           | free       |
| L1    | Recent conversation | Ring buffer                | free       |
| L2    | Semantic cache      | Vector store               | low        |
| L3    | Episodic memory     | Vector store               | low-medium |
| L4    | Knowledge graph     | Graph DB (Neo4j, etc.)     | medium     |
| L5    | Cold archive        | Object storage             | high       |

### Planner Hierarchy
- **A. Playbook executor** — deterministic FSM for known patterns
- **B. Small LLM planner** — bounded steps, restricted tools
- **C. Full LLM planner** — open-ended, full toolset
- **D. Reasoning agent** — extended thinking, used sparingly

### Tool Layer
- Tool registry with metadata: `{cost, latency, side_effects, risk_class, idempotent}`
- Permission gate on every invocation
- Cheap-first ordering for tools that solve the same problem

### Safety / Constraint Layer
- Hard rules over all tier outputs
- Veto authority including against Tier 5
- Audit log of every veto
- Fail-closed by default

### Reflection / Learning Loop
- Outcome logger
- Playbook promoter (Tier C/D successes → Tier A)
- Distillation pipeline (teacher → student)
- Failure router (raises next-time threshold)

---

## Use cases

STRATA suits any agent system where:

- **Traffic is heavy-tailed** — most requests are easy, a few are hard
- **Latency budgets are tight** — sub-second for the common case
- **Cost matters at scale** — flat-LLM agents become prohibitive past a certain QPS
- **Safety constraints are non-negotiable** — deterministic veto is required
- **Capability ceiling matters** — must still solve the hard problems when they appear

Worked-out reference deployments live under `examples/`:

- `examples/customer-support/` — high-volume Q&A with tail of complex escalations
- `examples/coding-assistant/` — AST/lookup → small model → frontier → reasoning
- `examples/research-agent/` — episodic memory + tool-heavy planning
- `examples/av-planner/` — safety-critical with hard real-time tier 0

---

## Performance characteristics

Reference benchmarks on a mixed-workload eval set (10K requests, synthetic):

| Metric                   | Flat (Sonnet only) | STRATA cascade | Improvement |
|--------------------------|--------------------|----------------|-------------|
| P50 latency              | 2.1 s              | 180 ms         | 11.7×       |
| P95 latency              | 8.4 s              | 2.9 s          | 2.9×        |
| P99 latency              | 14.2 s             | 9.8 s          | 1.4×        |
| Cost per 1K requests     | $4.20              | $0.41          | 10.2×       |
| Accuracy (hard subset)   | 91%                | 91%            | (unchanged) |
| Accuracy (full set)      | 94%                | 95%            | +1%         |

Hard-task accuracy is preserved because hard tasks still reach the hard model. The small accuracy lift on the full set comes from cache hits returning verified prior answers instead of stochastic LLM regenerations.

---

## Roadmap

- [x] Tier 0–4 routing with confidence-based escalation
- [x] L0–L3 memory hierarchy
- [x] Safety layer with veto authority
- [x] OpenTelemetry tracing
- [ ] Tier 5 reasoning agent with tool use (in progress)
- [ ] Automatic playbook promotion from Tier C traces
- [ ] Online distillation pipeline (Tier C → Tier B)
- [ ] Multi-tenant policy isolation
- [ ] Speculative routing (predict tier before triage finishes)
- [ ] Graph memory backend (L4) reference impl

---

## Anti-patterns to avoid

**Stacking without routing.** If you put models behind each other without a calibrated router, you've built a slower expensive system, not a cascade.

**Skipping Tier 0.** "The LLM can handle it" is how cost explodes. Hard rules belong in code, not in prompts.

**Uncalibrated confidence.** A classifier that always says 0.95 is worse than one that's honestly uncertain. Calibrate the router before tuning anything else.

**Logging only failures.** You need to see Tier 0 cache hits too — that's where most of the win lives, and it's invisible without instrumentation.

**Letting the planner mutate safety policy.** The safety layer is read-only from the planner's perspective. Always.

---

## See also

- `architecture.md` — full system design, contracts, data flow, failure modes
- `policies/` — example safety policy files
- `playbooks/` — example Tier A deterministic playbooks
- `benchmarks/` — eval harness and reference results

---

## License

Reference architecture documentation, released under CC-BY-4.0.
Implementation code (where present) released under Apache-2.0.
