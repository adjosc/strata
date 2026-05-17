"""Training job API endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from strata.api.deps import get_job_queue
from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, require_editor
from strata.auth.identity import Principal
from strata.jobs.queue import InMemoryQueue, Job, JobStatus
from strata.training.core.adapters import infer_adapter
from strata.training.core.contracts import ColumnMap, DataSourceSpec, TrainingJobSpec
from strata.training.core.pipeline import TrainingPipeline

router = APIRouter(prefix="/api/training", tags=["training"])


class DataSourceBody(BaseModel):
    type: Literal["jsonl", "csv", "traces", "huggingface", "file_bundle"]
    path: str | None = None
    dataset_id: str | None = None
    split: str = "train"
    column_map: ColumnMap = Field(default_factory=ColumnMap)
    feedback_path: str | None = None
    limit: int | None = None


class TrainingJobBody(BaseModel):
    family: Literal["triage", "distillation", "embedding"] = "triage"
    model_name: str = "all"
    data_sources: list[DataSourceBody] = Field(default_factory=list)
    version: str = "v1"
    output_root: str | None = None
    promote: bool = True
    dedupe: bool = True
    feedback_path: str | None = "data/router_feedback.jsonl"
    hyperparams: dict[str, Any] = Field(default_factory=dict)


class TriageTrainingBody(BaseModel):
    targets: list[Literal["intent", "complexity", "risk", "all"]] = Field(default=["all"])
    data_sources: list[DataSourceBody] | None = None
    data_paths: list[str] | None = None
    version: str = "v1"
    output: str | None = None
    feedback: str | None = "data/router_feedback.jsonl"
    promote: bool = True


def _body_to_spec(body: TrainingJobBody) -> TrainingJobSpec:
    from strata.api.deps import get_config

    cfg = get_config()
    sources = [DataSourceSpec.model_validate(s.model_dump()) for s in body.data_sources]
    return TrainingJobSpec(
        family=body.family,
        model_name=body.model_name,
        data_sources=sources,
        version=body.version,
        output_root=body.output_root or cfg.training_model_root,
        promote=body.promote,
        dedupe=body.dedupe,
        feedback_path=body.feedback_path,
        hyperparams=body.hyperparams,
    )


@router.get("/adapters")
async def list_adapters(principal: Principal = Depends(require_editor)) -> JsonDict:
    return {
        "adapters": [
            {"type": "jsonl", "example": {"type": "jsonl", "path": "data.jsonl"}},
            {"type": "csv", "example": {"type": "csv", "path": "data.csv", "column_map": {"text": "question", "intent": "label"}}},
            {"type": "traces", "example": {"type": "traces", "path": "data/traces"}},
            {"type": "huggingface", "example": {"type": "huggingface", "dataset_id": "org/name", "split": "train"}},
            {"type": "file_bundle", "example": {"type": "file_bundle", "path": "data/files/"}},
        ],
    }


@router.post("/validate")
async def validate_training(
    body: TrainingJobBody,
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    spec = _body_to_spec(body)
    report = TrainingPipeline().validate(spec)
    return report.model_dump()


@router.post("/jobs")
async def enqueue_training_job(
    body: TrainingJobBody,
    principal: Principal = Depends(require_editor),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    spec = _body_to_spec(body)
    job = Job(
        job_type="training.run",
        payload={"spec": spec.model_dump()},
    )
    job_id = await queue.enqueue(job)
    get_audit_logger().log_principal(
        principal,
        "enqueue_training",
        resource={"job_id": job_id, "family": spec.family, "model_name": spec.model_name},
    )
    return {"job_id": job_id, "status": JobStatus.PENDING, "job_type": "training.run"}


@router.post("/triage")
async def enqueue_triage_training(
    body: TriageTrainingBody,
    principal: Principal = Depends(require_editor),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    from strata.api.deps import get_config

    cfg = get_config()
    sources: list[DataSourceSpec] = []
    if body.data_sources:
        sources = [DataSourceSpec.model_validate(s.model_dump()) for s in body.data_sources]
    elif body.data_paths:
        sources = [DataSourceSpec(type="jsonl", path=p) for p in body.data_paths]
    else:
        sources = [DataSourceSpec(type="jsonl", path="eval-data/training/triage_bootstrap.jsonl")]
    target = body.targets[0] if len(body.targets) == 1 else "all"
    if "all" in body.targets:
        target = "all"
    spec = TrainingJobSpec(
        family="triage",
        model_name=target,
        data_sources=sources,
        version=body.version,
        output_root=body.output or cfg.triage_model_dir,
        promote=body.promote,
        feedback_path=body.feedback,
    )
    job = Job(job_type="training.triage", payload={"spec": spec.model_dump()})
    job_id = await queue.enqueue(job)
    get_audit_logger().log_principal(
        principal,
        "enqueue_triage_training",
        resource={"job_id": job_id, "target": target, "version": body.version},
    )
    return {"job_id": job_id, "status": JobStatus.PENDING, "job_type": "training.triage"}


@router.get("/jobs/{job_id}")
async def get_training_job(
    job_id: str,
    principal: Principal = Depends(require_editor),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    job = await queue.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job": {
            "id": job.id,
            "job_type": job.job_type,
            "status": job.status,
            "result": job.result,
            "error": job.error,
            "attempts": job.attempts,
            "created_at": job.created_at,
            "completed_at": job.completed_at,
        },
    }


@router.post("/infer-source")
async def infer_data_source(
    body: dict[str, str],
    principal: Principal = Depends(require_editor),
) -> JsonDict:
    path = body.get("path_or_uri", "")
    if not path:
        raise HTTPException(status_code=400, detail="path_or_uri required")
    try:
        spec = infer_adapter(path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"spec": spec.model_dump()}
