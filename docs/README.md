# Documentation index

Canonical docs at the **repository root**:

| File | Purpose |
|------|---------|
| [README.md](../README.md) | Project overview, quickstart, development |
| [architecture.md](../architecture.md) | System design reference |
| [prompts.md](../prompts.md) | Cursor / agent implementation prompts (0–42+) |

## [reports/](reports/)

Audit, operations, configuration reference, and hardening reports:

| Report | Description |
|--------|-------------|
| [REPO_AUDIT.md](reports/REPO_AUDIT.md) | Phase A cleanup audit |
| [CLEANUP_REPORT.md](reports/CLEANUP_REPORT.md) | Phase B cleanup execution |
| [FINAL_REPORT.md](reports/FINAL_REPORT.md) | Phase D verification |
| [CONFIGURATION.md](reports/CONFIGURATION.md) | `strata.yaml` reference |
| [OPERATIONS.md](reports/OPERATIONS.md) | Deployment and runbooks |
| [TECH_DEBT.md](reports/TECH_DEBT.md) | Known gaps and deferred work |
| [TYPECHECK_REPORT.md](reports/TYPECHECK_REPORT.md) | Prompt 36 mypy remediation |
| [COVERAGE_AUDIT.md](reports/COVERAGE_AUDIT.md) | Prompt 37 coverage |
| [STREAMING_STABILITY_REPORT.md](reports/STREAMING_STABILITY_REPORT.md) | Prompt 38 streaming |
| [EVAL_BASELINE_REPORT.md](reports/EVAL_BASELINE_REPORT.md) | Prompt 39 eval baselines |
| [AUTH_CONSOLIDATION_REPORT.md](reports/AUTH_CONSOLIDATION_REPORT.md) | Prompt 40 auth |
| [RELEASE_READINESS_REPORT.md](reports/RELEASE_READINESS_REPORT.md) | Prompt 42 release gate |

## [logs/](logs/)

Changelog and operational notes:

| File | Description |
|------|-------------|
| [CHANGELOG.md](logs/CHANGELOG.md) | Version history |
| [monitoring-runbook.md](logs/monitoring-runbook.md) | Monitoring playbook |

Generated verification output (e.g. `QUICKSTART_VERIFICATION_REPORT.md`) should be written under `docs/logs/` when scripts create it.
