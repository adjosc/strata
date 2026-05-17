"""CLI: python -m strata.training run --spec job.yaml"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from strata.training.core.contracts import TrainingJobSpec
from strata.training.core.pipeline import TrainingPipeline


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.training")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Run training from YAML/JSON spec")
    run_p.add_argument("--spec", required=True, help="Path to TrainingJobSpec YAML or JSON")

    validate_p = sub.add_parser("validate", help="Validate spec without training")
    validate_p.add_argument("--spec", required=True)

    args = parser.parse_args(argv)
    spec_path = Path(args.spec)
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    if spec_path.suffix == ".json":
        raw = json.loads(spec_path.read_text(encoding="utf-8"))
    spec = TrainingJobSpec.model_validate(raw)
    pipeline = TrainingPipeline()

    if args.command == "validate":
        report = pipeline.validate(spec)
        print(json.dumps(report.model_dump(), indent=2))
        return

    result = pipeline.run(spec)
    print(json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    main()
