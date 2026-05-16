"""CLI: python -m strata.training.distillation"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from strata.eval.fixtures import DeterministicMockLLM
from strata.eval.harness import EvalHarness
from strata.factory import build_orchestrator
from strata.training.distillation.collector import TraceCollector
from strata.training.distillation.deploy import CanaryDeployer
from strata.training.distillation.evaluator import DistillationEvaluator
from strata.training.distillation.formatter import TrainingFormatter
from strata.training.distillation.trainer import LoRATrainer, PromptDistillationTrainer


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.training.distillation")
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect")
    collect.add_argument("--window", default="7d")
    collect.add_argument("--trace-dir", default="data/traces")
    collect.add_argument("--output", default="data/distillation/corpus.jsonl")

    train = sub.add_parser("train")
    train.add_argument("--corpus", required=True)
    train.add_argument("--output", required=True)
    train.add_argument("--backend", default="prompt", choices=["prompt", "lora"])

    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("version")
    evaluate.add_argument("--against", default="production")

    deploy = sub.add_parser("deploy")
    deploy.add_argument("version")
    deploy.add_argument("--canary", default="5%")

    rollback = sub.add_parser("rollback")
    rollback.add_argument("version")

    args = parser.parse_args(argv)

    if args.command == "collect":
        collector = TraceCollector()
        traces = collector.collect_sync(args.trace_dir)
        formatter = TrainingFormatter()
        examples = formatter.format_corpus(traces)
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as handle:
            for example in examples:
                handle.write(json.dumps(example) + "\n")
        print(f"Collected {len(examples)} examples -> {out}")
        return

    if args.command == "train":
        examples = []
        for line in Path(args.corpus).read_text(encoding="utf-8").splitlines():
            if line.strip():
                examples.append(json.loads(line))
        trainer = PromptDistillationTrainer() if args.backend == "prompt" else LoRATrainer()
        meta = trainer.train(examples, args.output)
        print(json.dumps(meta, indent=2))
        return

    if args.command == "evaluate":
        orchestrator = build_orchestrator(client=DeterministicMockLLM())
        harness = EvalHarness(orchestrator, "eval-data/golden")
        import asyncio

        baseline = asyncio.run(harness.run())
        evaluator = DistillationEvaluator(harness)
        report = asyncio.run(evaluator.evaluate(baseline))
        print(json.dumps({"passed": report.passed, "gates": [g.__dict__ for g in report.gates]}, indent=2))
        return

    if args.command == "deploy":
        fraction = float(args.canary.rstrip("%")) / 100.0
        deployer = CanaryDeployer()
        state = deployer.deploy(args.version, fraction)
        print(f"Deployed {state.version} at {state.fraction:.0%}")
        return

    if args.command == "rollback":
        deployer = CanaryDeployer()
        state = deployer.rollback(args.version)
        print(f"Rolled back {state.version}")


if __name__ == "__main__":
    main()
