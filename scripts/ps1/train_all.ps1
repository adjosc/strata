Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")

if (-not (Test-Path "eval-data/training/triage_bootstrap.jsonl")) {
    python scripts/generate_triage_bootstrap.py
}

$version = if ($env:STRATA_MODEL_VERSION) { $env:STRATA_MODEL_VERSION } else { "v1" }
python -m strata.training.triage.train all `
    --data eval-data/training/triage_bootstrap.jsonl `
    --output models/triage `
    --version $version

$baseline = "eval-data/baselines/baseline-golden-dev.json"
if (Test-Path $baseline) {
    python -m strata.eval gate --dataset eval-data/golden/ --baseline $baseline
} else {
    Write-Host "No baseline; skipping gate"
}

Write-Host "Training complete. Set triage.classifier_backend: ml in config/yaml/strata.yaml"
