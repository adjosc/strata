# STRATA

**Stratified Tiered Reasoning Agent Architecture** — route each request to the cheapest tier that can handle it, escalate only when needed, and keep a deterministic safety floor under every path.

> *"The fastest computation is the one you don't perform."*

---

## Status

| | |
|---|---|
| **Version** | 0.1.0 (`pyproject.toml`) |
| **Python** | 3.11+ |
| **Tests** | 239 passed (see `pytest`) |
| **Lint** | `ruff check .` clean |
| **Types** | `mypy strata/` strict (150 files) |
| **Coverage** | ~76% package (`fail_under=45`) |
| **License** | MIT ([LICENSE](LICENSE)) |

Hardening reports: [docs/reports/](docs/reports/) ([release readiness](docs/reports/RELEASE_READINESS_REPORT.md)).

---

## Overview

STRATA is a reference implementation of a **tiered agent stack**: ingress and cache (Tier 0), triage routing (Tier 1), playbooks and small LLMs (Tiers A–B), full and reasoning LLMs (Tiers C–D), plus memory, safety, tools, monitoring, and operator APIs.

Use STRATA when you want explicit control over cost/latency tradeoffs, observable tier transitions, and production-oriented hooks (budgets, SLOs, drift, eval). It is a **framework codebase**, not a hosted SaaS — you run it in your own environment.

Do **not** expect a single `Agent.chat()` facade yet; the supported entrypoints are the **CLI**, **`build_orchestrator()`**, and the **FastAPI dashboard**.

---

## Architecture

```mermaid
flowchart TB
  IN[Ingress Tier 0] --> TR[Triage Tier 1]
  TR --> A[Playbook Tier A]
  TR --> B[Small LLM Tier B]
  TR --> C[Full LLM Tier C]
  TR --> D[Reasoning Tier D]
  A --> MEM[Memory L0-L3]
  B --> MEM
  C --> MEM
  D --> MEM
  SAFETY[Safety Engine] -.-> A & B & C & D
```

Deep design: [architecture.md](architecture.md)

---

## Key features (implemented)

| Feature | Module |
|---------|--------|
| Tiered orchestrator + escalation | `strata/orchestrator.py`, `strata/orchestrator_stream.py` |
| Heuristic / ML / hybrid triage | `strata/tiers/triage_factory.py`, `strata/training/triage/` |
| Playbooks (YAML FSM) | `strata/tiers/tier_a_playbook.py`, `config/yaml/playbooks/` |
| LLM planners (B/C/D) | `strata/tiers/tier_b_small.py`, `tier_c_full.py`, `tier_d_reasoning.py` |
| Memory hierarchy | `strata/memory/` |
| Safety policies | `strata/safety/` |
| Tool registry + permission gate | `strata/tools/` |
| Reflection + router feedback | `strata/reflection.py` |
| Eval harness | `strata/eval/` |
| Monitoring (drift, quality, shadow, cost/SLO) | `strata/monitoring/` |
| Dashboard API + UI | `strata/api/`, `ui/` |
| Streaming (SSE/WS) + cancellation | `strata/streaming/`, `/api/agent/*` |
| Resilience (breakers, retry, bulkhead) | `strata/resilience/` |
| Auth (RBAC) + audit | `strata/auth/` |
| Jobs, scheduler, webhooks | `strata/jobs/` |

---

## Performance characteristics

Traffic distribution and latency numbers in early README drafts were **aspirational**. This repo does not ship a committed production baseline in docs.

- Run the eval harness: `python -m strata.eval run --dataset eval-data/golden/`
- Inspect traces: `data/traces/requests.jsonl` (gitignored) after requests
- Tier used is logged per request in the trace store

Mark any future benchmarks as *measured* only after you run eval locally.

---

## Installation

### Prerequisites

- Python 3.11+
- Optional: Node 18+ for `ui/`
- Optional: Anthropic API key for real LLM tiers (not required with `--mock-llm`)

### Install

```bash
git clone <your-repo-url> strata
cd strata
pip install -e ".[dev,api]"
```

Optional groups:

| Group | Purpose |
|-------|---------|
| `dev` | pytest, mypy, ruff, ML training, eval |
| `api` | FastAPI, uvicorn |

---

## Quick start

```bash
# 1. Install (see above)

# 2. Run CLI with mock LLM (no API key)
printf 'Hello!\n' | python -m strata.cli --mock-llm

# Expected: playbook-tier greeting, e.g. "Hello! How can I help you today?"

# 3. Optional: start dashboard API
uvicorn strata.api.server:app --reload --port 8000
# Open http://localhost:8000/docs

# 4. Optional: start UI (separate terminal)
cd ui && npm install && npm run dev
# Open http://localhost:3000
```

---

## Usage examples

### Programmatic API

```python
import asyncio
from strata.contracts import AgentRequest
from strata.factory import build_orchestrator
from strata.cli import MockLLMClient

async def main() -> None:
    orch = build_orchestrator(client=MockLLMClient())
    response = await orch.handle(AgentRequest(content="Hello!"))
    print(response.content)
    print(response.trace.tier_used)

asyncio.run(main())
```

