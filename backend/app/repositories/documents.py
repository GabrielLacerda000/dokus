import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import Document, Execution
from app.models.document import ONE_ACTIVE_EXECUTION_INDEX


class ActiveExecutionError(Exception):
    """The Document already has a pending, running or awaiting_review Execution."""


@dataclass(frozen=True)
class DocumentWithStatus:
    document: Document
    latest_execution_id: uuid.UUID
    status: str


def _with_latest_execution():
    candidate = aliased(Execution)
    latest_id = (
        select(candidate.id)
        .where(candidate.document_id == Document.id)
        .order_by(candidate.created_at.desc(), candidate.id.desc())
        .limit(1)
        .scalar_subquery()
    )
    return select(Document, Execution).join(Execution, Execution.id == latest_id)


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, document: Document, execution: Execution) -> None:
        self._session.add(document)
        await self._session.flush()
        self._session.add(execution)
        await self._session.commit()

    async def add_execution(self, execution: Execution) -> None:
        self._session.add(execution)
        try:
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            if ONE_ACTIVE_EXECUTION_INDEX in str(exc.orig):
                raise ActiveExecutionError from exc
            raise

    async def list(
        self, *, limit: int, after: tuple[datetime, uuid.UUID] | None = None
    ) -> list[DocumentWithStatus]:
        """Newest first (``id`` breaks ties); ``after`` is (created_at, id) of the last row seen."""
        query = _with_latest_execution()
        if after is not None:
            created_at, document_id = after
            query = query.where(
                or_(
                    Document.created_at < created_at,
                    and_(Document.created_at == created_at, Document.id > document_id),
                )
            )
        result = await self._session.execute(
            query.order_by(Document.created_at.desc(), Document.id).limit(limit)
        )
        return [DocumentWithStatus(d, e.id, e.status) for d, e in result.all()]

    async def get(self, document_id: uuid.UUID) -> DocumentWithStatus | None:
        result = await self._session.execute(
            _with_latest_execution().where(Document.id == document_id)
        )
        row = result.first()
        return DocumentWithStatus(row[0], row[1].id, row[1].status) if row else None
