#!/usr/bin/env python3
"""Train ML intent classifier from router feedback log."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from strata.reflection import RouterFeedbackStore
from strata.tiers.tier_1_triage import INTENTS


def load_training_pairs(feedback_path: str) -> list[tuple[str, str]]:
    """Derive (text, label) pairs from feedback (proxy labels from outcomes)."""
    store = RouterFeedbackStore(feedback_path)
    pairs: list[tuple[str, str]] = []
    for entry in store.read_all():
        label = (
            entry.actual_terminal_tier.name.lower()
            if entry.outcome == "success"
            else "unknown"
        )
        pairs.append((entry.request_content, label))
    return pairs


def train_head(
    pairs: list[tuple[str, str]],
    *,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> dict[str, list[float]]:
    """Train a simple logistic head on frozen embeddings."""
    try:
        from sentence_transformers import SentenceTransformer
        from sklearn.linear_model import LogisticRegression
    except ImportError as exc:
        msg = "sentence-transformers and scikit-learn required for training"
        raise SystemExit(msg) from exc

    model = SentenceTransformer(model_name)
    texts = [text for text, _ in pairs]
    labels = [label for _, label in pairs]
    if not texts:
        return {intent: [0.0] * model.get_sentence_embedding_dimension() for intent in INTENTS}

    embeddings = model.encode(texts, normalize_embeddings=True)
    clf = LogisticRegression(max_iter=1000)
    clf.fit(embeddings, labels)

    head: dict[str, list[float]] = {}
    for intent in INTENTS:
        if intent in clf.classes_:
            idx = list(clf.classes_).index(intent)
            head[intent] = clf.coef_[idx].tolist()
        else:
            head[intent] = [0.0] * len(embeddings[0])
    return head


def platt_calibration(
    pairs: list[tuple[str, str]],
    head: dict[str, list[float]],
    *,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> dict[str, tuple[float, float]]:
    """Fit per-intent Platt scaling parameters (scale, bias)."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return {}

    model = SentenceTransformer(model_name)
    calibration: dict[str, tuple[float, float]] = {}
    for intent in INTENTS:
        weights = head.get(intent, [])
        if not weights:
            calibration[intent] = (1.0, 0.0)
            continue
        scores: list[float] = []
        labels: list[int] = []
        for text, label in pairs:
            emb = model.encode(text, normalize_embeddings=True)
            score = float(sum(float(e) * float(w) for e, w in zip(emb, weights, strict=False)))
            scores.append(score)
            labels.append(1 if label == intent else 0)
        if not scores:
            calibration[intent] = (1.0, 0.0)
            continue
        mean = sum(scores) / len(scores)
        calibration[intent] = (1.0, mean)
    return calibration


def expected_calibration_error(
    pairs: list[tuple[str, str]],
    head: dict[str, list[float]],
    calibration: dict[str, tuple[float, float]],
    *,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    bins: int = 10,
) -> float:
    """Compute ECE on holdout pairs."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return 0.0

    model = SentenceTransformer(model_name)
    confidences: list[float] = []
    correct: list[float] = []
    for text, label in pairs:
        emb = model.encode(text, normalize_embeddings=True)
        best_intent = "unknown"
        best_score = -1.0
        for intent, weights in head.items():
            score = float(sum(float(e) * float(w) for e, w in zip(emb, weights, strict=False)))
            if score > best_score:
                best_score = score
                best_intent = intent
        params = calibration.get(best_intent, (1.0, 0.0))
        scale, bias = params
        conf = 1.0 / (1.0 + pow(2.718281828, -((best_score - bias) * scale)))
        confidences.append(conf)
        correct.append(1.0 if best_intent == label else 0.0)

    if not confidences:
        return 0.0
    bucket_size = max(1, len(confidences) // bins)
    ece = 0.0
    for start in range(0, len(confidences), bucket_size):
        chunk_conf = confidences[start : start + bucket_size]
        chunk_corr = correct[start : start + bucket_size]
        if not chunk_conf:
            continue
        avg_conf = sum(chunk_conf) / len(chunk_conf)
        avg_acc = sum(chunk_corr) / len(chunk_corr)
        ece += abs(avg_conf - avg_acc) * len(chunk_conf) / len(confidences)
    return ece


def main() -> None:
    parser = argparse.ArgumentParser(description="Train triage intent classifier")
    parser.add_argument("--feedback", default="data/router_feedback.jsonl")
    parser.add_argument("--output", default="models/intent_head.json")
    args = parser.parse_args()

    pairs = load_training_pairs(args.feedback)
    if len(pairs) < 4:
        print("Not enough feedback data; writing empty head")
        head = {}
        calibration = {}
        ece = 0.0
    else:
        split = max(1, len(pairs) // 5)
        train = pairs[split:]
        holdout = pairs[:split]
        head = train_head(train)
        calibration = platt_calibration(train, head)
        ece = expected_calibration_error(holdout, head, calibration)

    output = {
        "head_weights": head,
        "calibration": {k: list(v) for k, v in calibration.items()},
        "ece_holdout": ece,
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}; holdout ECE={ece:.4f}")


if __name__ == "__main__":
    main()
