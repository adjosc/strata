"""CLI: python -m strata.monitoring.drift check --window 1h"""

from __future__ import annotations

import argparse
import json
from typing import Any

from strata.monitoring.drift.alerts import alerts_from_reports
from strata.monitoring.drift.baselines import WindowKind
from strata.monitoring.drift.detectors import DriftMonitoringService
from strata.monitoring.trace_store import TraceStore


def emit_prometheus(reports: list[Any]) -> None:
    lines = []
    for report in reports:
        detected = 1 if report.drift_detected else 0
        lines.append(
            f'strata_drift_detected{{detector="{report.detector}"}} {detected}',
        )
        lines.append(
            f'strata_drift_psi{{detector="{report.detector}"}} {report.metric_value}',
        )
    if lines:
        print("\n".join(lines))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="strata.monitoring.drift")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Run drift check on trace window")
    check.add_argument("--window", default="1h")
    check.add_argument("--trace-store", default="data/traces/requests.jsonl")
    check.add_argument("--baseline-window", default="7d")
    check.add_argument("--psi-threshold", type=float, default=0.2)
    check.add_argument("--prometheus", action="store_true")
    check.add_argument("--stress", action="store_true", help="Run synthetic stress drift test")

    args = parser.parse_args(argv)
    store = TraceStore(args.trace_store)
    window_kind: WindowKind = (
        args.baseline_window if args.baseline_window in ("7d", "30d", "all") else "7d"
    )
    service = DriftMonitoringService(
        psi_threshold=args.psi_threshold,
        baseline_window=window_kind,
    )

    if args.stress:
        baseline = [{"input": "hello", "intent": "meta.system", "tier_used": "PLAYBOOK", "cost_dollars": 0.001, "latency_ms": 50.0} for _ in range(100)]
        shifted = [{"input": "x" * 500, "intent": "analyze.data", "tier_used": "FULL_LLM", "cost_dollars": 0.5, "latency_ms": 5000.0} for _ in range(100)]
        service.fit_from_traces(baseline)
        reports = service.check_traces(shifted)
    else:
        window = TraceStore.parse_window(args.window)
        traces = store.query_window(window=window)
        baseline_traces = store.query_window(window=TraceStore.parse_window(args.baseline_window))
        if baseline_traces:
            service.fit_from_traces(baseline_traces)
        elif traces:
            service.fit_from_traces(traces[: max(1, len(traces) // 2)])
        reports = service.check_traces(traces)

    alerts = alerts_from_reports(reports)
    payload = {
        "reports": [r.model_dump() for r in reports],
        "alerts": [a.model_dump() for a in alerts],
    }
    print(json.dumps(payload, indent=2))
    if args.prometheus:
        emit_prometheus(reports)
    raise SystemExit(1 if any(a.severity == "high" for a in alerts) else 0)


if __name__ == "__main__":
    main()
