import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_execution_service, get_scheduler
from app.api.errors import refusal
from app.api.scheduling import WorkflowScheduler
from app.api.schemas import (
    ExecutionRead,
    ExecutionResult,
    ReviewRead,
    ReviewRequest,
)
from app.domain.errors import ErrorCode
from app.domain.executions.schemas import ExecutionStatus
from app.services.executions import (
    ExecutionNotFoundError,
    ExecutionService,
    InvalidCorrectionsError,
    NotAwaitingReviewError,
)

router = APIRouter(prefix="/executions", tags=["executions"])

Service = Annotated[ExecutionService, Depends(get_execution_service)]
Scheduler = Annotated[WorkflowScheduler, Depends(get_scheduler)]


def _execution_not_found() -> HTTPException:
    return refusal(404, ErrorCode.EXECUTION_NOT_FOUND, "Execution not found")


def _not_awaiting_review() -> HTTPException:
    return refusal(409, ErrorCode.NOT_AWAITING_REVIEW, "Execution is not awaiting review")


@router.get("/{execution_id}")
async def get_execution(execution_id: uuid.UUID, service: Service) -> ExecutionRead:
    execution = await service.get(execution_id)
    if execution is None:
        raise _execution_not_found()
    return ExecutionRead.from_execution(execution, await service.document_type(execution))


@router.get("/{execution_id}/result")
async def get_execution_result(execution_id: uuid.UUID, service: Service) -> ExecutionResult:
    execution = await service.get(execution_id)
    if execution is None:
        raise _execution_not_found()
    if execution.status != ExecutionStatus.COMPLETED:
        raise refusal(409, ErrorCode.RESULT_NOT_READY, "Execution has no result yet")
    return ExecutionResult.from_execution(execution, await service.document_type(execution))


@router.get("/{execution_id}/review")
async def get_review(execution_id: uuid.UUID, service: Service) -> ReviewRead:
    try:
        execution, state = await service.pending_review(execution_id)
    except ExecutionNotFoundError as exc:
        raise _execution_not_found() from exc
    except NotAwaitingReviewError as exc:
        raise _not_awaiting_review() from exc
    return ReviewRead(
        execution_id=execution.id,
        document_id=execution.document_id,
        document_type=state["document_type"],
        fields=state["extracted_data"] or {},
        evidence=state["evidence"],
        issues=state["validation_errors"],
        pages=state["document_pages"],
    )


@router.post("/{execution_id}/review", status_code=202)
async def submit_review(
    execution_id: uuid.UUID,
    body: ReviewRequest,
    service: Service,
    scheduler: Scheduler,
) -> ExecutionRead:
    try:
        decision = await service.submit_review(
            execution_id, body.decision, body.corrections, body.reason
        )
    except ExecutionNotFoundError as exc:
        raise _execution_not_found() from exc
    except NotAwaitingReviewError as exc:
        raise _not_awaiting_review() from exc
    except InvalidCorrectionsError as exc:
        issues = [issue.model_dump(mode="json") for issue in exc.issues]
        raise refusal(
            422, ErrorCode.INVALID_CORRECTIONS, "The corrections are invalid", issues=issues
        ) from exc
    scheduler.resume(execution_id, decision)
    execution = await service.get(execution_id)
    return ExecutionRead.from_execution(execution, await service.document_type(execution))
