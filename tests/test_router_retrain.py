"""Router retrain job tests."""

from __future__ import annotations

import json
from pathlib import Path

from strata.jobs.router_retrain import run


def test_router_retrain_trains(tmp_path: Path) -> None:
    bootstrap = tmp_path / "bootstrap.jsonl"
    rows = []
    intents = ["greeting", "greeting", "qa.factual", "qa.factual", "unknown", "greeting", "qa.factual", "greeting"]
    for i, intent in enumerate(intents):
        rows.append(
            json.dumps(
                {
                    "id": f"ex-{i}",
                    "input": f"question {i}",
                    "expected": {"intent": intent, "complexity": 1 + (i % 3), "risk": "low"},
                },
            ),
        )
    bootstrap.write_text("\n".join(rows) + "\n", encoding="utf-8")
    out = tmp_path / "models"
    result = run(
        feedback_path=str(tmp_path / "missing.jsonl"),
        data_paths=[str(bootstrap)],
        output=str(out),
        version="rt-v1",
        target="intent",
    )
    assert "intent" in result.get("models", result)
