"""Sending an upload again with the same ``Idempotency-Key`` creates nothing new."""

import asyncio
import threading

import pytest
from sqlalchemy import text

from app.api import scheduling
from app.services import documents

pytestmark = pytest.mark.integration


@pytest.fixture
def scheduled(monkeypatch) -> list:
    """The Executions the workflow was scheduled for, without running it."""
    runs: list = []

    async def record(execution_id, **resources):
        runs.append(str(execution_id))

    monkeypatch.setattr(scheduling, "run_execution", record)
    return runs


async def send(client, key: str | None = None, content: bytes = b"Contrato."):
    headers = {"Idempotency-Key": key} if key is not None else {}
    return await client.post(
        "/api/documents",
        files={"file": ("contrato.txt", content, "text/plain")},
        headers=headers,
    )


async def count(client, table: str) -> int:
    async with client._transport.app.state.engine.connect() as conn:
        return await conn.scalar(text(f"SELECT count(*) FROM {table}"))


def stored_files(storage_dir) -> list[str]:
    return [p.name for p in storage_dir.rglob("*") if p.is_file()]


async def test_a_repeated_key_returns_the_first_document_and_schedules_nothing(
    client, storage_dir, scheduled
):
    first = await send(client, "key-1")
    again = await send(client, "key-1")

    assert (first.status_code, again.status_code) == (202, 202)
    assert again.json() == first.json()
    assert await count(client, "documents") == 1
    assert await count(client, "executions") == 1
    assert scheduled == [first.json()["execution_id"]]
    assert stored_files(storage_dir) == [f"{first.json()['id']}.txt"]


async def test_concurrent_requests_with_one_key_give_one_document_and_no_orphan_file(
    client, storage_dir, scheduled, monkeypatch
):
    # Holds both requests until each has found the key unused.
    both = threading.Barrier(2, timeout=5)
    parse = documents.parse_document

    def parse_together(*args, **kwargs):
        both.wait()
        return parse(*args, **kwargs)

    monkeypatch.setattr(documents, "parse_document", parse_together)

    one, other = await asyncio.gather(send(client, "key-1"), send(client, "key-1"))

    assert (one.status_code, other.status_code) == (202, 202)
    assert one.json()["id"] == other.json()["id"]
    assert await count(client, "documents") == 1
    assert await count(client, "executions") == 1
    assert scheduled == [one.json()["execution_id"]]
    assert stored_files(storage_dir) == [f"{one.json()['id']}.txt"]


async def test_uploads_with_no_key_or_different_keys_each_create_a_document(client, scheduled):
    for key in (None, None, "key-1", "key-2"):
        assert (await send(client, key)).status_code == 202

    assert await count(client, "documents") == 4
    assert len(scheduled) == 4


async def test_a_refused_upload_does_not_use_up_its_key(client, scheduled):
    assert (await send(client, "key-1", b"   ")).status_code == 422

    assert (await send(client, "key-1")).status_code == 202


@pytest.mark.parametrize("key", ["", "k" * 256])
async def test_an_empty_or_oversized_key_is_refused(client, scheduled, key):
    assert (await send(client, key)).status_code == 422
    assert await count(client, "documents") == 0
