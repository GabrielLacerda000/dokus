from typing import Any

from fastapi import HTTPException

from app.domain.errors import ErrorCode


def refusal(
    status_code: int,
    code: ErrorCode,
    message: str,
    params: dict[str, Any] | None = None,
    **extra: Any,
) -> HTTPException:
    """A deliberate refusal: ``detail`` holds the code, an English message and its parameters."""
    detail = {"code": code, "message": message, "params": params or {}, **extra}
    return HTTPException(status_code=status_code, detail=detail)
