"""Abstract base class for all STRATA processing tiers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from strata.contracts import AgentRequest, TierResponse

T = TypeVar("T")


class TierHandler(ABC, Generic[T]):
    """Base interface shared by ingress, triage, and planner tiers."""

    @abstractmethod
    async def process(self, request: AgentRequest) -> TierResponse[T]:
        """Handle a request at this tier."""
