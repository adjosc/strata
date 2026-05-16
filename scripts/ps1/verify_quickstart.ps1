# Quickstart verification for Windows (Prompt 41).
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location $RepoRoot

python -m pip install -q -e ".[dev,api]"
"Hello!" | python -m strata.cli --mock-llm
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$env:STRATA_API_DEV = "true"
python -c @"
from fastapi.testclient import TestClient
from strata.api.server import app
c = TestClient(app)
assert c.get('/healthz').status_code == 200
assert c.get('/docs').status_code == 200
print('api_ok')
"@
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "quickstart_ok"
