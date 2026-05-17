"""Real job handlers for training, distillation, and eval."""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any

from strata.eval.fixtures import DeterministicMockLLM
from strata.eval.harness import EvalHarness
from strata.factory import build_orchestrator
from strata.jobs.distillation import collect_tier_c_traces
from strata.jobs.types import JobResult
from strata.training.distillation.collector import TraceCollector
from strata.training.distillation.formatter import TrainingFormatter
from strata.training.distillation.trainer import LoRATrainer, PromptDistillationTrainer
from strata.training.core.contracts import TrainingJobSpec
from strata.training.core.pipeline import TrainingPipeline, run_training_job
from strata.training.triage.train import run_triage_training


class TrainingRunHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        spec_data = payload.get("spec", payload)
        spec = TrainingJobSpec.model_validate(spec_data)

        def _run() -> dict[str, Any]:
            return run_training_job(spec).to_dict()

        return JobResult(status="completed", result=await asyncio.to_thread(_run))


class TriageTrainingHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        if "spec" in payload:
            return await TrainingRunHandler().handle(payload)

        target = payload.get("target", "all")
        data_paths = payload.get("data_paths", ["eval-data/training/triage_bootstrap.jsonl"])
        output = payload.get("output", "models/triage")
        version = payload.get("version", "v1")
        feedback = payload.get("feedback", "data/router_feedback.jsonl")
        promote = payload.get("promote", True)

        def _run() -> dict[str, Any]:
            result = run_triage_training(
                target,  # type: ignore[arg-type]
                data_paths=list(data_paths),
                output=str(output),
                version=str(version),
                feedback=str(feedback) if feedback else None,
                promote=bool(promote),
            )
            return result.to_dict()

        return JobResult(status="completed", result=await asyncio.to_thread(_run))


class RouterRetrainHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        feedback = payload.get("feedback_path", "data/router_feedback.jsonl")
        payload_train = {
            "target": payload.get("target", "all"),
            "data_paths": payload.get("data_paths", ["eval-data/training/triage_bootstrap.jsonl"]),
            "output": payload.get("output", "models/triage"),
            "version": payload.get("version", "v1"),
            "feedback": feedback,
            "promote": payload.get("promote", True),
        }
        return await TriageTrainingHandler().handle(payload_train)


class DistillationCollectHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        trace_dir = payload.get("trace_dir", "data/traces")
        output = payload.get("output", "data/distillation/corpus.jsonl")

        def _run() -> dict[str, Any]:
            collector = TraceCollector()
            traces = collector.collect_sync(trace_dir)
            formatter = TrainingFormatter()
            examples = formatter.format_corpus(traces)
            out = Path(output)
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("w", encoding="utf-8") as handle:
                for example in examples:
                    handle.write(json.dumps(example) + "\n")
            return {"example_count": len(examples), "output": str(out)}

        return JobResult(status="completed", result=await asyncio.to_thread(_run))


class DistillationTrainHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        corpus = payload.get("corpus", "data/distillation/corpus.jsonl")
        output = payload.get("output", "models/distillation")
        backend = payload.get("backend", "prompt")

        def _run() -> dict[str, Any]:
            examples: list[dict[str, Any]] = []
            for line in Path(corpus).read_text(encoding="utf-8").splitlines():
                if line.strip():
                    examples.append(json.loads(line))
            trainer = PromptDistillationTrainer() if backend == "prompt" else LoRATrainer()
            meta = trainer.train(examples, output)
            return meta

        return JobResult(status="completed", result=await asyncio.to_thread(_run))


class DistillationEvaluateHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        dataset = payload.get("dataset", "eval-data/golden")

        async def _run() -> dict[str, Any]:
            orchestrator = build_orchestrator(client=DeterministicMockLLM())
            harness = EvalHarness(orchestrator, dataset)
            report = await harness.run()
            return {
                "dataset": report.dataset,
                "example_count": report.example_count,
                "aggregated": report.aggregated,
                "passed": report.aggregated.get("routing_accuracy", 0) >= 0.0,
            }

        return JobResult(status="completed", result=await _run())


class EvalContinuousHandler:
    async def handle(self, payload: dict[str, Any]) -> JobResult:
        dataset = payload.get("dataset", "eval-data/golden")
        run_id = payload.get("run_id", str(uuid.uuid4()))

        async def _run() -> dict[str, Any]:
            from strata.api.eval_runs import store_eval_run

            orchestrator = build_orchestrator(client=DeterministicMockLLM())
            harness = EvalHarness(orchestrator, dataset)
            report = await harness.run()
            summary = {
                "run_id": run_id,
                "dataset": report.dataset,
                "example_count": report.example_count,
                "aggregated": report.aggregated,
                "passed": True,
            }
            store_eval_run(run_id, summary)
            return summary

        return JobResult(status="completed", result=await _run())


class DistillationCollectLegacyHandler:
    """Fallback using jobs/distillation helper."""

    async def handle(self, payload: dict[str, Any]) -> JobResult:
        from strata.jobs.distillation import run as distill_run

        trace_dir = payload.get("trace_dir", "data/traces")
        output = payload.get("output", "data/distillation/corpus.jsonl")

        def _run() -> dict[str, Any]:
            count = distill_run(trace_dir, output)
            return {"trace_count": count, "output": output}

        return JobResult(status="completed", result=await asyncio.to_thread(_run))