### Streaming

```python
from strata.contracts import AgentRequest
from strata.factory import build_orchestrator
from strata.streaming.events import StreamEventType

async def stream():
    orch = build_orchestrator()
    async for event in orch.handle_stream(AgentRequest(content="Hello!")):
        if event.type == StreamEventType.RESPONSE_COMPLETED:
            print(event.data["response"]["content"])
```

### CLI

```bash
python -m strata.cli --mock-llm --trace    # interactive + JSON trace
python -m strata.cli --config config/yaml/strata.yaml  # custom config
```

### User dashboard (chat)

With API + UI running, open `http://localhost:3000/app` for a streaming chat interface. Operator metrics remain at `/` and `/performance`.

### Training (local or Colab)

```bash
bash scripts/sh/train_all.sh
# or: python -m strata.training.triage.train all
```

Colab: see [docs/reports/COLAB_TRAINING.md](docs/reports/COLAB_TRAINING.md) and `notebooks/colab_train_triage.ipynb`.

### REST API

```bash
curl -s http://localhost:8000/healthz
curl -s "http://localhost:8000/api/traces?page=1&page_size=10"
curl -N -X POST http://localhost:8000/api/agent/stream \
  -H "Content-Type: application/json" \
  -H "X-API-Key: strata-read-key" \
  -d '{"content":"Hello!"}'
```

### Eval

```bash
python -m strata.eval run --dataset eval-data/golden/
python -m strata.eval gate --dataset eval-data/golden/ --baseline eval-data/baselines/baseline-golden-dev.json
python -m strata.eval compare report-a.json report-b.json
python -m strata.eval baseline set path/to/report.json
```

See [docs/reports/EVAL_BASELINE_REPORT.md](docs/reports/EVAL_BASELINE_REPORT.md) for metrics and baseline update policy.

---

## Configuration

Primary file: `config/yaml/strata.yaml`. Full reference: [docs/reports/CONFIGURATION.md](docs/reports/CONFIGURATION.md).

Environment variables:

| Variable | Purpose |
|----------|---------|
| `ANTHROPIC_API_KEY` | Real LLM tiers |
| `STRATA_API_DEV` | `true` = allow anonymous GET on API |
| `STRATA_API_KEY_READ` / `STRATA_API_KEY_WRITE` | Dashboard auth |

---

## Project structure

```
README.md         # This file
architecture.md   # System design
prompts.md        # Agent implementation prompts
strata/           # Python package
tests/            # pytest suite
ui/               # Next.js operator console (TypeScript)
eval-data/        # Golden eval datasets
config/
  yaml/           # strata.yaml, policies/, playbooks/
  json/           # Static config (e.g. tenants.json)
scripts/
  sh/             # check_types, check_coverage, verify_quickstart
  ps1/            # Windows quickstart helper
  *.py            # Training and eval utilities
logs/             # Application log output (*.log gitignored)
docs/
  reports/        # Audits, operations, configuration reference
  logs/           # CHANGELOG, runbooks
data/             # Runtime state (auth, monitoring, traces)
```

### Documentation

| Location | Contents |
|----------|----------|
| [docs/reports/](docs/reports/) | REPO_AUDIT, OPERATIONS, CONFIGURATION, TECH_DEBT, release/hardening reports |
| [docs/logs/](docs/logs/) | [CHANGELOG](docs/logs/CHANGELOG.md), [monitoring runbook](docs/logs/monitoring-runbook.md) |

---

## Operations

See [docs/reports/OPERATIONS.md](docs/reports/OPERATIONS.md) for deployment, monitoring, incident response, and common tasks.

Monitoring runbook: [docs/logs/monitoring-runbook.md](docs/logs/monitoring-runbook.md)

---

## Development

```bash
pytest                                    # full suite
pytest --cov=strata --cov-report=term-missing
pytest tests/chaos/                       # chaos / resilience
ruff check .
mypy strata/                              # or: scripts/sh/check_types.sh
cd ui && npm run typecheck && npm run build
```

### Quickstart verification (optional)

```bash
bash scripts/sh/verify_quickstart.sh
```

On Windows without bash:

```powershell
.\scripts\ps1\verify_quickstart.ps1
# or: "Hello!" | python -m strata.cli --mock-llm
```

Pre-commit hooks are not configured; run the above manually or in CI.

---

## Roadmap

| Item | Status |
|------|--------|
| Tiers 0–D + orchestrator | Released |
| Eval + ML triage + distillation | Beta |
| Monitoring + dashboard UI | Beta |
| Streaming + resilience + auth + jobs | Beta |
| `Agent` facade / published PyPI package | Planned |
| Multi-region, federated learning | Considering |

---

## Contributing

See [docs/reports/TECH_DEBT.md](docs/reports/TECH_DEBT.md) for known gaps. Open issues/PRs welcome.

---

## License

MIT — see [LICENSE](LICENSE).

---

## Acknowledgments

- Anthropic Claude models used in tier planners
- scikit-learn, sentence-transformers for ML triage
- FastAPI, Next.js for operator surfaces
