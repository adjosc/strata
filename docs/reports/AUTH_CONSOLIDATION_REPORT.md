# Auth Consolidation Report (Prompt 40)

**Date:** 2026-05-16

## Before

| Component | Role |
|-----------|------|
| `strata/api/auth.py` | Legacy FastAPI deps (`AuthContext`, `get_auth_context`) |
| `strata/auth/middleware.py` | RBAC middleware setting `request.state.principal` |
| Mixed usage | Dashboard routes used legacy deps; agent/jobs used `strata/auth` |

## After

| Component | Role |
|-----------|------|
| `strata/auth/deps.py` | `get_principal`, `require_editor`, `require_permission` |
| `strata/auth/middleware.py` | Single authentication path |
| `strata/api/auth.py` | **Deleted** |

## Dev mode

- `STRATA_API_DEV=true`: anonymous GET allowed (viewer role)
- API keys: `strata-read-key` / `strata-write-key` seeded in `ApiKeyStore` (`data/auth/api_keys.json`)

## Audit

- Route writes use `AuditLogger.log_principal()` → `data/auth/audit.jsonl`
- Plaintext keys never logged (hashed in store)

## Tests

- `tests/test_auth_consolidation.py` — legacy module absent, healthz public
