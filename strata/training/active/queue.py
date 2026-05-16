"""Labeling queue persistence and export."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from strata.training.active.uncertainty import Candidate


@dataclass
class LabeledItem:
    """Labeled training example."""

    id: str
    text: str
    labels: dict[str, Any]
    labelers: list[str] = field(default_factory=list)
    synthetic: bool = False


class LabelingQueue:
    """Persist labeling candidates across CLI sessions."""

    def __init__(self, path: str = "data/active_learning/queue.jsonl") -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def enqueue(self, candidates: list[Candidate]) -> None:
        existing = {item["id"] for item in self._read_raw() if "id" in item}
        with self._path.open("a", encoding="utf-8") as handle:
            for candidate in candidates:
                cid = candidate.trace_id or f"cand-{hash(candidate.text) & 0xFFFF}"
                if cid in existing:
                    continue
                handle.write(
                    json.dumps(
                        {
                            "id": cid,
                            "text": candidate.text,
                            "metadata": asdict(candidate),
                            "labeled": False,
                        },
                    )
                    + "\n",
                )

    def _read_raw(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        return [json.loads(line) for line in self._path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def pending(self) -> list[dict[str, Any]]:
        return [item for item in self._read_raw() if not item.get("labeled")]

    def label_next(self, labels: dict[str, Any], labeler: str = "default") -> LabeledItem | None:
        items = self.pending()
        if not items:
            return None
        item = items[0]
        labeled = LabeledItem(
            id=str(item["id"]),
            text=str(item["text"]),
            labels=labels,
            labelers=[labeler],
        )
        self._mark_labeled(item["id"], labeled)
        return labeled

    def _mark_labeled(self, item_id: str, labeled: LabeledItem) -> None:
        rows = self._read_raw()
        updated: list[dict[str, Any]] = []
        for row in rows:
            if row.get("id") == item_id:
                row["labeled"] = True
                row["labels"] = labeled.labels
                row["labelers"] = labeled.labelers
            updated.append(row)
        self._path.write_text("\n".join(json.dumps(r) for r in updated) + "\n", encoding="utf-8")

    def export(self, output: str) -> int:
        """Export labeled rows to training JSONL."""
        out = Path(output)
        out.parent.mkdir(parents=True, exist_ok=True)
        count = 0
        with out.open("w", encoding="utf-8") as handle:
            for row in self._read_raw():
                if not row.get("labeled"):
                    continue
                labels = row.get("labels", {})
                handle.write(
                    json.dumps(
                        {
                            "input": row["text"],
                            "expected": labels,
                            "synthetic": row.get("synthetic", False),
                        },
                    )
                    + "\n",
                )
                count += 1
        return count
