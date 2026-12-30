"""The Usage budget stops new Executions once the last 24 hours' tokens reach it (ADR 0009)."""

import asyncio
import json
import uuid

import pytest
from sqlalchemy import text

from app.api.scheduling import WorkflowScheduler
from tests.integration.test_workflow import CONTRACT_TEXT

pytestmark = pytest.mark.integration


def set_budget(client, tokens: int) -> None:
    client._transport.app.state.settings.daily_token_budget = tokens


async def seed(
    client,
    status: str = "completed",
    *,
    input_tokens: int | None = None,
    output_tokens: int = 0,
    hours_ago: float = 1,
) -> str:
    """A Document with one Execution, as earlier work left it; returns the Document id."""
    document_id = uuid.uuid4()
    usage = None
    if input_tokens is not None:
        usage = json.dumps({"input_tokens": input_tokens, "output_tokens": output_tokens})
    async with client._transport.app.state.engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO documents (id, filename, file_path, mime_type) "
                "VALUES (:id, 'a.txt', 'missing.txt', 'text/plain')"
            ),
            {"id": document_id},
        )
        await conn.execute(
            text(
                "INSERT INTO executions "
                "(id, document_id, thread_id, status, model_usage, created_at) "
                "VALUES (:id, :doc, :thread, :status, CAST(:usage AS jsonb), "
                "now() - make_interval(mins => :minutes))"
            ),
            {
                "id": uuid.uuid4(),
                "doc": document_id,
                "thread": uuid.uuid4().hex,
                "status": status,
                "usage": usage,
                "minutes": int(hours_ago * 60),
            },
        )
    return str(document_id)


async def send(client, **headers):
    files = {"file": ("c.txt", CONTRACT_TEXT.encode())}
    return await client.post("/api/documents", files=files, headers=headers)


async def document_count(client) -> int:
    return len((await client.get("/api/documents")).json()["items"])


async def test_an_upload_is_refused_once_the_budget_is_spent_and_saves_nothing(client, storage_dir):
    set_budget(client, 1000)
    await seed(client, input_tokens=600, output_tokens=400)

    response = await send(client)

    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "usage_budget_exhausted"
    assert await document_count(client) == 1
    assert not [path for path in storage_dir.rglob("*") if path.is_file()]


async def test_an_upload_is_accepted_below_the_budget(client):
    set_budget(client, 1001)
    await seed(client, input_tokens=600, output_tokens=400)

    assert (await send(client)).status_code == 202


async def test_reprocessing_is_refused_once_the_budget_is_spent(client):
    set_budget(client, 1000)
    document_id = await seed(client, "failed", input_tokens=1000)

    response = await client.post(f"/api/documents/{document_id}/executions")

    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "usage_budget_exhausted"


@pytest.mark.parametrize("status", ["pending", "running"])
async def test_each_execution_in_progress_reserves_35_000_tokens(client, status):
    await seed(client, status)
    await seed(client, status)

    set_budget(client, 70_001)
    assert (await client.get("/api/limits")).json()["budget_exhausted"] is False
    set_budget(client, 70_000)
    assert (await client.get("/api/limits")).json()["budget_exhausted"] is True


@pytest.fixture
def queue_only(monkeypatch):
    """Accepted Executions stay ``pending``, holding their reservation."""
    monkeypatch.setattr(WorkflowScheduler, "run", lambda self, execution_id: None)


async def test_simultaneous_uploads_cannot_pass_the_budget_together(
    client, storage_dir, queue_only
):
    set_budget(client, 70_000)  # room for two reservations

    responses = await asyncio.gather(*(send(client) for _ in range(100)))

    assert sorted(r.status_code for r in responses) == [202] * 2 + [429] * 98
    assert await document_count(client) == 2
    assert len([path for path in storage_dir.rglob("*") if path.is_file()]) == 2


async def test_simultaneous_reprocessing_cannot_pass_the_budget_together(client, queue_only):
    set_budget(client, 70_000)
    documents = [await seed(client, "failed") for _ in range(20)]

    responses = await asyncio.gather(
        *(client.post(f"/api/documents/{document}/executions") for document in documents)
    )

    assert sorted(r.status_code for r in responses) == [202] * 2 + [429] * 18


async def test_simultaneous_repeats_of_one_key_all_get_its_document(client, queue_only):
    set_budget(client, 35_000)  # the first of them takes all of it

    responses = await asyncio.gather(
        *(send(client, **{"Idempotency-Key": "same"}) for _ in range(10))
    )

    assert [r.status_code for r in responses] == [202] * 10
    assert len({r.json()["id"] for r in responses}) == 1


async def test_an_execution_awaiting_review_reserves_nothing(client):
    set_budget(client, 1)
    await seed(client, "awaiting_review")

    assert (await client.get("/api/limits")).json()["budget_exhausted"] is False


async def test_only_executions_created_in_the_last_24_hours_count(client):
    set_budget(client, 1000)
    await seed(client, input_tokens=5000, hours_ago=25)

    assert (await send(client)).status_code == 202


async def test_a_budget_of_zero_turns_it_off(client):
    set_budget(client, 0)
    await seed(client, input_tokens=10_000_000)

    assert (await client.get("/api/limits")).json()["budget_exhausted"] is False
    assert (await send(client)).status_code == 202


async def test_the_default_budget_is_500_000_tokens(client):
    assert client._transport.app.state.settings.daily_token_budget == 500_000


async def test_an_idempotency_key_repeat_gets_its_document_back(client):
    first = await send(client, **{"Idempotency-Key": "same"})
    set_budget(client, 1)
    await seed(client, input_tokens=10)

    repeat = await send(client, **{"Idempotency-Key": "same"})

    assert repeat.status_code == 202
    assert repeat.json()["id"] == first.json()["id"]


async def test_reads_keep_working(client):
    set_budget(client, 1)
    document_id = await seed(client, input_tokens=10)

    assert (await client.get("/api/documents")).status_code == 200
    document = (await client.get(f"/api/documents/{document_id}")).json()
    assert (await client.get(f"/api/executions/{document['execution_id']}")).status_code == 200


async def test_the_window_of_the_budget_is_indexed(client):
    async with client._transport.app.state.engine.connect() as conn:
        indexes = await conn.scalars(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE schemaname = current_schema() AND tablename = 'executions'"
            )
        )
    assert any(index.endswith("(created_at)") for index in indexes)
