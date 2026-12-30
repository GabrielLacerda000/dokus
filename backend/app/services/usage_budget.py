"""The Usage budget applied to the Executions on record."""

from app.domain.usage_budget import WINDOW, is_budget_exhausted
from app.repositories.executions import ExecutionRepository


class UsageBudgetExhaustedError(Exception):
    """No new Execution may start for now."""


class UsageBudget:
    def __init__(self, repository: ExecutionRepository, limit: int) -> None:
        self._repository = repository
        self._limit = limit

    async def is_exhausted(self) -> bool:
        return is_budget_exhausted(await self._repository.usage_within(WINDOW), self._limit)

    async def require_available(self) -> None:
        if await self.is_exhausted():
            raise UsageBudgetExhaustedError
