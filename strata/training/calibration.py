"""Confidence calibration for triage classifiers."""

from __future__ import annotations

import enum
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from strata.eval.metrics import brier_score, ece, mce


class CalibrationMethod(enum.Enum):
    NONE = "none"
    PLATT = "platt"
    ISOTONIC = "isotonic"
    TEMPERATURE = "temperature"


@dataclass
class DiagramData:
    """Reliability diagram bin data."""

    bin_edges: list[float] = field(default_factory=list)
    bin_accuracy: list[float] = field(default_factory=list)
    bin_confidence: list[float] = field(default_factory=list)
    bin_counts: list[int] = field(default_factory=list)


@dataclass
class CalibrationReport:
    """Summary of calibration quality."""

    ece: float
    mce: float
    brier_score: float
    reliability_data: DiagramData
    method_used: CalibrationMethod


class Calibrator:
    """Fit and apply probability calibration."""

    def __init__(self, method: CalibrationMethod = CalibrationMethod.PLATT) -> None:
        self.method = method
        self._model: Any = None

    def fit(self, raw_scores: list[float], true_labels: list[float], method: CalibrationMethod | None = None) -> None:
        """Fit calibrator on validation scores."""
        chosen = method or self.method
        if chosen == CalibrationMethod.NONE:
            self._model = None
            return
        try:
            import numpy as np
            from sklearn.isotonic import IsotonicRegression
            from sklearn.linear_model import LogisticRegression
        except ImportError as exc:
            msg = "scikit-learn required for calibration"
            raise ImportError(msg) from exc

        scores = np.array(raw_scores).reshape(-1, 1)
        labels = np.array(true_labels)
        if chosen == CalibrationMethod.PLATT:
            self._model = LogisticRegression(max_iter=1000)
            self._model.fit(scores, labels)
        elif chosen == CalibrationMethod.ISOTONIC:
            self._model = IsotonicRegression(out_of_bounds="clip")
            self._model.fit(raw_scores, labels)
        elif chosen == CalibrationMethod.TEMPERATURE:
            temperature = max(0.1, float(np.std(raw_scores) or 1.0))
            self._model = {"temperature": temperature, "mode": "logit"}
        self.method = chosen

    def transform(self, raw_scores: list[float]) -> list[float]:
        """Apply calibration to raw scores."""
        if self._model is None:
            return raw_scores
        if self.method == CalibrationMethod.TEMPERATURE:
            import math

            temp = float(self._model["temperature"])
            return [
                max(0.0, min(1.0, 1.0 / (1.0 + math.exp(-(score / temp)))))
                for score in raw_scores
            ]
        import numpy as np

        scores = np.array(raw_scores).reshape(-1, 1)
        if self.method == CalibrationMethod.ISOTONIC:
            calibrated = self._model.predict(raw_scores)
            return [float(max(0.0, min(1.0, v))) for v in calibrated]
        proba = self._model.predict_proba(scores)[:, -1]
        return [float(max(0.0, min(1.0, v))) for v in proba]

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {"method": self.method.value}
        if self._model is not None:
            from strata.training.serialize import dumps_model

            payload["model_hex"] = dumps_model(self._model)
        target.write_text(json.dumps(payload), encoding="utf-8")

    def load(self, path: str | Path) -> None:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        self.method = CalibrationMethod(payload.get("method", "platt"))
        hex_data = payload.get("model_hex")
        if hex_data:
            from strata.training.serialize import loads_model

            self._model = loads_model(hex_data)
        elif self.method == CalibrationMethod.TEMPERATURE:
            self._model = {"temperature": float(payload.get("temperature", 1.0))}
        else:
            self._model = None


