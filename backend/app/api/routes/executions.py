import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from app.api.deps import get_execution_service
from app.api.schemas import ExecutionRead, ExecutionResult, ReviewRequest
from app.domain.executions.schemas import ExecutionStatus
from app.services.executions import (
    ExecutionNotFoundError,
    ExecutionService,
    InvalidCorrectionsError,
    NotAwaitingReviewError,
    resume_execution,
)

router = APIRouter(prefix="/executions", tags=["executions"])

Service = Annotated[ExecutionService, Depends(get_execution_service)]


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


@router.post("/{execution_id}/review", status_code=202)
async def submit_review(
    execution_id: uuid.UUID,
    body: ReviewRequest,
    service: Service,
    request: Request,
    background: BackgroundTasks,
) -> ExecutionRead:
    state = request.app.state
    try:
        decision = await service.submit_review(
            execution_id, body.decision, body.corrections, checkpointer=state.checkpointer
        )
    except ExecutionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Execution not found") from exc
    except NotAwaitingReviewError as exc:
        raise HTTPException(status_code=409, detail="Execution is not awaiting review") from exc
    except InvalidCorrectionsError as exc:
        issues = [issue.model_dump(mode="json") for issue in exc.issues]
        raise HTTPException(status_code=422, detail={"issues": issues}) from exc
    background.add_task(
        resume_execution,
        execution_id,
        decision,
        session_factory=state.session_factory,
        settings=state.settings,
        provider=state.llm_provider,
        checkpointer=state.checkpointer,
    )
    execution = await service.get(execution_id)
    return ExecutionRead.from_execution(execution, await service.document_type(execution))
