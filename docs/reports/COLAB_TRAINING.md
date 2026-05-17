# Colab training guide

Train STRATA models (triage, distillation) in Google Colab with multiple data sources, then deploy artifacts to your environment.

## Prerequisites

- Google account with Colab access
- Optional: clone this repo into Drive for editable install

## Quick start (JSONL)

1. Open `notebooks/colab_train_triage.ipynb` in Colab (Upload from GitHub or Drive).
2. Run cells in order:
   - Install dependencies (`pip install -e ".[dev]"` or mount repo)
   - Upload or mount `eval-data/training/triage_bootstrap.jsonl`
   - Run training (`run_triage_training` or `TrainingPipeline`)
   - Download `strata-triage-models.zip`
3. Unzip into your local repo at `models/triage/`.
4. Update `config/yaml/strata.yaml`:

```yaml
triage:
  classifier_backend: ml
  model_dir: models/triage
```

5. Restart API / CLI and verify routing on a few requests.

## Multi-source training

Use the unified pipeline with declarative sources:

```python
from strata.training.core.contracts import ColumnMap, DataSourceSpec, TrainingJobSpec
from strata.training.core.pipeline import TrainingPipeline

spec = TrainingJobSpec(
    family="triage",
    model_name="all",
    version="colab-v1",
    output_root="/content/models",
    promote=True,
    feedback_path=None,
    data_sources=[
        DataSourceSpec(type="jsonl", path="eval-data/training/triage_bootstrap.jsonl"),
        DataSourceSpec(
            type="csv",
            path="my_labels.csv",
            column_map=ColumnMap(text="question", intent="intent_label", complexity="complexity", risk="risk"),
        ),
        # HuggingFace (requires pip install datasets)
        # DataSourceSpec(type="huggingface", dataset_id="org/name", split="train",
        #                column_map=ColumnMap(text="text", intent="label")),
        # Trace directory + optional feedback
        # DataSourceSpec(type="traces", path="data/traces", feedback_path="data/router_feedback.jsonl"),
        # File folder (txt/md/json + image paths)
        # DataSourceSpec(type="file_bundle", path="data/corpus/"),
    ],
)
result = TrainingPipeline().run(spec)
print(result.metrics)
```

### CSV column mapping

| CSV column | ColumnMap field |
|------------|-----------------|
| `question` | `text` or `input` |
| `intent_label` | `intent` |
| `complexity` | `complexity` |
| `risk` | `risk` |
| numeric features | `tabular` dict, e.g. `{"latency": "latency_ms"}` |

### HuggingFace

```bash
pip install -e ".[train]"
```

```python
DataSourceSpec(
    type="huggingface",
    dataset_id="org/dataset-name",
    split="train",
    column_map=ColumnMap(text="text", intent="label"),
    limit=5000,
)
```

Or infer from URI: `hf://org/dataset-name`.

### Validate before training

```python
report = TrainingPipeline().validate(spec)
print(report.sample_count, report.label_coverage, report.errors)
```

API equivalent (editor key): `POST /api/training/validate` with the same JSON body as `POST /api/training/jobs`.

## Artifact layout

See `tests/fixtures/colab_artifact_manifest.json` for required paths after download.

Triage artifacts may include `encoder_spec` in `model.json` when tabular or multi-modal encoders were used.

## Distillation (Tier B student)

Use `notebooks/colab_distill_tier_b.ipynb` to collect traces, train a prompt corpus or LoRA adapter (set `STRATA_LORA_ENABLE=1` and install `.[train]` for real LoRA).

## Local alternative

```bash
bash scripts/sh/train_all.sh
```

YAML job spec:

```bash
python -m strata.training validate --spec training.yaml
python -m strata.training run --spec training.yaml
```

On Windows:

```powershell
.\scripts\ps1\train_all.ps1
```

## Admin UI

`/admin/models` supports source type selection, CSV column mapping, validate preview, and generic training jobs via `POST /api/training/jobs`.
