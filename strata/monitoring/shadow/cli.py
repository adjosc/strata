"""CLI: python -m strata.monitoring.shadow"""

from __future__ import annotations

import argparse
import asyncio
import json

from strata.eval.fixtures import DeterministicMockLLM
from strata.factory import build_orchestrator
from strata.monitoring.shadow.comparator import OutputComparator
from strata.monitoring.shadow.replay import TrafficReplay
from strata.monitoring.shadow.sampler import ShadowSampler
from strata.monitoring.shadow.shadow_runner import ShadowRunner

_runner: ShadowRunner | None = None


def main(argv: list[str] | None = None) -> None:
    global _runner
    parser = argparse.ArgumentParser(prog="strata.monitoring.shadow")
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start")
    start.add_argument("--candidate", default="models/v3")
    start.add_argument("--sample", default="10%")

    sub.add_parser("stop")
    sub.add_parser("report")

    replay = sub.add_parser("replay")
    replay.add_argument("--window", default="7d")
    replay.add_argument("--candidate", default="v3")
    replay.add_argument("--limit", type=int, default=50)

    args = parser.parse_args(argv)

    if args.command == "start":
        fraction = float(args.sample.rstrip("%")) / 100.0
        prod = build_orchestrator(client=DeterministicMockLLM())
        shadow = build_orchestrator(client=DeterministicMockLLM())
        _runner = ShadowRunner(
            prod,
            shadow,
            sampler=ShadowSampler(fraction=fraction),
        )
        _runner.start()
        print(f"Shadow started for candidate {args.candidate} at {fraction:.0%}")
        return

    if args.command == "stop":
        if _runner:
            _runner.stop()
        print("Shadow stopped")
        return

    if args.command == "report":
        runner = _runner or ShadowRunner(
            build_orchestrator(client=DeterministicMockLLM()),
            build_orchestrator(client=DeterministicMockLLM()),
        )
        reports = runner.load_reports()
        evaluation = OutputComparator().aggregate(reports)
        print(json.dumps(evaluation.model_dump(), indent=2))
        return

    if args.command == "replay":
        orchestrator = build_orchestrator(client=DeterministicMockLLM())
        replayer = TrafficReplay(orchestrator)
        results = asyncio.run(replayer.replay_window(args.window, limit=args.limit))
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
