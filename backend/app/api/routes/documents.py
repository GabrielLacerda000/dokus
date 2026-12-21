import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.api.deps import get_document_service, get_scheduler
from app.api.scheduling import WorkflowScheduler
from app.api.schemas import DocumentRead, ExecutionRead
from app.repositories.documents import ActiveExecutionError
from app.services.document_parsing import InvalidDocumentError, file_too_large
from app.services.documents import DocumentService

READ_CHUNK_BYTES = 64 * 1024


async def read_limited(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks and give up with 413 as soon as it exceeds ``max_bytes``."""
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(READ_CHUNK_BYTES):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=file_too_large(max_bytes).message)
        chunks.append(chunk)
    return b"".join(chunks)


router = APIRouter(prefix="/documents", tags=["documents"])

Service = Annotated[DocumentService, Depends(get_document_service)]
Scheduler = Annotated[WorkflowScheduler, Depends(get_scheduler)]


@router.post("", status_code=202)
async def upload_document(file: UploadFile, service: Service, scheduler: Scheduler) -> DocumentRead:
    data = await read_limited(file, service.max_upload_bytes)
    try:
        row = await service.upload(file.filename or "document", data)
    except InvalidDocumentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    scheduler.run(row.latest_execution_id)
    return DocumentRead.from_row(row)


@router.get("")
async def list_documents(service: Service) -> list[DocumentRead]:
    return [DocumentRead.from_row(row) for row in await service.list()]


@router.get("/{document_id}")
async def get_document(document_id: uuid.UUID, service: Service) -> DocumentRead:
    row = await service.get(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentRead.from_row(row)


@router.post("/{document_id}/executions", status_code=202)
async def reprocess_document(
    document_id: uuid.UUID, service: Service, scheduler: Scheduler
) -> ExecutionRead:
    try:
        execution = await service.reprocess(document_id)
    except ActiveExecutionError as exc:
        raise HTTPException(
            status_code=409, detail="The document already has an execution in progress"
        ) from exc
    if execution is None:
        raise HTTPException(status_code=404, detail="Document not found")
    scheduler.run(execution.id)
    return ExecutionRead.from_execution(execution, None)
