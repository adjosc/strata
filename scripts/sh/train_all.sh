#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

if [[ ! -f eval-data/training/triage_bootstrap.jsonl ]]; then
  python scripts/generate_triage_bootstrap.py
fi

python -m strata.training.triage.train all \
  --data eval-data/training/triage_bootstrap.jsonl \
  --output models/triage \
  --version "${STRATA_MODEL_VERSION:-v1}"

if [[ -f eval-data/baselines/baseline-golden-dev.json ]]; then
  python -m strata.eval gate \
    --dataset eval-data/golden/ \
    --baseline eval-data/baselines/baseline-golden-dev.json
else
  echo "No baseline at eval-data/baselines/baseline-golden-dev.json; skipping gate"
fi

echo "Training complete. Set triage.classifier_backend: ml in config/yaml/strata.yaml"
