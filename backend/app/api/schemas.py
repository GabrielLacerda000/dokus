import uuid
from datetime import datetime
from typing import Any, Self

from pydantic import BaseModel, model_validator

from app.domain.executions.schemas import Decision
from app.models import Execution
from app.repositories.documents import DocumentWithStatus


class DocumentPage(BaseModel):
    items: list["DocumentRead"]
    next_cursor: str | None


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


class IssueRead(BaseModel):
    field: str
    reason: str
    extracted_value: Any = None


class ExecutionRead(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    status: str
    document_type: str | None
    issues: list[IssueRead]
    error: str | None
    created_at: datetime
    completed_at: datetime | None

    @classmethod
    def from_execution(cls, execution: Execution, document_type: str | None) -> "ExecutionRead":
        report = execution.final_report or {}
        error = report.get("error")
        return cls(
            id=execution.id,
            document_id=execution.document_id,
            status=execution.status,
            document_type=document_type,
            issues=execution.validation_errors or [],
            error=f"{error['type']}: {error['message']}" if error else None,
            created_at=execution.created_at,
            completed_at=execution.completed_at,
        )


class EvidenceRead(BaseModel):
    field: str
    quote: str
    page: int


class ExecutionResult(BaseModel):
    execution_id: uuid.UUID
    document_id: uuid.UUID
    status: str
    document_type: str | None
    fields: dict[str, Any] | None
    evidence: list[EvidenceRead]
    issues: list[IssueRead]
    summary: str | None
    human_provided_fields: list[str]

    @classmethod
    def from_execution(cls, execution: Execution, document_type: str | None) -> "ExecutionResult":
        report = execution.final_report or {}
        return cls(
            execution_id=execution.id,
            document_id=execution.document_id,
            status=execution.status,
            document_type=document_type,
            fields=execution.extracted_data,
            evidence=report.get("evidence", []),
            issues=execution.validation_errors or [],
            summary=report.get("summary"),
            human_provided_fields=report.get("human_provided_fields", []),
        )


class ReviewRequest(BaseModel):
    """A Decision on an Execution awaiting Review; never raw graph state."""

    decision: Decision
    corrections: dict[str, Any] | None = None

    @model_validator(mode="after")
    def reject_takes_no_corrections(self) -> Self:
        if self.decision == Decision.REJECT and self.corrections:
            raise ValueError("a reject decision accepts no corrections")
        return self
