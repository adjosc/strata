# Changelog

## [Unreleased]

### Added (Prompts 36–42)

- Strict mypy remediation (`docs/reports/TYPECHECK_REPORT.md`)
- Full-package coverage (`docs/reports/COVERAGE_AUDIT.md`)
- Streaming ContextVar fix (`docs/reports/STREAMING_STABILITY_REPORT.md`)
- Eval baseline + gate (`docs/reports/EVAL_BASELINE_REPORT.md`)
- Auth consolidation (`docs/reports/AUTH_CONSOLIDATION_REPORT.md`)
- UI `npm run typecheck`; `scripts/check_types.sh`, `scripts/check_coverage.sh`, `scripts/verify_quickstart.sh`

### Changed

- Dashboard routes use `strata/auth/deps.py` (`Principal` + RBAC)
- README status table and eval documentation updated
- Documentation layout: root `README.md`, `architecture.md`, `prompts.md`; other markdown under `docs/reports/` and `docs/logs/`

## [0.1.0] — Prior prompts 0–35

Initial STRATA platform: tiered orchestrator, memory, safety, eval, monitoring, API/UI, streaming, resilience, auth, jobs.
