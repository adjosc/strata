#!/usr/bin/env python3
"""Daily calibration drift check (Prompt 21)."""

from __future__ import annotations

import sys

from strata.training.calibration import run_calibration_check


def main() -> None:
    model_path = sys.argv[1] if len(sys.argv) > 1 else "models/triage/v1/intent"
    traffic = sys.argv[2] if len(sys.argv) > 2 else "data/calibration_traffic.jsonl"
    threshold = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
    ok = run_calibration_check(model_path, traffic, ece_threshold=threshold)
    print("PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
