from collections.abc import AsyncIterator

from fastapi import Request

from app.repositories.documents import DocumentRepository
from app.repositories.executions import ExecutionRepository
from app.services.documents import DocumentService
from app.services.executions import ExecutionService
from app.services.storage import FileStorage


async def get_document_service(request: Request) -> AsyncIterator[DocumentService]:
    state = request.app.state
    async with state.session_factory() as session:
        yield DocumentService(
            DocumentRepository(session), FileStorage(state.settings.storage_dir), state.settings
        )


async def get_execution_service(request: Request) -> AsyncIterator[ExecutionService]:
    async with request.app.state.session_factory() as session:
        yield ExecutionService(ExecutionRepository(session))
