"""Stub router retraining job — reads feedback log without training."""

from __future__ import annotations

from strata.reflection import RouterFeedbackStore


def run(feedback_path: str = "data/router_feedback.jsonl") -> int:
    """Load router feedback entries and report count (training deferred)."""
    store = RouterFeedbackStore(feedback_path)
    entries = store.read_all()
    print(f"Router retrain stub: {len(entries)} feedback entries loaded")
    return len(entries)


if __name__ == "__main__":
    run()
