# STRATA Configuration Reference

Primary config file: **`config/yaml/strata.yaml`**. Loaded by `strata.config.load_config()`.

---

## 1. `config/yaml/strata.yaml` top-level keys

### `safety`

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `policy_file` | string | `config/yaml/policies/default.yaml` | Safety policy path |
| `fail_closed` | bool | `true` | Deny on engine error |

### `triage`

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `classifier_backend` | string | `heuristic` | `heuristic`, `ml`, or `hybrid` |
| `model_dir` | string | `models/triage` | ML artifact directory |
| `embed_model` | string | `all-MiniLM-L6-v2` | Sentence transformer |

### `memory`

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `l0_tokens` | int | 8000 | Working memory token budget |
| `l1_turns` | int | 20 | Conversation buffer turns |
| `l2_top_k` | int | 5 | Semantic retrieval top-k |
| `l2_threshold` | float | 0.78 | Similarity threshold |
| `l2_backend` | string | `memory` | `memory` or `qdrant` |
| `qdrant_url` | string | null | Qdrant URL if backend is qdrant |

### `tiers`

| Path | Keys | Description |
|------|------|-------------|
| `playbook.directory` | string | Playbooks folder |
| `small_llm.model` | string | Tier B model id |
| `small_llm.max_steps` | int | Tool loop limit |
| `full_llm.*` | | Tier C |
| `reasoning.*` | | Tier D (+ `extended_thinking`, `max_thinking_tokens`) |

### `observability`

| Key | Type | Default |
|-----|------|---------|
| `metrics_host` | string | `127.0.0.1` |
| `metrics_port` | int | 9090 |
| `log_tier_transitions` | bool | true |

### `monitoring`

Nested blocks: `drift`, `quality`, `shadow`, `cost_slo` — see `strata/config.py` `from_yaml_dict` for mapping.

### `distillation` / `active_learning`

Feature flags and thresholds for training pipelines (disabled by default).

### `resilience`, `auth`, `jobs`, `webhooks`, `streaming`

Stored in `StrataConfig.extra` when present in YAML. Example:

```yaml
resilience:
  circuit_breakers:
    tier_c:
      failure_threshold: 5
      recovery_timeout: 60
  bulkheads:
    tier_c: 50

jobs:
  schedules:
    - schedule: "*/15 * * * *"
      job_type: drift.check
```

---

## 2. Environment variables

| Variable | Overrides |
|----------|-----------|
| `ANTHROPIC_API_KEY` | LLM client auth |
| `STRATA_API_DEV` | API anonymous GET (`true`/`false`) |
| `STRATA_API_KEY_READ` | Dev read key |
| `STRATA_API_KEY_WRITE` | Dev write/admin key |
| `STRATA_CORS_ORIGINS` | API CORS (comma-separated) |

---

## 3. Policy files (`config/yaml/policies/*.yaml`)

```yaml
constraints:
  - name: example
    description: ...
    when: { ... }
    action: deny | require_approval | log_only
fail_closed: true
```

Loaded by `SafetyPolicy.from_yaml()`.

---

## 4. Playbook files (`config/yaml/playbooks/*.yaml`)

YAML state machines: `name`, `triggers`, `states`, `initial_state`. See `config/yaml/playbooks/greeting.yaml`.

---

## 5. Roles

RBAC roles are defined in code (`strata/auth/authorization.py` `BUILTIN_ROLES`). Custom roles file (`roles.yaml`) is **planned** — not yet loaded.

---

## 6. Per-tenant overrides

`config/json/tenants.json` lists tenants for admin UI. Budget scopes use `tenant_id` on `AgentRequest` and budget tracker keys `tenant:{id}`.

---

## Validation

```bash
python -c "from strata.config import load_config; from strata.paths import STRATA_CONFIG_PATH; print(load_config(STRATA_CONFIG_PATH))"
```

Hot reload (API): `POST /api/admin/config/reload` after saving draft in admin UI.
