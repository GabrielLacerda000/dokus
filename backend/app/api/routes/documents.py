import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, UploadFile

from app.api.deps import get_document_service
from app.api.schemas import DocumentRead
from app.services.document_parsing import InvalidDocumentError
from app.services.documents import DocumentService
from app.services.executions import run_execution

router = APIRouter(prefix="/documents", tags=["documents"])

Service = Annotated[DocumentService, Depends(get_document_service)]


@router.post("", status_code=202)
async def upload_document(
    file: UploadFile, service: Service, request: Request, background: BackgroundTasks
) -> DocumentRead:
    data = await file.read()
    try:
        row = await service.upload(file.filename or "document", data)
    except InvalidDocumentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    state = request.app.state
    background.add_task(
        run_execution,
        row.latest_execution_id,
        session_factory=state.session_factory,
        settings=state.settings,
        provider=state.llm_provider,
        checkpointer=state.checkpointer,
    )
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
