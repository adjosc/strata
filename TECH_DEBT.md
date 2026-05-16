# Technical Debt Backlog

Items deferred during Prompt 35 cleanup (not auto-refactored).

## Architecture

| Item | Location | Notes |
|------|----------|-------|
| Unify API auth | `strata/api/auth.py` vs `strata/auth/` | Routes use legacy stub; middleware uses RBAC |
| Deprecate aiohttp cost API | `strata/monitoring/cost_slo/api.py` | Superseded by FastAPI routes |
| `Agent` facade class | `strata/__init__.py` | README historically referenced; use `build_orchestrator()` |

## Refactoring (functions/modules > limits)

| Module | Lines | Action |
|--------|------:|--------|
| `orchestrator_stream.py` | ~340 | Consider splitting emit helpers |
| `llm_planner_base.py` | ~330 | Extract tool loop |
| `drift/detectors.py` | ~260 | Split per detector |

## Testing

| Item | Priority |
|------|----------|
| Expand `pyproject.toml` coverage to full `strata/` package | High |
| Replace stub tests in `tests/stubs/` with real tests | Medium |
| Stabilize flaky `test_ingress.py` | Medium |

## Configuration

| Item | Notes |
|------|-------|
| First-class Pydantic fields for `resilience`, `auth`, `jobs` | Currently in `extra` dict |
| Add `roles.yaml` example | Referenced in docs |
