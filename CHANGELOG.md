# Changelog

All notable changes to STRATA are documented here.

## [Unreleased]

### Changed

- Repository cleanup (Prompt 35): removed orphan `ml_classifier.py`, expanded `.gitignore`, shared test fixtures
- Documentation rewrite: README, OPERATIONS, CONFIGURATION
- CLI: positional args no longer mistaken for playbook paths

## [0.1.0] — Production hardening (Prompts 31–34)

### Added

- Streaming responses via `handle_stream()`, SSE (`/api/agent/stream`), WebSocket (`/api/agent/ws`)
- Resilience: circuit breakers, retries, fallbacks, timeouts, bulkheads (`strata/resilience/`)
- Full RBAC, API keys, JWT stub, audit logging (`strata/auth/`)
- Job queue, cron scheduler, webhooks, config hot-reload (`strata/jobs/`)
- `/degradedz` health endpoint

## [0.1.0] — Operator UI (Prompts 28–30)

### Added

- FastAPI dashboard API (`strata/api/`)
- Next.js monitoring UI (`ui/`): traces, metrics, live, cost, drift, eval, shadow
- Admin panel: policies, playbooks, models, config, tenants, audit, jobs, webhooks

## [0.1.0] — Monitoring & training (Prompts 19–27)

### Added

- Eval harness with golden datasets (`strata/eval/`)
- ML triage training, calibration, distillation, active learning
- Drift detection, quality regression, shadow mode, cost/SLO tracking
- Orchestrator integration for budgets and trace store

## [0.1.0] — Core platform (Prompts 0–18)

### Added

- Contracts, safety engine, tools, playbooks
- Memory hierarchy (L0–L3), ingress, triage
- Tier B/C/D LLM planners, orchestrator
- Reflection, multi-tenant hooks, observability
- Qdrant L2 backend option, episodic memory
