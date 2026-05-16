# STRATA Monitoring Runbook

## Drift alerts

**Symptoms:** `strata_drift_psi` elevated; drift CLI exits non-zero.

**Response:**
1. Run `python -m strata.monitoring.drift check --window 1h --prometheus`
2. Identify detector (`input`, `output`, `embedding`, `router`) from report JSON
3. Compare against baseline: `data/monitoring/baselines/`
4. If router drift only → triage model or traffic mix changed; retrain triage (Prompt 20)
5. If embedding drift → refresh L2/Qdrant corpus or investigate new topic clusters

## Quality regression alerts

**Symptoms:** Continuous eval regression; Slack/PagerDuty alert from `QualityRegressionDetector`.

**Response:**
1. Inspect latest report in `data/monitoring/quality_eval/`
2. Run golden eval: `python -m strata.eval run --dataset eval-data/golden/`
3. For `accuracy_drop` after deploy → enable shadow mode, consider canary rollback
4. For `feedback_drop` → review `data/monitoring/feedback.jsonl` by tier/intent
5. Critical + canary deploy → auto-rollback via distillation deployer

## Shadow divergence

**Symptoms:** High `divergent_count` in shadow report.

**Response:**
1. `python -m strata.monitoring.shadow report`
2. Replay window: `python -m strata.monitoring.shadow replay --window 7d --candidate v3`
3. Do not promote candidate until mean similarity ≥ threshold (default 0.85)

## Budget / SLO violations

**Symptoms:** `Budget exceeded` responses; SLO burn rate alerts.

**Response:**
1. Check `data/monitoring/budgets/audit.jsonl`
2. Dashboard: `/api/cost/current`, `/api/slo/status` (cost_slo API on port 9091)
3. Soft limit → investigate heavy users/tenants; hard limit → expected block
4. Forecast breach → `GET /api/cost/forecast` before month end
