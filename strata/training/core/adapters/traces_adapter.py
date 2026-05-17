"""Trace and router-feedback data adapter."""

from __future__ import annotations

from pathlib import Path

from strata.training.core.contracts import DataSourceSpec, TrainingSample
from strata.reflection import RouterFeedbackStore
from strata.training.distillation.collector import TraceCollector
from strata.training.triage.data import load_feedback_as_labels


class TracesAdapter:
    def load(self, spec: DataSourceSpec) -> list[TrainingSample]:
        samples: list[TrainingSample] = []
        trace_dir = spec.path or "data/traces"
        if Path(trace_dir).exists():
            collector = TraceCollector()
            traces = collector.collect_sync(trace_dir)
            for idx, trace in enumerate(traces):
                samples.append(
                    TrainingSample(
                        id=f"trace-{idx}",
                        modalities={
                            "text": trace.input_text,
                            "response": trace.response,
                        },
                        labels={
                            "tier": trace.metadata.get("tier_used", trace.metadata.get("tier")),
                        },
                        metadata=trace.metadata,
                        source_uri=trace_dir,
                    ),
                )

        feedback = spec.feedback_path
        if feedback and Path(feedback).exists():
            for idx, ex in enumerate(load_feedback_as_labels(feedback)):
                samples.append(
                    TrainingSample(
                        id=f"feedback-{idx}",
                        modalities={"text": ex.text},
                        labels={"tier": ex.tier} if ex.tier else {},
                        source_uri=feedback,
                    ),
                )

        if spec.limit:
            return samples[: spec.limit]
        return samples
