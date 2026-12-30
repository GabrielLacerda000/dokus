import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.domain.documents.limits import IDEMPOTENCY_KEY_MAX_LENGTH

ONE_ACTIVE_EXECUTION_INDEX = "uq_executions_one_active_per_document"
IDEMPOTENCY_KEY_INDEX = "uq_documents_idempotency_key"
ACTIVE_STATUSES_SQL = "status IN ('pending', 'running', 'awaiting_review')"
# Keep in sync with ExecutionStatus (a test checks it).
STATUSES_CHECK_SQL = (
    "status IN ('pending', 'running', 'awaiting_review', 'completed', 'rejected', 'failed')"
)


class Document(Base):
    """A submitted file. It has no status column: status derives from its latest Execution."""

    __tablename__ = "documents"
    __table_args__ = (
        Index(IDEMPOTENCY_KEY_INDEX, "idempotency_key", unique=True),
        # The order of the Document list.
        Index("ix_documents_newest_first", text("created_at DESC"), "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(100))
    document_type: Mapped[str | None] = mapped_column(String(50))
    # Sent by the client so that a repeated upload creates nothing new.
    idempotency_key: Mapped[str | None] = mapped_column(String(IDEMPOTENCY_KEY_MAX_LENGTH))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Execution(Base):
    __tablename__ = "executions"
    __table_args__ = (
        CheckConstraint(STATUSES_CHECK_SQL, name="ck_executions_status"),
        # A Document has at most one unfinished Execution (also bounds LLM cost per Document).
        Index(
            ONE_ACTIVE_EXECUTION_INDEX,
            "document_id",
            unique=True,
            postgresql_where=text(ACTIVE_STATUSES_SQL),
        ),
        # Serves the lookup of a Document's latest Execution.
        Index(
            "ix_executions_document_latest",
            "document_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
        # Serves the window of the Usage budget.
        Index("ix_executions_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    thread_id: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    extracted_data: Mapped[dict | None] = mapped_column(JSONB)
    validation_errors: Mapped[list | None] = mapped_column(JSONB)
    review_data: Mapped[dict | None] = mapped_column(JSONB)
    final_report: Mapped[dict | None] = mapped_column(JSONB)
    model_usage: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
