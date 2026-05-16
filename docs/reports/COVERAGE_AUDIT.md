# Coverage Audit (Prompt 37)

**Date:** 2026-05-16

## Before

| Setting | Value |
|---------|-------|
| `source` | `strata.contracts` only |
| Reported coverage | 100% (misleading) |
| `fail_under` | 100 |

## After

| Setting | Value |
|---------|-------|
| `source` | full `strata` package |
| `omit` | `strata/training/*`, `strata/monitoring/cost_slo/api.py` |
| `branch` | enabled |
| Measured coverage | **~76%** |
| `fail_under` | **45** (ratchet target: 60 → 70 over next sprints) |

## Modules below 60% (sample)

| Module | Coverage |
|--------|----------|
| `strata/tiers/triage_factory.py` | ~34% |
| `strata/tiers/base.py` | 0% (protocol stub) |
| Various monitoring submodules | variable |

## Tests added

- `tests/test_metrics_server.py`
- `tests/test_config_loading.py`
- `tests/test_trace_context.py`
- `tests/test_eval_gate.py`
- `tests/test_auth_consolidation.py`
- Replaced skipped stubs in `tests/stubs/`

## Commands

```bash
pytest --cov=strata --cov-report=term-missing
pytest --cov=strata --cov-report=html
scripts/check_coverage.sh
```
