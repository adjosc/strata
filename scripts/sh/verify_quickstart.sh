#!/usr/bin/env bash
# Safe quickstart verification in a temporary git worktree (Prompt 41).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KEEP_TEMP=false
REPORT="${REPO_ROOT}/docs/logs/QUICKSTART_VERIFICATION_REPORT.md"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --keep-temp) KEEP_TEMP=true; shift ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

WORKTREE_DIR="$(mktemp -d)"
trap 'if [[ "$KEEP_TEMP" != true ]]; then rm -rf "$WORKTREE_DIR"; fi' EXIT

cd "$REPO_ROOT"
git worktree add --detach "$WORKTREE_DIR" HEAD >/dev/null 2>&1 || {
  echo "git worktree unavailable; cloning logic skipped — using copy"
  cp -a "$REPO_ROOT/." "$WORKTREE_DIR/"
  rm -rf "$WORKTREE_DIR/.git"
}

cd "$WORKTREE_DIR"
python -m pip install -q -e ".[dev,api]"
printf 'Hello!\n' | python -m strata.cli --mock-llm | tee /tmp/strata_cli_out.txt
grep -q "help" /tmp/strata_cli_out.txt || grep -q "Hello" /tmp/strata_cli_out.txt

python -c "
import os
os.environ['STRATA_API_DEV']='true'
from fastapi.testclient import TestClient
from strata.api.server import app
c = TestClient(app)
assert c.get('/healthz').status_code == 200
assert c.get('/docs').status_code == 200
print('api_ok')
"

if command -v npm >/dev/null 2>&1 && [[ -d ui ]]; then
  (cd ui && npm ci --silent && npm run typecheck && npm run build)
fi

mkdir -p "$(dirname "$REPORT")"
DATE="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
cat > "$REPORT" <<EOF
# Quickstart Verification Report

- **Date:** ${DATE}
- **Worktree:** ${WORKTREE_DIR}
- **CLI mock:** pass
- **API smoke (TestClient):** pass
- **UI build:** ${UI_STATUS:-skipped if no npm}
EOF

echo "Wrote ${REPORT}"
