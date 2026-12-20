import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.api.deps import get_document_service
from app.api.schemas import DocumentRead
from app.services.document_parsing import InvalidDocumentError
from app.services.documents import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])

Service = Annotated[DocumentService, Depends(get_document_service)]


@router.post("", status_code=202)
async def upload_document(file: UploadFile, service: Service) -> DocumentRead:
    data = await file.read()
    try:
        row = await service.upload(file.filename or "document", data)
    except InvalidDocumentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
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
