from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_usage_budget
from app.api.schemas import LimitsRead
from app.services.usage_budget import UsageBudget

router = APIRouter(tags=["limits"])


@router.get("/limits")
async def get_limits(
    request: Request, budget: Annotated[UsageBudget, Depends(get_usage_budget)]
) -> LimitsRead:
    """The limits an upload is checked against, for the upload screen to state."""
    settings = request.app.state.settings
    return LimitsRead(
        max_bytes=settings.max_upload_bytes,
        max_characters=settings.max_document_chars,
        budget_exhausted=await budget.is_exhausted(),
    )
