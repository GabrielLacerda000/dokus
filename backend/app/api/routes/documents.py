import base64
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, UploadFile

from app.api.deps import get_document_service, get_scheduler
from app.api.errors import refusal
from app.api.scheduling import WorkflowScheduler
from app.api.schemas import DocumentPage, DocumentRead, ExecutionRead
from app.domain.documents.limits import IDEMPOTENCY_KEY_MAX_LENGTH
from app.domain.errors import ErrorCode
from app.repositories.documents import ActiveExecutionError
from app.services.document_parsing import InvalidDocumentError, file_too_large
from app.services.documents import DocumentService
from app.services.usage_budget import UsageBudgetExhaustedError

READ_CHUNK_BYTES = 64 * 1024
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


def _refused_file(exc: InvalidDocumentError) -> HTTPException:
    return refusal(exc.status_code, exc.code, exc.message, exc.params)


def _budget_exhausted() -> HTTPException:
    return refusal(
        429,
        ErrorCode.USAGE_BUDGET_EXHAUSTED,
        "The daily usage budget is exhausted; try again later",
    )


def _document_not_found() -> HTTPException:
    return refusal(404, ErrorCode.DOCUMENT_NOT_FOUND, "Document not found")


async def read_limited(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks and give up with 413 as soon as it exceeds ``max_bytes``."""
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(READ_CHUNK_BYTES):
        total += len(chunk)
        if total > max_bytes:
            raise _refused_file(file_too_large(max_bytes))
        chunks.append(chunk)
    return b"".join(chunks)


router = APIRouter(prefix="/documents", tags=["documents"])

Service = Annotated[DocumentService, Depends(get_document_service)]
Scheduler = Annotated[WorkflowScheduler, Depends(get_scheduler)]


@router.post("", status_code=202)
async def upload_document(
    file: UploadFile,
    service: Service,
    scheduler: Scheduler,
    idempotency_key: Annotated[
        str | None, Header(min_length=1, max_length=IDEMPOTENCY_KEY_MAX_LENGTH)
    ] = None,
) -> DocumentRead:
    """Sending the same ``Idempotency-Key`` again returns the Document it already created."""
    data = await read_limited(file, service.max_upload_bytes)
    try:
        row, created = await service.upload(
            file.filename or "document", data, idempotency_key=idempotency_key
        )
    except InvalidDocumentError as exc:
        raise _refused_file(exc) from exc
    except UsageBudgetExhaustedError as exc:
        raise _budget_exhausted() from exc
    if created:
        scheduler.run(row.latest_execution_id)
    return DocumentRead.from_row(row)


def _encode_cursor(row: DocumentRead) -> str:
    raw = f"{row.created_at.isoformat()}|{row.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        created_at, document_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(created_at), uuid.UUID(document_id)
    except ValueError as exc:
        raise refusal(422, ErrorCode.INVALID_CURSOR, "Invalid cursor") from exc


@router.get("")
async def list_documents(
    service: Service,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: str | None = None,
) -> DocumentPage:
    after = _decode_cursor(cursor) if cursor else None
    rows, has_more = await service.list(limit=limit, after=after)
    items = [DocumentRead.from_row(row) for row in rows]
    return DocumentPage(items=items, next_cursor=_encode_cursor(items[-1]) if has_more else None)


@router.get("/{document_id}")
async def get_document(document_id: uuid.UUID, service: Service) -> DocumentRead:
    row = await service.get(document_id)
    if row is None:
        raise _document_not_found()
    return DocumentRead.from_row(row)


@router.post("/{document_id}/executions", status_code=202)
async def reprocess_document(
    document_id: uuid.UUID, service: Service, scheduler: Scheduler
) -> ExecutionRead:
    try:
        execution = await service.reprocess(document_id)
    except InvalidDocumentError as exc:
        raise _refused_file(exc) from exc
    except UsageBudgetExhaustedError as exc:
        raise _budget_exhausted() from exc
    except ActiveExecutionError as exc:
        raise refusal(
            409,
            ErrorCode.EXECUTION_IN_PROGRESS,
            "The document already has an execution in progress",
        ) from exc
    if execution is None:
        raise _document_not_found()
    scheduler.run(execution.id)
    return ExecutionRead.from_execution(execution, None)
