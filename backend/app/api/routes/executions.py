import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_execution_service
from app.api.schemas import ExecutionRead, ExecutionResult
from app.domain.executions.schemas import ExecutionStatus
from app.services.executions import ExecutionService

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
