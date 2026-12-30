import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import BigInteger, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.executions.schemas import ExecutionStatus, transition_status
from app.domain.usage_budget import WindowUsage
from app.models import Document, Execution

# Any constant will do; it only has to be the same for every request that starts an Execution.
BUDGET_LOCK_KEY = 0x646F6B7573  # "dokus"


class ExecutionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, execution_id: uuid.UUID) -> Execution | None:
        return await self._session.get(Execution, execution_id)

    async def get_document(self, document_id: uuid.UUID) -> Document | None:
        return await self._session.get(Document, document_id)

    async def mark_running(self, execution: Execution) -> None:
        execution.status = transition_status(
            ExecutionStatus(execution.status), ExecutionStatus.RUNNING
        )
        await self._session.commit()

    async def complete(
        self,
        execution: Execution,
        document: Document,
        *,
        document_type: str | None,
        extracted_data: dict[str, Any] | None,
        validation_errors: list[dict[str, Any]],
        final_report: dict[str, Any],
        model_usage: dict[str, Any],
    ) -> None:
        execution.status = transition_status(
            ExecutionStatus(execution.status), ExecutionStatus.COMPLETED
        )
        execution.extracted_data = extracted_data
        execution.validation_errors = validation_errors
        execution.final_report = final_report
        execution.model_usage = model_usage
        execution.completed_at = datetime.now(UTC)
        document.document_type = document_type
        await self._session.commit()

    async def await_review(
        self,
        execution: Execution,
        document: Document,
        *,
        document_type: str | None,
        extracted_data: dict[str, Any] | None,
        validation_errors: list[dict[str, Any]],
        model_usage: dict[str, Any],
    ) -> None:
        """Park the Execution for a reviewer; the paused graph state lives in the checkpointer."""
        execution.status = transition_status(
            ExecutionStatus(execution.status), ExecutionStatus.AWAITING_REVIEW
        )
        execution.extracted_data = extracted_data
        execution.validation_errors = validation_errors
        execution.model_usage = model_usage
        document.document_type = document_type
        await self._session.commit()

    async def list_by_status(self, *statuses: ExecutionStatus) -> list[Execution]:
        result = await self._session.scalars(
            select(Execution).where(Execution.status.in_([str(s) for s in statuses]))
        )
        return list(result)

    async def lock_new_executions(self) -> None:
        """Wait for the turn to start an Execution; the turn ends with the transaction."""
        await self._session.execute(select(func.pg_advisory_xact_lock(BUDGET_LOCK_KEY)))

    async def give_up_turn(self) -> None:
        """End the turn without starting an Execution."""
        await self._session.rollback()

    async def usage_within(self, window: timedelta) -> WindowUsage:
        """Tokens recorded and Executions in progress among those created within ``window``."""
        tokens = [
            func.coalesce(Execution.model_usage[key].astext.cast(BigInteger), 0)
            for key in ("input_tokens", "output_tokens")
        ]
        active = [str(ExecutionStatus.PENDING), str(ExecutionStatus.RUNNING)]
        result = await self._session.execute(
            select(
                func.coalesce(func.sum(tokens[0] + tokens[1]), 0),
                func.count().filter(Execution.status.in_(active)),
            ).where(Execution.created_at > func.now() - window)
        )
        recorded, in_progress = result.one()
        return WindowUsage(int(recorded), in_progress)

    async def fail(
        self,
        execution: Execution,
        *,
        error: dict[str, str],
        model_usage: dict[str, Any] | None = None,
    ) -> None:
        execution.status = transition_status(
            ExecutionStatus(execution.status), ExecutionStatus.FAILED
        )
        execution.final_report = {"error": error}
        if model_usage is not None:
            execution.model_usage = model_usage
        execution.completed_at = datetime.now(UTC)
        await self._session.commit()

    async def claim_for_resume(self, execution_id: uuid.UUID, review_data: dict[str, Any]) -> bool:
        """Atomically move ``awaiting_review`` -> ``running``; only one caller can win."""
        transition_status(ExecutionStatus.AWAITING_REVIEW, ExecutionStatus.RUNNING)
        result = await self._session.execute(
            update(Execution)
            .where(
                Execution.id == execution_id,
                Execution.status == str(ExecutionStatus.AWAITING_REVIEW),
            )
            .values(status=str(ExecutionStatus.RUNNING), review_data=review_data)
        )
        await self._session.commit()
        return result.rowcount == 1

    async def return_to_review(self, execution: Execution) -> None:
        """Undo a claim whose resume never finished; the reviewer can submit again."""
        execution.status = transition_status(
            ExecutionStatus(execution.status), ExecutionStatus.AWAITING_REVIEW
        )
        execution.review_data = None
        await self._session.commit()

    async def reject(self, execution: Execution, document: Document) -> None:
        execution.status = transition_status(
            ExecutionStatus(execution.status), ExecutionStatus.REJECTED
        )
        execution.completed_at = datetime.now(UTC)
        await self._session.commit()
