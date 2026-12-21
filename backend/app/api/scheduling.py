"""The single entry point routes use to schedule workflow work as background tasks."""

import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import BackgroundTasks, Request

from app.services.executions import resume_execution, run_execution


class WorkflowScheduler:
    """Schedules ``run_execution`` / ``resume_execution`` with the app's shared resources.

    ``BackgroundTasks`` is not a durable queue: scheduled work is lost if the process dies.
    """

    def __init__(self, request: Request, background: BackgroundTasks) -> None:
        self._state = request.app.state
        self._background = background

    def run(self, execution_id: uuid.UUID) -> None:
        self._background.add_task(self._limited(run_execution), execution_id, **self._resources())

    def resume(self, execution_id: uuid.UUID, decision: dict[str, Any]) -> None:
        self._background.add_task(
            self._limited(resume_execution), execution_id, decision, **self._resources()
        )

    def _limited(self, work: Callable[..., Awaitable[None]]) -> Callable[..., Awaitable[None]]:
        """Wrap ``work`` so at most ``max_concurrent_executions`` run at once; the rest wait."""
        slots = self._state.execution_slots

        async def run_in_slot(*args: Any, **kwargs: Any) -> None:
            async with slots:
                await work(*args, **kwargs)

        return run_in_slot

    def _resources(self) -> dict[str, Any]:
        state = self._state
        return {
            "session_factory": state.session_factory,
            "settings": state.settings,
            "provider": state.llm_provider,
            "checkpointer": state.checkpointer,
        }
