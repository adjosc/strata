# Cleanup Report (Phase B)

**Date:** 2026-05-16  
**Reference:** [REPO_AUDIT.md](REPO_AUDIT.md)

## Summary

| Group | Status | Files changed |
|-------|--------|---------------|
| 1. Cruft removal | Done | `.gitignore` |
| 2. Phase 1/2 reconciliation | Done | Deleted `strata/tiers/ml_classifier.py` |
| 3. Test suite cleanup | Done | `tests/conftest.py`, `tests/stubs/` |
| 4. Dependency hygiene | Documented | See TECH_DEBT |
| 5. Configuration | Documented | CONFIGURATION.md added |
| 6. Code hygiene | Done | `ruff check .` clean (49 auto-fixes) |
| 7. UI cleanup | Verified build | No dep changes |

## Changes made

### Cruft

- Expanded `.gitignore` (`.coverage`, runtime `data/*`, caches)
- Removed `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.coverage`, `__pycache__`

### Dead code

- **Deleted** `strata/tiers/ml_classifier.py` (superseded by `strata/training/triage/intent.py`, zero imports)

### Tests

- Expanded `tests/conftest.py` with `MockAnthropicClient` and shared dataclasses
- Added `tests/stubs/test_coverage_stubs.py` (3 skipped placeholders)
- **217 passed**, 3 skipped after cleanup

### Code hygiene

- Import sorting and unused import cleanup via `ruff --fix`
- Fixed `orchestrator_stream.py` import order
- CLI: avoid treating casual text as playbook path for `accept_playbook`

### New files

- `LICENSE` (MIT)
- `TECH_DEBT.md`
- `REPO_AUDIT.md`, `CLEANUP_REPORT.md`

## Deferred (see TECH_DEBT.md)

- Unify `strata/api/auth.py` with `strata/auth/`
- Full-package coverage configuration
- Refactor large modules
- Consolidate all test files to use shared `MockAnthropicClient` (fixture added; migration partial)

## Blocked / not executed

- Git commits (user rule: commit only when requested)
- Bulk dependency removal without per-package verification
- `roles.yaml` creation (no schema in repo yet)

## Test result after cleanup

```
217 passed, 3 skipped, 2 warnings
ruff: All checks passed
mypy strata/: pass
```
