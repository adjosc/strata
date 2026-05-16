"""CLI for STRATA eval harness: python -m strata.eval"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from strata.eval.fixtures import DeterministicMockLLM
from strata.eval.harness import EvalHarness, EvalReport
from strata.eval.regression import RegressionDetector
from strata.factory import build_orchestrator

BASELINE_DIR = Path("eval-data/baselines")
DEFAULT_DATASET = "eval-data/golden"


def _load_baseline(name: str) -> EvalReport | None:
    if name == "last":
        candidates = sorted(BASELINE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime)
        if not candidates:
            return None
        return EvalHarness.load_report(candidates[-1])
    path = Path(name)
    if path.exists():
        return EvalHarness.load_report(path)
    candidate = BASELINE_DIR / name
    if candidate.exists():
        return EvalHarness.load_report(candidate)
    return None


async def _cmd_run(args: argparse.Namespace) -> int:
    client = None if args.real_llm else DeterministicMockLLM()
    orchestrator = build_orchestrator(client=client)
    baseline = _load_baseline(args.baseline) if args.baseline else None
    harness = EvalHarness(orchestrator, args.dataset, baseline=baseline)

    if args.tags:
        report = await harness.run_filtered(args.tags.split(","))
    else:
        report = await harness.run()

    if baseline is not None:
        regression = RegressionDetector().compare(report.aggregated, baseline.aggregated)
        report_dict = report.model_dump()
        report_dict["regression"] = regression.model_dump()
        output = json.dumps(report_dict, indent=2)
    else:
        output = report.model_dump_json(indent=2)

    if args.output:
        harness.save_report(report, args.output)
        print(f"Wrote report to {args.output}", file=sys.stderr)
    else:
        print(output)
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    left = EvalHarness.load_report(args.report_a)
    right = EvalHarness.load_report(args.report_b)
    regression = RegressionDetector().compare(left.aggregated, right.aggregated)
    print(json.dumps(regression.model_dump(), indent=2))
    return 0 if regression.passed else 1


async def _cmd_gate(args: argparse.Namespace) -> int:
    baseline_path = Path(args.baseline)
    if not baseline_path.exists():
        print(f"Baseline not found: {baseline_path}", file=sys.stderr)
        return 2
    baseline = EvalHarness.load_report(baseline_path)
    client = None if args.real_llm else DeterministicMockLLM()
    orchestrator = build_orchestrator(client=client)
    harness = EvalHarness(orchestrator, args.dataset, baseline=baseline)
    report = await harness.run()
    regression = RegressionDetector(
        accuracy_pp=args.routing_tolerance,
        ece_delta=args.ece_tolerance,
    ).compare(report.aggregated, baseline.aggregated)
    summary = {
        "passed": regression.passed,
        "routing_accuracy": report.aggregated.get("routing_accuracy"),
        "pass_rate": report.aggregated.get("pass_rate"),
        "ece": report.aggregated.get("ece"),
        "regressions": [r.model_dump() for r in regression.regressions],
    }
    if args.output:
        Path(args.output).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if regression.passed else 1


def _cmd_baseline_set(args: argparse.Namespace) -> int:
    report = EvalHarness.load_report(args.report)
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    target = BASELINE_DIR / f"baseline-{report.dataset}.json"
    target.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(f"Promoted baseline to {target}")
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.eval", description="STRATA eval harness")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Run eval dataset")
    run_parser.add_argument("--dataset", default=DEFAULT_DATASET)
    run_parser.add_argument("--baseline", default=None, help="Baseline name or path (use 'last')")
    run_parser.add_argument("--tags", default=None, help="Comma-separated tags filter")
    run_parser.add_argument("--output", default=None, help="Write JSON report to path")
    run_parser.add_argument("--real-llm", action="store_true", help="Use real Anthropic API")
    run_parser.set_defaults(func=_cmd_run)

    compare_parser = sub.add_parser("compare", help="Compare two reports")
    compare_parser.add_argument("report_a")
    compare_parser.add_argument("report_b")
    compare_parser.set_defaults(func=_cmd_compare)

    gate_parser = sub.add_parser("gate", help="Run eval and compare to baseline thresholds")
    gate_parser.add_argument("--dataset", default=DEFAULT_DATASET)
    gate_parser.add_argument("--baseline", required=True, help="Path to baseline JSON")
    gate_parser.add_argument("--output", default=None, help="Write gate summary JSON")
    gate_parser.add_argument("--real-llm", action="store_true")
    gate_parser.add_argument("--routing-tolerance", type=float, default=0.02)
    gate_parser.add_argument("--ece-tolerance", type=float, default=0.03)
    gate_parser.set_defaults(func=_cmd_gate)

    baseline_parser = sub.add_parser("baseline", help="Baseline management")
    baseline_sub = baseline_parser.add_subparsers(dest="baseline_cmd", required=True)
    set_parser = baseline_sub.add_parser("set", help="Promote report to baseline")
    set_parser.add_argument("report")
    set_parser.set_defaults(func=_cmd_baseline_set)

    args = parser.parse_args(argv)
    if asyncio.iscoroutinefunction(args.func):
        raise SystemExit(asyncio.run(args.func(args)))
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
