import asyncio
import uuid
from datetime import datetime

from app.core.config import Settings
from app.domain.executions.schemas import ExecutionStatus
from app.models import Document, Execution
from app.repositories.documents import (
    DocumentRepository,
    DocumentWithStatus,
    DuplicateIdempotencyKeyError,
)
from app.services.document_parsing import parse_document
from app.services.storage import FileStorage
from app.services.usage_budget import UsageBudget, UsageBudgetExhaustedError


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
        self,
        repository: DocumentRepository,
        storage: FileStorage,
        budget: UsageBudget,
        settings: Settings,
    ) -> None:
        self._budget = budget
        self._repository = repository
        self._storage = storage
        self._max_bytes = settings.max_upload_bytes
        self._max_chars = settings.max_document_chars

    @property
    def max_upload_bytes(self) -> int:
        return self._max_bytes

    async def upload(
        self, filename: str, data: bytes, *, idempotency_key: str | None = None
    ) -> tuple[DocumentWithStatus, bool]:
        """The Document for this submission, and whether this call created it.

        A key already used gives back its Document and writes nothing. Otherwise raises
        ``UsageBudgetExhaustedError``, before anything is saved, when the budget is spent.
        """
        if existing := await self._find_repeat(idempotency_key):
            return existing, False
        try:
            return await self._create(filename, data, idempotency_key)
        except UsageBudgetExhaustedError:
            # A concurrent request with the same key may have just taken what was left.
            if existing := await self._find_repeat(idempotency_key):
                return existing, False
            raise

    async def _find_repeat(self, idempotency_key: str | None) -> DocumentWithStatus | None:
        if idempotency_key is None:
            return None
        return await self._repository.get_by_idempotency_key(idempotency_key)

    async def _create(
        self, filename: str, data: bytes, idempotency_key: str | None
    ) -> tuple[DocumentWithStatus, bool]:
        # Asked again under the lock; asked first so that a spent budget costs no parsing.
        await self._budget.require_available()
        # pypdf and disk IO are synchronous: keep them off the event loop.
        parsed = await asyncio.to_thread(
            parse_document, data, max_bytes=self._max_bytes, max_chars=self._max_chars
        )
        document_id = uuid.uuid4()
        name = await asyncio.to_thread(self._storage.save, document_id, parsed.extension, data)
        document = Document(
            id=document_id,
            filename=filename,
            file_path=name,
            mime_type=parsed.mime_type,
            idempotency_key=idempotency_key,
        )
        execution = _new_execution(document_id)
        try:
            await self._budget.lock_and_require_available()
            await self._repository.add(document, execution)
        except DuplicateIdempotencyKeyError:
            # A concurrent request with the same key committed first.
            await asyncio.to_thread(self._storage.delete, name)
            return await self._repository.get_by_idempotency_key(idempotency_key), False
        except Exception:
            await asyncio.to_thread(self._storage.delete, name)
            raise
        return DocumentWithStatus(document, execution.id, execution.status), True

    async def reprocess(self, document_id: uuid.UUID) -> Execution | None:
        """Start a new pending Execution of an existing Document (None if it does not exist).

        Raises ``ActiveExecutionError`` if the Document already has an unfinished Execution,
        ``UsageBudgetExhaustedError`` when the budget is spent and ``InvalidDocumentError`` when
        the stored file no longer passes the upload checks (the limits may have been lowered).
        """
        row = await self._repository.get(document_id)
        if row is None:
            return None
        await self._budget.require_available()
        await self._check_stored_file(row.document.file_path)
        execution = _new_execution(document_id)
        await self._budget.lock_and_require_available()
        await self._repository.add_execution(execution)
        return execution

    async def _check_stored_file(self, name: str) -> None:
        try:
            data = await asyncio.to_thread(self._storage.read, name)
        except OSError:
            return  # a lost file fails the Execution, which records it
        await asyncio.to_thread(
            parse_document, data, max_bytes=self._max_bytes, max_chars=self._max_chars
        )

    async def list(
        self, *, limit: int, after: tuple[datetime, uuid.UUID] | None = None
    ) -> tuple[list[DocumentWithStatus], bool]:
        """One page of Documents and whether more follow."""
        rows = await self._repository.list(limit=limit + 1, after=after)
        return rows[:limit], len(rows) > limit

    async def get(self, document_id: uuid.UUID) -> DocumentWithStatus | None:
        return await self._repository.get(document_id)
