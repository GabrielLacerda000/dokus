import logging
import re
import uuid

import pytest

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


async def test_generates_request_id_when_header_absent(make_client):
    async with make_client() as client:
        response = await client.get("/api/health")

    assert UUID_RE.match(response.headers["X-Request-ID"])


async def test_echoes_valid_incoming_request_id(make_client):
    async with make_client() as client:
        response = await client.get("/api/health", headers={"X-Request-ID": "abc-123_DEF.9"})

    assert response.headers["X-Request-ID"] == "abc-123_DEF.9"


@pytest.mark.parametrize("bad", ["has space", "semi;colon", "x" * 129, "new\tline"])
async def test_replaces_invalid_incoming_request_id(make_client, bad):
    async with make_client() as client:
        response = await client.get("/api/health", headers={"X-Request-ID": bad})

    assert response.headers["X-Request-ID"] != bad
    assert UUID_RE.match(response.headers["X-Request-ID"])


async def test_every_log_line_of_a_request_carries_its_request_id(make_client, read_logs):
    async def noisy():
        logging.getLogger("app.test").warning("inside handler")
        return {"ok": True}

    async with make_client(noisy=noisy) as client:
        response = await client.get("/noisy", headers={"X-Request-ID": str(uuid.uuid4())})

    logs = read_logs()
    assert len(logs) == 2
    assert {line["request_id"] for line in logs} == {response.headers["X-Request-ID"]}
