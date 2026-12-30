from collections.abc import AsyncIterator

from fastapi import BackgroundTasks, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.scheduling import WorkflowScheduler
from app.core.config import Settings
from app.repositories.documents import DocumentRepository
from app.repositories.executions import ExecutionRepository
from app.services.documents import DocumentService
from app.services.executions import ExecutionService
from app.services.storage import FileStorage
from app.services.usage_budget import UsageBudget


async def get_document_service(request: Request) -> AsyncIterator[DocumentService]:
    state = request.app.state
    async with state.session_factory() as session:
        yield DocumentService(
            DocumentRepository(session),
            FileStorage(state.settings.storage_dir),
            _usage_budget(session, state.settings),
            state.settings,
        )


def _usage_budget(session: AsyncSession, settings: Settings) -> UsageBudget:
    return UsageBudget(ExecutionRepository(session), settings.daily_token_budget)


async def get_usage_budget(request: Request) -> AsyncIterator[UsageBudget]:
    async with request.app.state.session_factory() as session:
        yield _usage_budget(session, request.app.state.settings)


async def get_execution_service(request: Request) -> AsyncIterator[ExecutionService]:
    async with request.app.state.session_factory() as session:
        yield ExecutionService(ExecutionRepository(session), request.app.state.checkpointer)


def get_scheduler(request: Request, background: BackgroundTasks) -> WorkflowScheduler:
    return WorkflowScheduler(request, background)
