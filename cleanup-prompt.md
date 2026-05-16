# Prompt 35 — Repository cleanup and comprehensive documentation refresh

A maintenance prompt to run after Prompts 0–34 are implemented. Cleans up technical debt accumulated across 35 build prompts and produces a definitive README that reflects the actual state of the system.

This is a **four-phase prompt with confirmation gates**. Do not let Cursor run through all four phases autonomously — each phase must complete and be reviewed before the next begins. Destructive operations (file deletion, dependency removal) require explicit human approval.

---

## How to run this prompt

1. Start a fresh Cursor chat with the full repository indexed.
2. Paste **Phase A** below. Wait for completion. Review the audit report.
3. Paste **Phase B**. Approve specific deletions individually. Do not approve in bulk.
4. Paste **Phase C**. Review the new README before accepting.
5. Paste **Phase D**. Verify all gates pass.

Each phase is designed to fit in a single Cursor session. If a phase exceeds context, split at the natural section boundaries within it.

---

## Phase A — Repository audit (read-only, no changes)

```
You are performing a read-only audit of the STRATA repository. Do not modify
any files in this phase. Your output is a single report file:
REPO_AUDIT.md at the repo root.

Read README.md, architecture.md, and the complete cursor-prompts-complete.md
to understand what was supposed to be built across all 35 prompts (0-34).
Then walk the entire repository and produce an audit covering:

SECTION 1 — Inventory

List every directory under the repo root with file counts and aggregate sizes.
For the strata/ package, list every module with line count and last-modified date.
Categorize files into:
  - Source code (strata/**/*.py)
  - Tests (tests/**/*.py)
  - Configuration (*.yaml, *.toml, pyproject.toml, strata.yaml)
  - Documentation (*.md)
  - UI (ui/**/*)
  - Data (eval-data/, playbooks/, policies/)
  - Build artifacts (dist/, build/, __pycache__/, .pytest_cache/)
  - Generated (models/, logs/, .venv/)

SECTION 2 — Phase 1 / Phase 2 redundancy

Identify code from Phase 1 prompts that was superseded by Phase 2 prompts.
Known cases:
  - Prompt 14 (heuristic ML triage) vs Prompt 20 (full ML triage with calibration)
  - Prompt 15 (lite distillation) vs Prompt 22 (full distillation pipeline)
  - Any heuristic IntentClassifier/ComplexityEstimator/RiskClassifier from
    Prompt 5 that still exists alongside Prompt 20's ML versions

For each redundancy:
  - List the superseded file(s)
  - List the superseding file(s)
  - Identify any callers of the superseded code (search for imports)
  - Recommend: delete, deprecate-with-warning, or keep-as-fallback
  - Estimate migration effort if anything still imports the old code

SECTION 3 — Test suite analysis

For tests/:
  - Total test count, breakdown by module
  - Identify duplicate test fixtures across files
  - Identify test files that test code that no longer exists
  - Identify modules in strata/ that have no corresponding test file
  - Run `pytest --collect-only` and report any collection errors
  - Run `pytest --co -q | grep -i skip` and list permanently-skipped tests
  - Report current coverage if .coverage exists; otherwise note it must be generated

SECTION 4 — Dependency audit

Read pyproject.toml. For each dependency:
  - Search for actual import usage across the codebase
  - Mark as: used, unused, or transitive-only
  - Identify any imports in the code that are not declared in pyproject.toml
  - Check for version pin presence (warn on unpinned production deps)

Same analysis for ui/package.json.

SECTION 5 — Configuration consolidation

For every config file (strata.yaml, policies/*.yaml, roles.yaml, etc.):
  - List every key/value
  - Identify defaults that are referenced in code but not present in config
  - Identify config keys present but not referenced in code
  - Flag any hardcoded values in source that should be configurable

SECTION 6 — Documentation accuracy

Compare README.md claims against actual codebase:
  - Quickstart commands: do they actually work? (Don't run them yet, just check
    if the referenced files and entrypoints exist)
  - Performance numbers: are they sourced from real measurements or aspirational?
  - Feature list: every feature claimed should map to implemented code
  - Configuration examples: do field names match actual schema?
  - File structure described: does it match reality?

For each discrepancy, note:
  - What the README says
  - What the code actually does
  - Severity: critical (will mislead users), high, medium, low

SECTION 7 — Code hygiene

Run these checks and report findings:
  - ruff check . (count and categorize findings)
  - mypy strata/ (count errors, list affected modules)
  - Find TODO/FIXME/HACK/XXX comments (list with file:line and context)
  - Find functions over 100 lines (candidates for refactor)
  - Find modules over 500 lines (candidates for split)
  - Find circular imports (use a tool or manual analysis)
  - Find dead code: public functions with zero callers anywhere

SECTION 8 — Generated artifacts and cruft

Identify:
  - All __pycache__/, .pytest_cache/, .ruff_cache/, .mypy_cache/ directories
  - All .DS_Store, Thumbs.db, .swp files
  - Coverage artifacts (.coverage, htmlcov/)
  - Build artifacts (dist/, build/, *.egg-info)
  - Logs that should not be committed
  - Anything matching common .gitignore patterns that's nonetheless in tree

SECTION 9 — UI specific audit (if ui/ exists)

  - node_modules size
  - package-lock.json present and consistent with package.json
  - Unused dependencies (depcheck output)
  - Build succeeds: report yes/no without making changes
  - Bundle size of production build (if available from build cache)

SECTION 10 — Risks and recommendations

A prioritized list of cleanup actions, each with:
  - Action description
  - Files affected
  - Estimated risk (could break tests, could break production, safe)
  - Estimated effort (small/medium/large)
  - Whether human approval is required

Output format:

The REPO_AUDIT.md file should use clear hierarchical markdown with each
section numbered as above. Use tables where appropriate. Include exact
file paths and line numbers wherever you cite specific code. Total length
budget: as long as needed, but no padding.

Do not make any changes to any file other than creating REPO_AUDIT.md.
Do not delete anything. Do not refactor anything. This phase is read-only.

When complete, summarize in the chat:
  - Total files audited
  - Critical findings (top 5)
  - Recommended next phase actions
  - Estimated cleanup effort
```

