# Technical Debt

**Updated:** 2026-05-16 (after Prompts 36–42)

## Completed (36–42)

- Strict `mypy strata/` (was 63 errors)
- Full-package coverage (~76%, fail_under 45)
- Streaming ContextVar lifecycle fix
- Eval baseline + `strata.eval gate`
- Legacy `strata/api/auth.py` removed; central `strata/auth/deps.py`
- UI `npm run typecheck`

## Remaining

| Item | Priority | Notes |
|------|----------|-------|
| Coverage ratchet | Medium | Raise `fail_under` to 60% as tests accrue |
| Test mock deduplication | Low | `MockAnthropicClient` still duplicated in some test files |
| `strata/tiers/base.py` coverage | Low | Abstract/protocol module |
| `strata/training/*` omitted from coverage | Low | Re-include when training CI is stable |
| Quickstart CI script | Low | Run `scripts/verify_quickstart.sh` on Linux |
| Multi-region / PyPI publish | Future | Phase 3 roadmap |

## Intentionally omitted from coverage

- `strata/training/*` — heavy ML deps, long runs
- `strata/monitoring/cost_slo/api.py` — optional FastAPI sub-app
