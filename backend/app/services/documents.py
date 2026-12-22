import asyncio
import uuid
from datetime import datetime
from pathlib import Path

from app.core.config import Settings
from app.domain.executions.schemas import ExecutionStatus
from app.models import Document, Execution
from app.repositories.documents import DocumentRepository, DocumentWithStatus
from app.services.document_parsing import parse_document
from app.services.storage import FileStorage


def _new_execution(document_id: uuid.UUID) -> Execution:
    execution_id = uuid.uuid4()
    return Execution(
        id=execution_id,
        document_id=document_id,
        thread_id=str(execution_id),  # the checkpointer thread is the Execution id
        status=ExecutionStatus.PENDING,
    )


class DocumentService:
    def __init__(
        self, repository: DocumentRepository, storage: FileStorage, settings: Settings
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._max_bytes = settings.max_upload_bytes
        self._max_chars = settings.max_document_chars

    @property
    def max_upload_bytes(self) -> int:
        return self._max_bytes

    async def upload(self, filename: str, data: bytes) -> DocumentWithStatus:
        # pypdf and disk IO are synchronous: keep them off the event loop.
        parsed = await asyncio.to_thread(
            parse_document, data, max_bytes=self._max_bytes, max_chars=self._max_chars
        )
        document_id = uuid.uuid4()
        path = await asyncio.to_thread(self._storage.save, document_id, parsed.extension, data)
        document = Document(
            id=document_id,
            filename=filename,
            file_path=str(path),
            mime_type=parsed.mime_type,
        )
        execution = _new_execution(document_id)
        try:
            await self._repository.add(document, execution)
        except Exception:
            await asyncio.to_thread(Path(path).unlink, missing_ok=True)
            raise
        return DocumentWithStatus(document, execution.id, execution.status)

    async def reprocess(self, document_id: uuid.UUID) -> Execution | None:
        """Start a new pending Execution of an existing Document (None if it does not exist).

        Raises ``ActiveExecutionError`` if the Document already has an unfinished Execution.
        """
        if await self._repository.get(document_id) is None:
            return None
        execution = _new_execution(document_id)
        await self._repository.add_execution(execution)
        return execution

    async def list(
        self, *, limit: int, after: tuple[datetime, uuid.UUID] | None = None
    ) -> tuple[list[DocumentWithStatus], bool]:
        """One page of Documents and whether more follow."""
        rows = await self._repository.list(limit=limit + 1, after=after)
        return rows[:limit], len(rows) > limit

    async def get(self, document_id: uuid.UUID) -> DocumentWithStatus | None:
        return await self._repository.get(document_id)
