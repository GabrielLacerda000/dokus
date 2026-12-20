import uuid
from datetime import datetime

from pydantic import BaseModel

from app.repositories.documents import DocumentWithStatus


class DocumentRead(BaseModel):
    id: uuid.UUID
    filename: str
    mime_type: str
    document_type: str | None
    status: str
    execution_id: uuid.UUID
    created_at: datetime

    @classmethod
    def from_row(cls, row: DocumentWithStatus) -> "DocumentRead":
        document = row.document
        return cls(
            id=document.id,
            filename=document.filename,
            mime_type=document.mime_type,
            document_type=document.document_type,
            status=row.status,
            execution_id=row.latest_execution_id,
            created_at=document.created_at,
        )
