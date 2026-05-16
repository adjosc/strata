"""CLI: python -m strata.training.active"""

from __future__ import annotations

import argparse
import asyncio

from strata.training.active.diversity import DiversitySampler
from strata.training.active.queue import LabelingQueue
from strata.training.active.synthetic import SyntheticGenerator
from strata.training.active.uncertainty import UncertaintySampler


def _parse_weights(raw: str) -> tuple[float, float, float]:
    parts = [float(p) for p in raw.split(",")]
    if len(parts) != 3:
        return 0.6, 0.3, 0.1
    total = sum(parts) or 1.0
    return parts[0] / total, parts[1] / total, parts[2] / total


async def _cmd_sample(args: argparse.Namespace) -> None:
    uncertainty = UncertaintySampler()
    traces = uncertainty.load_traces(args.trace_dir)
    uncertain = uncertainty.sample(traces, n=args.n)
    diverse = DiversitySampler().sample(uncertain, n=args.n)
    queue = LabelingQueue(args.queue)
    queue.enqueue(diverse)
    print(f"Enqueued {len(diverse)} candidates")


def _cmd_label(args: argparse.Namespace) -> None:
    queue = LabelingQueue(args.queue)
    pending = queue.pending()
    if not pending:
        print("No pending items.")
        return
    item = pending[0]
    print(f"Label: {item['text'][:200]}")
    intent = input("intent: ").strip()
    complexity = int(input("complexity (1-5): ").strip() or "2")
    risk = input("risk (low/medium/high/irreversible): ").strip() or "low"
    queue.label_next({"intent": intent, "complexity": complexity, "risk": risk})
    print("Saved label.")


async def _cmd_synthetic(args: argparse.Namespace) -> None:
    gaps = SyntheticGenerator.load_gaps(args.gaps)
    generator = SyntheticGenerator(max_per_intent=args.max_per_intent)
    examples: list[dict[str, object]] = []
    for gap in gaps[:5]:
        examples.extend(generator.generate_for_gap(gap, count=3))
    filtered = await generator.quality_filter(examples, None)
    queue = LabelingQueue()
    for ex in filtered:
        queue.enqueue(
            [
                type(
                    "C",
                    (),
                    {
                        "trace_id": f"syn-{hash(ex['input']) & 0xFFFF}",
                        "text": ex["input"],
                        "router_confidence": 0.5,
                        "predicted_tier": "SMALL_LLM",
                        "terminal_tier": None,
                        "escalated": False,
                        "score": 0.0,
                    },
                )(),
            ],
        )
    print(f"Added {len(filtered)} synthetic examples (filtered from {len(examples)})")


def _cmd_export(args: argparse.Namespace) -> None:
    queue = LabelingQueue(args.queue)
    count = queue.export(args.output)
    print(f"Exported {count} labeled examples to {args.output}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.training.active")
    sub = parser.add_subparsers(dest="command", required=True)

    sample = sub.add_parser("sample")
    sample.add_argument("--n", type=int, default=100)
    sample.add_argument("--trace-dir", default="data/traces")
    sample.add_argument("--queue", default="data/active_learning/queue.jsonl")
    sample.add_argument("--weights", default="0.6,0.3,0.1")
    sample.set_defaults(func=_cmd_sample)

    label = sub.add_parser("label")
    label.add_argument("--queue", default="data/active_learning/queue.jsonl")
    label.set_defaults(func=_cmd_label)

    synthetic = sub.add_parser("synthetic")
    synthetic.add_argument("--gaps", required=True)
    synthetic.add_argument("--max-per-intent", type=int, default=200)
    synthetic.set_defaults(func=_cmd_synthetic)

    export = sub.add_parser("export")
    export.add_argument("--output", default="data/training/active_batch.jsonl")
    export.add_argument("--queue", default="data/active_learning/queue.jsonl")
    export.set_defaults(func=_cmd_export)

    args = parser.parse_args(argv)
    if asyncio.iscoroutinefunction(args.func):
        asyncio.run(args.func(args))
    else:
        args.func(args)


if __name__ == "__main__":
    main()
