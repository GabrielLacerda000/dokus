"""Heavy synchronous work (PDF parsing, file IO) must not stall the event loop."""

import asyncio
import time

import pytest

from app.services import documents as documents_service
from app.services.document_parsing import parse_document as real_parse_document

pytestmark = pytest.mark.integration

PARSE_SECONDS = 0.6


async def test_health_stays_responsive_while_an_upload_is_being_parsed(client, monkeypatch):
    parse_started: list[float] = []

    def slow_parse(*args, **kwargs):
        parse_started.append(time.perf_counter())
        time.sleep(PARSE_SECONDS)  # stands in for the CPU-bound pypdf parse of a large PDF
        return real_parse_document(*args, **kwargs)

    monkeypatch.setattr(documents_service, "parse_document", slow_parse)

    upload = asyncio.create_task(
        client.post(
            "/api/documents", files={"file": ("a.txt", b"Contrato de servicos.", "text/plain")}
        )
    )
    while not parse_started:
        await asyncio.sleep(0.01)
    health = await client.get("/api/health")
    answered_after = time.perf_counter() - parse_started[0]

    assert health.status_code == 200
    # A blocked loop answers only once the parse is over; a free one answers right away.
    assert answered_after < PARSE_SECONDS / 2
    assert (await upload).status_code == 202