---

## Phase B — Cleanup execution (destructive, requires approval)

```
You have REPO_AUDIT.md from Phase A. Now execute cleanup actions, BUT:

CRITICAL RULES:
1. Never delete a file without explicit user confirmation
2. Never remove a dependency without explicit user confirmation
3. After each significant change, run the test suite and report results
4. If any test fails, halt and report — do not attempt to fix forward
5. Commit after each major group of changes with descriptive messages

Execute in this order:

GROUP 1 — Cruft removal (low risk, batch approval okay)

Remove:
  - All __pycache__/, .pytest_cache/, .ruff_cache/, .mypy_cache/
  - All .DS_Store and equivalent OS metadata files
  - All *.pyc, *.pyo files
  - Coverage artifacts not in .gitignore
  - Empty directories

Update .gitignore to prevent recurrence. Show the diff before applying.

Commit: "chore: remove build artifacts and cache directories"

GROUP 2 — Phase 1/Phase 2 reconciliation (high risk, individual approval)

For each redundancy identified in REPO_AUDIT.md Section 2:
  1. Show the file pair (superseded + superseding)
  2. Show callers of the superseded code (line by line)
  3. Propose: delete vs deprecate vs keep
  4. Wait for user response before proceeding

If approved for deletion:
  - Update all callers to use the superseding version
  - Run tests
  - Delete the superseded file
  - Run tests again
  - Commit with message describing what was removed and what replaced it

If approved for deprecation:
  - Add a DeprecationWarning to the superseded code
  - Point to the replacement in the warning message
  - Update docstrings
  - Commit

GROUP 3 — Test suite cleanup (medium risk)

  1. Consolidate duplicate fixtures into tests/conftest.py
  2. Remove tests for code that no longer exists (with user approval per test)
  3. Add stub test files for modules in strata/ with no test coverage
     (mark them with pytest.skip and a TODO; do not invent tests)
  4. Fix any pytest collection errors
  5. Run full test suite after consolidation
  6. Report new coverage numbers

Commit: "test: consolidate fixtures and prune obsolete tests"

GROUP 4 — Dependency hygiene (medium risk, individual approval)

For each unused dependency:
  1. Confirm with user
  2. Remove from pyproject.toml
  3. Run tests
  4. Commit per dependency removal (atomic)

For each undeclared import:
  1. Add to pyproject.toml in appropriate group (main, dev, optional)
  2. Pin to current installed version
  3. Commit

For unpinned production deps:
  1. Read installed version
  2. Pin with `>=X,<Y` for minor-compatible
  3. Commit

GROUP 5 — Configuration consolidation (medium risk)

  1. For each config key not used in code: confirm removal with user
  2. For each defaulted-in-code value: add explicit entry to strata.yaml
     with the current default
  3. For each hardcoded value: identify if it should be configurable, propose
     the config key, get user approval
  4. Generate config schema documentation (use Pydantic models if available)
  5. Validate strata.yaml against schema

Commit: "config: consolidate and document all configuration keys"

GROUP 6 — Code hygiene (low risk for the easy cases, judgment calls for the hard)

  1. Auto-fixable ruff findings: apply via `ruff check . --fix`, show diff, commit
  2. Auto-fixable mypy findings: apply, show diff, commit
  3. TODO/FIXME audit: for each, propose action (resolve, ticket, accept)
     Do not silently remove TODOs.
  4. Functions over 100 lines: list, do not refactor automatically.
     Generate a refactor backlog in TECH_DEBT.md instead.
  5. Modules over 500 lines: same as above
  6. Dead code: confirm with user per function before removal

Commit each cleanup category separately for revertability.

GROUP 7 — UI cleanup (if ui/ exists)

  1. Remove unused dependencies (with approval)
  2. Update package-lock.json if package.json changed
  3. Verify build still succeeds
  4. Verify type-check still passes

Commit: "ui: dependency cleanup"

After all groups complete:
  - Run full test suite one final time
  - Run eval harness against golden set (if data is available)
  - Generate coverage report
  - Generate a CLEANUP_REPORT.md summarizing all changes made

Output:
  - Per-group summary in chat with files changed counts
  - Final CLEANUP_REPORT.md with full diff summary
  - List of commits made with hashes
  - List of items deferred to TECH_DEBT.md
  - Any blocked items (where user approval was withheld)
```

