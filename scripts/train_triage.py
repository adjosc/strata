#!/usr/bin/env python3
"""Deprecated: use python -m strata.training.triage.train instead."""

from __future__ import annotations

import sys
import warnings

warnings.warn(
    "scripts/train_triage.py is deprecated; use: python -m strata.training.triage.train",
    DeprecationWarning,
    stacklevel=1,
)


def main() -> None:
    from strata.training.triage.train import main as train_main

    print("Note: redirecting to strata.training.triage.train", file=sys.stderr)
    train_main()


if __name__ == "__main__":
    main()
