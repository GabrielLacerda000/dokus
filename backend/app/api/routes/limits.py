from fastapi import APIRouter, Request

from app.api.schemas import LimitsRead

router = APIRouter(tags=["limits"])


@router.get("/limits")
async def get_limits(request: Request) -> LimitsRead:
    """The limits an upload is checked against, for the upload screen to state."""
    settings = request.app.state.settings
    return LimitsRead(
        max_bytes=settings.max_upload_bytes, max_characters=settings.max_document_chars
    )