---

## Phase C — README and documentation rewrite

```
With cleanup complete, rewrite the project documentation from scratch to
reflect the actual implemented state. Do not preserve existing README content
unless you have verified it is still accurate.

Read these inputs:
  - REPO_AUDIT.md (Phase A output)
  - CLEANUP_REPORT.md (Phase B output)
  - Current architecture.md
  - The complete codebase as it now exists
  - cursor-prompts-complete.md for context on what was built

Produce four documents. Each is its own file. Each is a complete rewrite, not
a patch on the existing version.

DOCUMENT 1 — README.md

A comprehensive README. Target audience: a senior engineer evaluating the
project for the first time. Sections required:

  1. Title and one-sentence tagline (taken from architecture.md if accurate)
  
  2. Status section
     - Build status (CI badge placeholder)
     - Coverage (real number from latest run)
     - Version (read from pyproject.toml)
     - Python version compatibility
     - License
  
  3. Overview (2-3 paragraphs)
     - What STRATA is
     - What problem it solves (without marketing language)
     - When you would and would not use it
     - One-paragraph high-level architecture summary
  
  4. Architecture diagram
     - ASCII or mermaid diagram showing the tier stack
     - Caption explaining the cascade pattern
     - Link to architecture.md for deep dive
  
  5. Key features
     - Bulleted list of actually-implemented features
     - Each item names the relevant module or component
     - No aspirational features. If it's not implemented, don't list it.
  
  6. Performance characteristics
     - Latency numbers from the most recent eval run (REAL, not aspirational)
     - Cost numbers from the most recent eval run (REAL)
     - Traffic distribution across tiers from any production traces available
     - Mark explicitly anything that is "estimated based on benchmark" vs
       "measured in production"
     - If no production data exists yet, say so explicitly
  
  7. Installation
     - Prerequisites (Python version, system dependencies, optional GPU)
     - pip install instructions (verified to work)
     - Optional dependency groups explained
     - Development setup (separate subsection)
  
  8. Quick start
     - The most minimal working example, end-to-end
     - Must be copy-pasteable and verified to work
     - Includes setting ANTHROPIC_API_KEY or using --mock-llm
     - Shows expected output
  
  9. Usage examples (more substantial)
     - Programmatic API: instantiating an Agent and calling it
     - CLI usage: every documented flag with examples
     - REST API: a curl example for the main endpoint
     - WebSocket streaming: a JavaScript snippet
     - Each example actually works as written
  
  10. Configuration overview
      - High-level explanation of strata.yaml
      - Link to a separate CONFIGURATION.md (Document 4 below)
      - Note about environment variables that override config
  
  11. Project structure
      - Tree view of the repository (depth 2)
      - Per directory: one-line description of what's in it
  
  12. Component reference
      - For each major component (Tier 0-5, memory, safety, tools, etc.):
        - One paragraph explaining what it does
        - Pointer to the module
        - Pointer to architecture.md section for deeper detail
  
  13. Operations
      - Pointer to OPERATIONS.md for production deployment
      - Monitoring overview (what metrics exist, how to view them)
      - Common operational tasks (deploy a new model, update a policy, etc.)
  
  14. Development
      - How to run tests
      - How to run the eval harness
      - How to run the UI in dev mode
      - Code style and lint commands
      - Pre-commit hooks if any
  
  15. Testing
      - Test suite structure
      - How to run unit tests
      - How to run integration tests
      - How to run chaos tests
      - How to run the eval harness
      - Coverage targets
  
  16. Roadmap
      - Honest assessment: what's done, what's in progress, what's planned
      - Mark items as: Released, Beta, Alpha, Planned, Considering
      - Include Phase 3 items as Planned/Considering
  
  17. Contributing
      - Brief; point to CONTRIBUTING.md for detail
      - Code of conduct reference
  
  18. License
      - Clear license statement
      - Link to LICENSE file
  
  19. Acknowledgments
      - Inspirations (academic papers, prior systems)
      - Anthropic for the Claude models used in implementation
      - Any libraries or tools that deserve credit
  
  20. Citation (if applicable)
      - BibTeX entry for academic reference

The README must reflect actual implemented state. Verify every claim against
the codebase before writing. If you find yourself wanting to write
"will support" or "future support for", remove it — that belongs in the
Roadmap section as Planned, not in the feature description.

Length: as long as needed to be complete, but no padding.

DOCUMENT 2 — CHANGELOG.md

A historical record of what was built. Structure by major version with
prompt-level granularity:

  ## [Unreleased]

  ## [0.34.0] - 2024-XX-XX
  
  Phase 6: Production hardening complete.
  
  ### Added
  - Streaming responses via SSE and WebSocket (Prompt 31)
  - Circuit breakers, retries, fallback chains, bulkheads (Prompt 32)
  - Full RBAC with audit logging (Prompt 33)
  - Async job queue with cron scheduling and webhooks (Prompt 34)
  
  ### Changed
  - All API endpoints now require authentication (Prompt 33)
  
  ### Removed
  - (whatever was removed during cleanup)

Continue backward through Phases 5, 4, 3, 2, 1 with appropriate detail.

For Phase 1 (Prompts 0-12), one consolidated entry is fine since these were
foundational.

DOCUMENT 3 — OPERATIONS.md

A new file for operators. Sections:

  1. Deployment
     - Minimum viable deployment topology (from architecture.md section 14.1)
     - Production deployment topology
     - Configuration management
     - Secrets management
     - Health and readiness endpoints
  
  2. Monitoring
     - Key metrics to watch
     - Alert response procedures (one per alert type from Prompt 25)
     - Drift detection runbook
     - Cost monitoring runbook
  
  3. Common operational tasks
     - Deploying a new model version (with rollback procedure)
     - Updating a safety policy
     - Promoting a playbook candidate
     - Adding a new tenant
     - Rotating API keys
     - Investigating a failed request
     - Investigating a quality regression
     - Investigating a cost spike
  
  4. Incident response
     - Severity classification
     - On-call response checklist
     - Rollback procedures (per component)
     - Communication templates
  
  5. Capacity planning
     - From architecture.md section 15
     - Updated with any real measurements available

DOCUMENT 4 — CONFIGURATION.md

The complete configuration reference:

  1. strata.yaml schema with every key documented:
     - Key path
     - Type
     - Default
     - Description
     - Valid values or range
     - When to change it
     - Related keys
  
  2. Environment variable overrides
  
  3. Policy file format (policies/*.yaml)
  
  4. Playbook file format (playbooks/*.yaml)
  
  5. Roles file format (roles.yaml)
  
  6. Per-tenant overrides

Generated from the Pydantic config schema where possible. Manually documented
where not.

After writing all four documents, update the README's section 12 (Component
reference) and section 13 (Operations) to link to OPERATIONS.md and 
CONFIGURATION.md appropriately.

Verify before completing:
  - Every code example in README compiles/runs
  - Every CLI command in README executes
  - Every config key referenced exists in the actual config
  - Every file path mentioned exists
  - Every internal link resolves
  - Mermaid diagrams render
```

