"""FastAPI dependencies and shared utilities."""

from __future__ import annotations

import math
from typing import Any

from fastapi import Query

from strata.api.schemas import PaginatedResponse, PaginationMeta
from strata.config import StrataConfig, load_config
from strata.paths import STRATA_CONFIG_PATH
from strata.factory import build_orchestrator
from strata.jobs.queue import InMemoryQueue
from strata.jobs.registry import JobRegistry, build_default_registry
from strata.jobs.scheduler import JobScheduler, ScheduledJob
from strata.jobs.worker import JobWorker
from strata.jobs.webhooks import WebhookDispatcher
from strata.monitoring.cost_slo.budgets import BudgetTracker
from strata.monitoring.cost_slo.slo import SLOTracker
from strata.monitoring.trace_store import TraceStore
from strata.orchestrator import Orchestrator
from strata.resilience.coordinator import ResilienceCoordinator
from strata.training.core.registry import UnifiedModelRegistry
from strata.training.triage.registry import ModelRegistry

_orchestrator: Orchestrator | None = None
_job_queue = InMemoryQueue()
_job_registry = build_default_registry()
_job_worker = JobWorker(queue=_job_queue, registry=_job_registry, concurrency=2)
_scheduler = JobScheduler(
    queue=_job_queue,
    schedules=[
        ScheduledJob(schedule="0 */6 * * *", job_type="eval.continuous"),
        ScheduledJob(schedule="*/15 * * * *", job_type="drift.check"),
        ScheduledJob(schedule="0 0 * * *", job_type="cleanup.old_traces"),
    ],
)
_webhooks = WebhookDispatcher(max_retries=3, retry_delay_seconds=0.01)
_resilience: ResilienceCoordinator | None = None


def get_orchestrator() -> Orchestrator:
    global _orchestrator, _resilience
    if _orchestrator is None:
        cfg = load_config("config/yaml/strata.yaml")
        raw = cfg.extra.get("resilience", {})
        _resilience = ResilienceCoordinator.from_config(raw if isinstance(raw, dict) else None)
        _orchestrator = build_orchestrator(config=cfg, resilience=_resilience)
    return _orchestrator


def get_resilience() -> ResilienceCoordinator:
    get_orchestrator()
    assert _resilience is not None
    return _resilience


def get_job_queue() -> InMemoryQueue:
    return _job_queue


def get_job_registry() -> JobRegistry:
    return _job_registry


def get_job_worker() -> JobWorker:
    return _job_worker


def get_scheduler() -> JobScheduler:
    return _scheduler


def get_webhook_dispatcher() -> WebhookDispatcher:
    return _webhooks


def get_config() -> StrataConfig:
    return load_config(STRATA_CONFIG_PATH)


def get_trace_store() -> TraceStore:
    cfg = load_config(STRATA_CONFIG_PATH)
    return TraceStore(cfg.trace_store_path)


def get_model_registry() -> ModelRegistry:
    cfg = load_config(STRATA_CONFIG_PATH)
    return ModelRegistry(cfg.triage_model_dir)


def get_unified_registry() -> UnifiedModelRegistry:
    cfg = load_config(STRATA_CONFIG_PATH)
    reg = UnifiedModelRegistry(cfg.training_model_root)
    reg.sync_triage_legacy()
    return reg


def get_budget_tracker() -> BudgetTracker:
    cfg = load_config(STRATA_CONFIG_PATH)
    return BudgetTracker(
        defaults={
            "daily_per_user": cfg.budget_daily_per_user,
            "monthly_per_tenant": cfg.budget_monthly_per_tenant,
        },
        soft_limit_pct=cfg.budget_soft_limit_pct,
        hard_limit_pct=cfg.budget_hard_limit_pct,
    )


def get_slo_tracker() -> SLOTracker:
    return SLOTracker()


def paginate(
    items: list[Any],
    *,
    page: int = 1,
    page_size: int = 50,
    sort: str | None = None,
    filters: dict[str, str] | None = None,
) -> PaginatedResponse:
    """Filter, sort, and paginate a list."""
    working = list(items)
    if filters:
        for key, value in filters.items():
            working = [item for item in working if str(_getitem(item, key, "")) == value]

    reverse = sort.startswith("-") if sort else False
    sort_key = (sort or "-timestamp").lstrip("-")

    def sort_val(item: Any) -> Any:
        return _getitem(item, sort_key, "")

    working.sort(key=sort_val, reverse=reverse)
    total = len(working)
    page_size = max(1, min(page_size, 200))
    page = max(1, page)
    start = (page - 1) * page_size
    page_items = working[start : start + page_size]
    total_pages = max(1, math.ceil(total / page_size))
    return PaginatedResponse(
        items=page_items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        ),
    )


def _getitem(item: Any, key: str, default: Any) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def parse_filter_param(filter_str: str | None) -> dict[str, str]:
    """Parse filter=tier:FULL_LLM,intent:qa.factual."""
    if not filter_str:
        return {}
    result: dict[str, str] = {}
    for part in filter_str.split(","):
        if ":" in part:
            key, value = part.split(":", 1)
            result[key.strip()] = value.strip()
    return result


class ListParams:
    """Common list query parameters."""

    def __init__(
        self,
        page: int = Query(1, ge=1),
        page_size: int = Query(50, ge=1, le=200),
        sort: str | None = Query("-timestamp"),
        filter: str | None = Query(None),
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.sort = sort
        self.filters = parse_filter_param(filter)
