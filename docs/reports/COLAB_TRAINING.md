# Colab training guide

Train STRATA triage classifiers (intent, complexity, risk) in Google Colab, then deploy artifacts to your environment.

## Prerequisites

- Google account with Colab access
- Optional: clone this repo into Drive for editable install

## Quick start

1. Open `notebooks/colab_train_triage.ipynb` in Colab (Upload from GitHub or Drive).
2. Run cells in order:
   - Install dependencies (`pip install -e ".[dev]"` or mount repo)
   - Upload or mount `eval-data/training/triage_bootstrap.jsonl`
   - Run training (`run_triage_training`)
   - Download `strata-triage-models.zip`
3. Unzip into your local repo at `models/triage/`.
4. Update `config/yaml/strata.yaml`:

```yaml
triage:
  classifier_backend: ml
  model_dir: models/triage
```

5. Restart API / CLI and verify routing on a few requests.

## Artifact layout

See `tests/fixtures/colab_artifact_manifest.json` for required paths after download.

## Distillation (Tier B student)

Use `notebooks/colab_distill_tier_b.ipynb` to collect traces, train a prompt corpus or LoRA adapter (set `STRATA_LORA_ENABLE=1` and install `.[train]` for real LoRA).

## Local alternative

```bash
bash scripts/sh/train_all.sh
```

On Windows:

```powershell
.\scripts\ps1\train_all.ps1
```
