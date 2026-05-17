# STRATA Operations Guide

For operators running STRATA in staging or production.

---

## 1. Deployment

### Minimum topology

- Single process: CLI or embedded `build_orchestrator()`
- Optional: `uvicorn strata.api.server:app` for dashboard
- Optional: `ui/` static/Node server proxied to API
- Disk: trace store, audit logs, model registry under `data/`, `models/`

### Production topology

- **API**: Multiple uvicorn workers behind a load balancer
- **Workers**: `JobWorker` + scheduler for drift/eval/distillation jobs
- **Storage**: Persistent volumes for `data/traces/`, `data/auth/`, `data/monitoring/`
- **Secrets**: `ANTHROPIC_API_KEY`, API keys via `strata/auth` key store (not env defaults)

### Health endpoints

| Endpoint | Purpose |
|----------|---------|
| `GET /healthz` | Liveness |
| `GET /readyz` | Readiness (trace store parent, config) |
| `GET /degradedz` | Circuit breaker + bulkhead status |

### Secrets

- Never commit `strata-write-key` or generated `sk_live_*` keys
- Rotate via `ApiKeyStore.rotate()` or admin tooling

---

## 2. Monitoring

### Key metrics

- `strata_request_count` — by tier, intent, outcome (`strata/observability.py`)
- Trace store: `data/traces/requests.jsonl`
- SLO samples: `data/monitoring/slo_samples.jsonl`
- Budget state: `data/monitoring/budgets/`

### Alerts

See [monitoring-runbook.md](../logs/monitoring-runbook.md):

- Drift (PSI thresholds)
- Quality regression (eval + feedback)
- Shadow divergence
- Budget / SLO burn rate

### Dashboards

- UI: http://localhost:3000 (dev) — home, traces, cost, drift
- API: `/api/metrics/summary`, `/api/slo/status`, `/api/drift/current`

---

## 3. Common operational tasks

### Deploy a new triage model

1. Train: `python -m strata.training.triage train`
2. Verify metrics in `models/triage/index.json`
3. Promote via API: `POST /api/models/{name}/{version}/promote` (write key)
4. Set `triage.classifier_backend: ml` or `hybrid` in `config/yaml/strata.yaml`
5. Run eval: `python -m strata.eval run`

### Update a safety policy

1. Admin UI → Policies → edit YAML draft
2. Approve → deploy (writes `config/yaml/policies/{name}.yaml`)
3. Reload not required; engine reads on next request

### Promote a playbook

1. Review candidates in `config/yaml/playbooks/candidates/` or admin UI
2. `python -m strata.cli config/yaml/playbooks/candidates/foo.yaml` (path with `.yaml`)
3. Or API draft/approve flow

### Rotate API keys

1. `ApiKeyStore.generate()` / admin process
2. Distribute new key; revoke old via `revoke(key_id)`
3. Check `data/auth/audit.jsonl`

### Investigate a failed request

1. Find `trace_id` in logs or `/api/traces`
2. Open trace detail — tier tree, spans, safety flags
3. Check `tier_used`, `outcome`, `escalation_reason` in metadata

### Investigate cost spike

1. `/api/cost/summary` and `/api/cost/budgets`
2. Top traces by `cost_dollars` in trace store
3. Review tier distribution shift (drift dashboard)

---

## 4. Incident response

| Severity | Examples | Action |
|----------|----------|--------|
| SEV1 | Safety veto bypass, data leak | Stop traffic, rollback policy/model |
| SEV2 | SLO breach, budget hard stop | Enable degraded mode, raise limits temporarily |
| SEV3 | Drift alert | Run drift check, schedule retrain |

### Rollback

- **Model**: promote previous version in registry
- **Policy/playbook**: restore YAML from git
- **Config**: revert `config/yaml/strata.yaml`, `POST /api/admin/config/reload`

---

## 5. Capacity planning

See [architecture.md](../../architecture.md) section 15. Scale bulkheads (`resilience.bulkheads`) and worker concurrency (`jobs.workers`) with measured queue depth from `/api/jobs`.

---

## 6. Training pipeline (CI and Colab)

### Local / CI smoke

```bash
bash scripts/sh/train_all.sh
```

GitHub Actions workflow `training-smoke.yml` runs intent training and verifies `models/triage/index.json` on every PR.

### Colab

See [COLAB_TRAINING.md](COLAB_TRAINING.md). Artifact manifest: `tests/fixtures/colab_artifact_manifest.json`.

### API-triggered training

`POST /api/training/triage` (editor+) enqueues `training.triage` on the in-process `JobWorker` (started with the API lifespan). Poll `GET /api/training/jobs/{job_id}`.

After training, set `triage.classifier_backend: ml` and reload config.
