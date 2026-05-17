"""Router retraining job — trains triage models from feedback."""

from __future__ import annotations

from typing import Any

from strata.reflection import RouterFeedbackStore
from strata.training.triage.train import run_triage_training


def run(
    feedback_path: str = "data/router_feedback.jsonl",
    *,
    data_paths: list[str] | None = None,
    output: str = "models/triage",
    version: str = "v1",
    target: str = "all",
) -> dict[str, Any]:
    """Train triage classifiers using bootstrap data plus router feedback."""
    store = RouterFeedbackStore(feedback_path)
    entries = store.read_all()
    paths = list(data_paths or ["eval-data/training/triage_bootstrap.jsonl"])
    result = run_triage_training(
        target,  # type: ignore[arg-type]
        data_paths=paths,
        output=output,
        version=version,
        feedback=feedback_path,
        promote=True,
    )
    print(
        f"Router retrain: {len(entries)} feedback entries; "
        f"trained {list(result.models.keys())} -> {output} ({version})",
    )
    return result.to_dict()


if __name__ == "__main__":
    run()
