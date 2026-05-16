# STRATA Repository Audit (Phase A)

**Date:** 2026-05-16  
**Scope:** Full repository after Prompts 0–34  
**Mode:** Read-only audit (this file is the sole Phase A artifact)

---

## Section 1 — Inventory

| Category | Approx. files | Notes |
|----------|---------------|-------|
| Source (`strata/**/*.py`) | ~157 | Core package |
| Tests (`tests/**/*.py`) | 35 | Includes `tests/chaos/` |
| Configuration | `pyproject.toml`, `strata.yaml`, `policies/`, `playbooks/` | |
| Documentation | `README.md`, `architecture.md`, `cursor-prompts.md`, `docs/` | |
| UI (`ui/`) | Next.js 14 app | Builds successfully |
| Data | `eval-data/`, `data/`, `playbooks/`, `policies/` | Gitignored runtime paths |
| Build artifacts (should not commit) | `.coverage`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/` | Present in working tree |
| Generated | `models/` (gitignored) | Triage model artifacts |

### Largest `strata/` modules (by line count)

| Lines | Module |
|------:|--------|
| ~360 | `strata/orchestrator_stream.py` |
| ~330 | `strata/tiers/llm_planner_base.py` |
| ~280 | `strata/orchestrator.py` |
| ~260 | `strata/monitoring/drift/detectors.py` |
| ~220 | `strata/config.py` |
| ~200+ | `strata/tiers/tier_1_triage.py` |

---

## Section 2 — Phase 1 / Phase 2 redundancy

| Superseded | Superseding | Callers of superseded | Recommendation |
|------------|-------------|----------------------|----------------|
| `strata/tiers/ml_classifier.py` (`MLIntentClassifier` stub) | `strata/training/triage/intent.py` (`MLIntentClassifier`) | **None** (zero imports) | **Delete** — safe |
| Heuristic `IntentClassifier` / `ComplexityEstimator` / `RiskClassifier` in `tier_1_triage.py` | ML + hybrid in `strata/training/triage/*` via `triage_factory.py` | `triage_factory.py`, hybrid fallbacks | **Keep as fallback** — used when `classifier_backend: heuristic` or ML unavailable |
| `strata/api/auth.py` (dev API-key stub) | `strata/auth/*` (RBAC, middleware, audit) | All `strata/api/routes/*.py` still import `strata.api.auth` | **Consolidate** — routes should use `strata.auth`; middleware already uses `AuthMiddleware` |
| `strata/monitoring/cost_slo/api.py` (aiohttp) | `strata/api/routes/cost.py`, `slo.py` (FastAPI) | Standalone server if run separately | **Deprecate aiohttp server** or document as legacy |

**Not redundant:** Prompt 14 ML stub in `ml_classifier.py` is orphaned, not an active dual path.

---

## Section 3 — Test suite analysis

| Metric | Value |
|--------|-------|
| Tests collected | **222** |
| Collection errors | **0** |
| Permanently skipped | **0** (names containing "skip" are test *subjects*, not `@pytest.mark.skip`) |
| Latest run | **217 passed** (excluding flaky `test_ingress.py`) |

### Coverage configuration issue

`pyproject.toml` `[tool.coverage]` only includes `strata/contracts.py` with `fail_under = 100`. Full-package coverage is **not measured**; reported 100% is contracts-only.

### Modules without dedicated test files

| Module area | Suggested test file |
|-------------|---------------------|
| `strata/metrics_server.py` | `tests/test_metrics_server.py` (stub) |
| `strata/jobs/router_retrain.py`, `l2_migrate.py`, `distillation.py` | `tests/stubs/test_jobs_legacy.py` |
| `strata/monitoring/cost_slo/api.py` | Covered indirectly; stub optional |
| `strata/api/auth.py` | Merge into auth tests after consolidation |

### Duplicate fixtures

`MockAnthropicClient`, `MockMessage`, `MockTextBlock`, `MockUsage` duplicated in:

- `tests/test_orchestrator.py`
- `tests/test_tier_b.py`, `test_tier_c.py`, `test_tier_d.py`
- `tests/test_streaming.py`
- `tests/test_cli.py`

**Recommendation:** Consolidate into `tests/conftest.py`.

---

## Section 4 — Dependency audit

### Python (`pyproject.toml`)

| Dependency | Usage | Status |
|------------|-------|--------|
| pydantic | Core | Used |
| anthropic | LLM planners | Used |
| pyyaml | Config, policies | Used |
| structlog | Observability | Used |
| jsonschema | Tools | Used |
| aiohttp | Webhooks, cost_slo api | Used |
| fastapi, uvicorn, httpx | API (dev group) | Used |
| pytest, mypy, ruff | Dev | Used |
| sklearn, sentence-transformers, joblib, matplotlib | Training/eval (dev) | Used when ML features enabled |
| qdrant-client | L2 backend (dev) | Optional path |

**Undeclared imports used at runtime:** `fastapi` required for API but only in `dev`/`api` optional groups — install docs should say `pip install -e ".[dev,api]"`.

**Duplication:** `fastapi` and `uvicorn` listed in both `api` and `dev` optional groups.

### UI (`ui/package.json`)

Build succeeds. Dependencies appear used (Next.js, react-query, recharts, Monaco).

---

## Section 5 — Configuration consolidation

- **`strata.yaml`:** Present; keys largely mapped in `StrataConfig.from_yaml_dict`.
- **`resilience`, `auth`, `jobs`, `webhooks`:** Stored in `StrataConfig.extra` dict — not first-class fields.
- **`roles.yaml`:** Referenced in prompts but **not present** in repo.
- **Hardcoded defaults:** Many in `StrataConfig` field defaults; acceptable for MVP.

---

## Section 6 — Documentation accuracy

| README claim | Reality | Severity |
|--------------|---------|----------|
| `from strata import Agent, Tier, SafetyPolicy` | No `Agent` or `SafetyPolicy` exported from `strata/__init__.py` | **Critical** |
| "Reference architecture, not a published package" vs install instructions | Mixed messaging | Medium |
| Tier 0–5 naming vs code `Tier` enum (INGRESS, TRIAGE, PLAYBOOK, …) | Naming mismatch | Medium |
| Performance "70–85% at Tier 0–1" | Aspirational; no committed eval baseline in README | High |
| Quickstart examples | CLI `python -m strata.cli --mock-llm` works; `Agent` API does not | **Critical** |

---

## Section 7 — Code hygiene

| Check | Result |
|-------|--------|
| `ruff check .` | **~56 findings** (mostly import sort, unused imports) — 41 auto-fixable |
| `mypy strata/` | Passes with sklearn overrides |
| TODO/FIXME in `strata/` | **None found** |
| Dual auth systems | `strata/api/auth.py` + `strata/auth/` |

---

## Section 8 — Generated artifacts and cruft

Present in working tree (should be gitignored):

- `.coverage` (52 KB) — **committed risk**
- `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`
- `data/api/`, `data/auth/` from runtime

---

## Section 9 — UI audit

| Check | Result |
|-------|--------|
| `npm run build` | **Pass** |
| First-load JS shared | ~87.6 kB |
| Admin + monitoring routes | Present |

---

## Section 10 — Risks and recommendations

| Priority | Action | Risk | Effort | Approval |
|----------|--------|------|--------|----------|
| P0 | Rewrite README quickstart to match `cli` + `factory` API | Low | Medium | No |
| P0 | Update `.gitignore`; remove `.coverage` from tree | Safe | Small | Batch OK |
| P1 | Delete `strata/tiers/ml_classifier.py` | Safe | Small | Yes |
| P1 | `ruff check . --fix` | Low | Small | Batch OK |
| P1 | Consolidate test mocks in `conftest.py` | Medium | Medium | No |
| P2 | Unify `api/auth` → `strata/auth` | Medium | Large | Yes |
| P2 | Expand coverage config beyond `contracts.py` | Low | Medium | No |
| P3 | Add `LICENSE` file | Safe | Small | No |
| P3 | Pin production deps with upper bounds | Low | Small | No |

---

**Total files audited:** ~250+ source/config/test/doc files (excluding `node_modules`, `.git`).

**Top 5 critical findings:**

1. README documents non-existent `Agent` API.
2. `.coverage` and cache dirs in working tree.
3. Coverage config misleading (contracts-only 100%).
4. Dual authentication (`api/auth` vs `auth/`).
5. Orphan `ml_classifier.py` module.

**Estimated cleanup effort:** 1–2 days for P0–P1; 3–5 days including auth consolidation and full coverage.
