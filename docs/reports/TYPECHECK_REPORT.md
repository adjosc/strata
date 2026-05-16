# Typecheck Report (Prompt 36)

**Date:** 2026-05-16

## Before

| Metric | Value |
|--------|-------|
| `mypy strata/` errors | 63 in 19 files |
| Primary categories | `type-arg` (bare `dict`), `no-any-return`, `no-untyped-def`, assignment in streaming |

## After

| Metric | Value |
|--------|-------|
| `mypy strata/` errors | **0** (150 files) |
| Targeted ignores added | sklearn/matplotlib overrides only (pre-existing) |

## Changes

- Added `strata/api/types.py` (`JsonDict`)
- Typed all FastAPI route returns and job/webhook dependencies
- Added `strata/auth/deps.py`; removed `strata/api/auth.py`
- Fixed `strata/auth/middleware.py` `Callable` typing
- Fixed `strata/resilience/retry.py` float return
- Refactored `strata/orchestrator_stream.py` planner union types
- Typed `strata/api/routes/agent.py` SSE generator

## Verification

```bash
mypy strata/
ruff check .
pytest -q
```

All pass.

## CI command

```bash
scripts/check_types.sh
```