class ReliabilityDiagram:
    """Reliability diagram computation and plotting."""

    @staticmethod
    def compute(confidences: list[float], correctness: list[float], n_bins: int = 10) -> DiagramData:
        if not confidences:
            return DiagramData()
        bins: list[list[tuple[float, float]]] = [[] for _ in range(n_bins)]
        for confidence, correct in zip(confidences, correctness, strict=True):
            index = min(n_bins - 1, int(confidence * n_bins))
            bins[index].append((confidence, correct))
        edges = [i / n_bins for i in range(n_bins + 1)]
        acc: list[float] = []
        bin_conf: list[float] = []
        counts: list[int] = []
        for bucket in bins:
            if not bucket:
                acc.append(0.0)
                bin_conf.append(0.0)
                counts.append(0)
                continue
            acc.append(sum(c for _, c in bucket) / len(bucket))
            bin_conf.append(sum(c for c, _ in bucket) / len(bucket))
            counts.append(len(bucket))
        return DiagramData(bin_edges=edges, bin_accuracy=acc, bin_confidence=bin_conf, bin_counts=counts)

    @staticmethod
    def ascii_plot(diagram: DiagramData, width: int = 40) -> str:
        lines = ["Reliability diagram (ASCII)"]
        for idx, count in enumerate(diagram.bin_counts):
            if count == 0:
                continue
            acc = diagram.bin_accuracy[idx]
            conf = diagram.bin_confidence[idx]
            bar = "#" * int(acc * width)
            lines.append(f"bin {idx}: conf={conf:.2f} acc={acc:.2f} n={count} {bar}")
        return "\n".join(lines)

    @staticmethod
    def plot(diagram: DiagramData, output_path: str | Path) -> None:
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            Path(output_path).write_text(ReliabilityDiagram.ascii_plot(diagram), encoding="utf-8")
            return
        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1], linestyle="--", color="gray")
        ax.bar(
            range(len(diagram.bin_confidence)),
            diagram.bin_accuracy,
            alpha=0.6,
            label="accuracy",
        )
        ax.set_xlabel("bin")
        ax.set_ylabel("accuracy")
        fig.savefig(output_path)
        plt.close(fig)


def calibration_report(
    confidences: list[float],
    correctness: list[float],
    *,
    method: CalibrationMethod = CalibrationMethod.PLATT,
    n_bins: int = 10,
) -> CalibrationReport:
    """Build a calibration report from scores and labels."""
    diagram = ReliabilityDiagram.compute(confidences, correctness, n_bins=n_bins)
    return CalibrationReport(
        ece=ece(confidences, correctness, n_bins=n_bins),
        mce=mce(confidences, correctness, n_bins=n_bins),
        brier_score=brier_score(confidences, correctness),
        reliability_data=diagram,
        method_used=method,
    )


def run_calibration_check(
    model_path: str,
    traffic_path: str,
    *,
    ece_threshold: float = 0.05,
) -> bool:
    """Verify ECE on traffic sample; return False if above threshold."""
    scores: list[float] = []
    labels: list[float] = []
    for line in Path(traffic_path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        scores.append(float(row.get("confidence", 0.5)))
        labels.append(float(row.get("correct", 0.0)))
    report = calibration_report(scores, labels)
    return report.ece <= ece_threshold


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(prog="strata.training.calibration")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Run calibration check on traffic")
    check.add_argument("model_path")
    check.add_argument("--traffic", default="data/calibration_traffic.jsonl")
    check.add_argument("--threshold", type=float, default=0.05)

    retrain = sub.add_parser("retrain", help="Refit calibrator")
    retrain.add_argument("model_path")
    retrain.add_argument("--data", required=True)
    retrain.add_argument("--method", default="isotonic", choices=[m.value for m in CalibrationMethod])

    args = parser.parse_args(argv)
    if args.command == "check":
        ok = run_calibration_check(args.model_path, args.traffic, ece_threshold=args.threshold)
        print("PASS" if ok else "FAIL")
        raise SystemExit(0 if ok else 1)
    if args.command == "retrain":
        scores: list[float] = []
        labels: list[float] = []
        for line in Path(args.data).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                scores.append(float(row["score"]))
                labels.append(float(row["label"]))
        calibrator = Calibrator(CalibrationMethod(args.method))
        calibrator.fit(scores, labels)
        calibrator.save(Path(args.model_path) / "calibrator.json")
        print(f"Wrote calibrator to {args.model_path}")


if __name__ == "__main__":
    main()
