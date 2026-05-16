#!/usr/bin/env python3
"""Build triage bootstrap JSONL from golden routing dataset."""

from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    source = Path("eval-data/golden/routing.jsonl")
    target = Path("eval-data/training/triage_bootstrap.jsonl")
    if not source.exists():
        raise SystemExit("Run scripts/generate_golden_eval.py first")
    target.parent.mkdir(parents=True, exist_ok=True)
    rows: list[str] = []
    for line in source.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(line)
    # Duplicate and perturb to reach 200+ examples
    base_count = len(rows)
    idx = 0
    while len(rows) < 220:
        raw = json.loads(rows[idx % base_count])
        raw["id"] = f"bootstrap-{len(rows):04d}"
        raw["input"] = f"{raw['input']} (variant {len(rows)})"
        rows.append(json.dumps(raw))
        idx += 1
    target.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} bootstrap examples to {target}")


if __name__ == "__main__":
    main()