---

## Phase D — Verification

```
Final verification phase. No new changes. Just confirm everything works.

Run these checks and report results:

CHECK 1 — Test suite
  - `pytest -v` (unit tests)
  - `pytest tests/integration/ -v` (integration tests, if separate)
  - `pytest tests/chaos/ -v` (chaos tests)
  - Report: total passed, failed, skipped; any failures with full output

CHECK 2 — Type checking
  - `mypy strata/` (must pass clean)
  - Report errors if any

CHECK 3 — Linting
  - `ruff check .` (must pass clean)
  - Report findings if any

CHECK 4 — Coverage
  - `pytest --cov=strata --cov-report=term-missing --cov-report=html`
  - Report total coverage percentage
  - Report any modules under 60% coverage as concerning

CHECK 5 — Eval harness
  - `python -m strata.eval run --dataset eval-data/golden/`
  - Report routing accuracy, response correctness, ECE
  - Compare against last known baseline if available

CHECK 6 — CLI
  - `python -m strata.cli --mock-llm` with a test input
  - Verify response is produced and trace is structured
  - Report any errors

CHECK 7 — API server
  - Start uvicorn in test mode
  - Verify /healthz returns 200
  - Verify /readyz returns 200 (or expected non-200 if deps missing)
  - Verify /docs renders
  - Verify GET /api/traces with mock auth returns sane response
  - Shut down cleanly

CHECK 8 — UI build
  - cd ui/ && npm install (if not already)
  - npm run build (must succeed)
  - Report bundle size
  - npm run typecheck (must pass)

CHECK 9 — Documentation links
  - Parse README.md, OPERATIONS.md, CONFIGURATION.md, CHANGELOG.md,
    architecture.md
  - For each internal link (relative path), verify the target exists
  - For each code reference like `strata.foo.Bar`, verify the symbol exists
  - Report any broken references

CHECK 10 — Quickstart verification
  - Execute the quickstart from README.md exactly as written
  - From a fresh checkout (use git clean -fdx in a worktree)
  - Run through every step in the documented order
  - Report any step that does not work as documented

CHECK 11 — Repository hygiene
  - No __pycache__ committed
  - No .DS_Store committed
  - .gitignore is comprehensive
  - No secrets in committed files (grep for common patterns)
  - LICENSE file present
  - All new docs follow markdown lint conventions

Generate FINAL_REPORT.md with:
  - Status of every check above (pass / fail / warning)
  - For any failures: details and recommended fix
  - For any warnings: severity and whether to address now
  - Final readiness assessment: production-ready / needs-attention / blocked
  - Recommended next actions

Do NOT attempt to fix any failures in this phase. Report only.
The user will review the final report and decide next steps.

Output in chat:
  - One-line summary per check
  - Overall pass/fail
  - Link to FINAL_REPORT.md
```

