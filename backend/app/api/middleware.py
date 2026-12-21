import json
import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from app.core.logging import request_id_var

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]

access_logger = logging.getLogger("app.access")
HEALTH_PATH = "/api/health"

REQUEST_ID_HEADER = b"x-request-id"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


def _resolve_request_id(scope: Scope) -> str:
    for name, value in scope["headers"]:
        if name == REQUEST_ID_HEADER:
            candidate = value.decode("latin-1")
            if _VALID_REQUEST_ID.match(candidate):
                return candidate
    return str(uuid.uuid4())


class RequestContextMiddleware:
    """Pure ASGI middleware: assigns the request_id and echoes it in the response."""

    def __init__(self, app: Callable[[Scope, Receive, Send], Awaitable[None]]) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _resolve_request_id(scope)
        token = request_id_var.set(request_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [h for h in message.get("headers", []) if h[0] != REQUEST_ID_HEADER]
                headers.append((REQUEST_ID_HEADER, request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        status_code = 500
        started = time.perf_counter()
        response_started = False
        logged = False

        def log_request(exc_info=None) -> None:
            # Called once: when the response is fully sent (so background tasks the request
            # scheduled are not counted), or on failure.
            nonlocal logged
            if logged:
                return
            logged = True
            duration_ms = round((time.perf_counter() - started) * 1000, 3)
            if exc_info or status_code >= 500:
                level = logging.ERROR
            elif status_code >= 400:
                level = logging.WARNING
            elif scope["path"] == HEALTH_PATH:
                level = logging.DEBUG
            else:
                level = logging.INFO
            client = scope.get("client")
            access_logger.log(
                level,
                "request completed",
                exc_info=exc_info,
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "client_ip": client[0] if client else None,
                },
            )

        async def capture_send(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                status_code = message["status"]
                response_started = True
            await send_with_request_id(message)
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                log_request()

        exc_info = None
        try:
            await self.app(scope, receive, capture_send)
        except Exception as exc:
            exc_info = (type(exc), exc, exc.__traceback__)
            if logged:  # e.g. a background task failed after the response was sent
                access_logger.error(
                    "request failed after the response was sent",
                    exc_info=exc_info,
                    extra={"method": scope["method"], "path": scope["path"]},
                )
            if not response_started:
                await _send_internal_error(send_with_request_id)
            status_code = 500
        finally:
            log_request(exc_info)  # no-op when the response already completed
            request_id_var.reset(token)


async def _send_internal_error(send: Send) -> None:
    body = json.dumps({"detail": "Internal Server Error"}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 500,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
