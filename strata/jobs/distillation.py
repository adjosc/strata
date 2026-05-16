"""Weekly distillation pipeline stub (Tier C → Tier B)."""

from __future__ import annotations

import json
from pathlib import Path


def collect_tier_c_traces(trace_dir: str = "data/traces") -> list[dict[str, object]]:
    """Collect high-quality Tier C traces from JSONL files."""
    directory = Path(trace_dir)
    if not directory.exists():
        return []
    traces: list[dict[str, object]] = []
    for path in directory.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                if (
                    isinstance(entry, dict)
                    and entry.get("tier") == "FULL_LLM"
                    and float(entry.get("confidence", 0)) >= 0.85
                ):
                    traces.append(entry)
    return traces


def run(trace_dir: str = "data/traces", output: str = "data/distillation/dataset.jsonl") -> int:
    """Format traces as training pairs (fine-tune deferred)."""
    traces = collect_tier_c_traces(trace_dir)
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        for trace in traces:
            handle.write(json.dumps(trace) + "\n")
    print(f"Distillation stub: wrote {len(traces)} training examples to {out_path}")
    return len(traces)


if __name__ == "__main__":
    run()