---

## After all four phases complete

Expected end state:

- Repository is clean: no cruft, no superseded code, no unused dependencies
- Tests pass, types check, linting passes
- Documentation reflects reality: README, CHANGELOG, OPERATIONS, CONFIGURATION
- Audit trail preserved: REPO_AUDIT.md, CLEANUP_REPORT.md, FINAL_REPORT.md
- TECH_DEBT.md captures everything deferred
- Quickstart works end-to-end from fresh checkout

What you should not expect:

- This prompt does not improve test coverage beyond what existed
- This prompt does not refactor large functions or modules
- This prompt does not address security vulnerabilities (that's a separate audit)
- This prompt does not validate ML model accuracy (that's the eval harness's job)
- This prompt does not load-test the system

Those are separate concerns and should be tackled in dedicated sessions.

---

## Notes for the operator

**Run this once at the end of each phase of development.** Not after every prompt — too noisy. After completing a logical phase (like Prompts 0-12, or 19-23), the cleanup pays off.

**The audit phase is safe to run anytime.** It produces a report without changes. Useful as a periodic health check even when you're not planning to clean up immediately.

**Resist the urge to bundle phases.** The gates exist because cleanup is where you accidentally delete production code. Take the friction.

**Keep REPO_AUDIT.md, CLEANUP_REPORT.md, and FINAL_REPORT.md in version control.** They're documentation of the cleanup process and useful for understanding repo history later.

**The README rewrite in Phase C is the highest-leverage output.** A current, accurate, comprehensive README pays back across every onboarding, every code review, every new contributor. Treat the time spent on it as an investment in everyone who will touch the project after you.
