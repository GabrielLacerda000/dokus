import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_execution_service, get_scheduler
from app.api.scheduling import WorkflowScheduler
from app.api.schemas import (
    ExecutionRead,
    ExecutionResult,
    ReviewRead,
    ReviewRequest,
)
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


@router.get("/{execution_id}")
async def get_execution(execution_id: uuid.UUID, service: Service) -> ExecutionRead:
    execution = await service.get(execution_id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return ExecutionRead.from_execution(execution, await service.document_type(execution))


@router.get("/{execution_id}/result")
async def get_execution_result(execution_id: uuid.UUID, service: Service) -> ExecutionResult:
    execution = await service.get(execution_id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    if execution.status != ExecutionStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Execution has no result yet")
    return ExecutionResult.from_execution(execution, await service.document_type(execution))


@router.get("/{execution_id}/review")
async def get_review(execution_id: uuid.UUID, service: Service) -> ReviewRead:
    try:
        execution, state = await service.pending_review(execution_id)
    except ExecutionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Execution not found") from exc
    except NotAwaitingReviewError as exc:
        raise HTTPException(status_code=409, detail="Execution is not awaiting review") from exc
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
        raise HTTPException(status_code=404, detail="Execution not found") from exc
    except NotAwaitingReviewError as exc:
        raise HTTPException(status_code=409, detail="Execution is not awaiting review") from exc
    except InvalidCorrectionsError as exc:
        issues = [issue.model_dump(mode="json") for issue in exc.issues]
        raise HTTPException(status_code=422, detail={"issues": issues}) from exc
    scheduler.resume(execution_id, decision)
    execution = await service.get(execution_id)
    return ExecutionRead.from_execution(execution, await service.document_type(execution))
