"""The Usage budget: one global, approximate cap on LLM tokens (ADR 0009)."""

from datetime import timedelta

from app.repositories.executions import ExecutionRepository

WINDOW = timedelta(hours=24)
# Stands for what a pending or running Execution will spend, unknown until it stops.
RESERVED_TOKENS_PER_EXECUTION = 10_000


class UsageBudgetExhaustedError(Exception):
    """No new Execution may start for now."""


class UsageBudget:
    def __init__(self, repository: ExecutionRepository, limit: int) -> None:
        self._repository = repository
        self._limit = limit  # 0 turns the budget off

    async def is_exhausted(self) -> bool:
        if not self._limit:
            return False
        recorded, in_progress = await self._repository.usage_within(WINDOW)
        return recorded + in_progress * RESERVED_TOKENS_PER_EXECUTION >= self._limit

    async def require_available(self) -> None:
        if await self.is_exhausted():
            raise UsageBudgetExhaustedError
