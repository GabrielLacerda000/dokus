"""Reprocessing a Document creates a new Execution of the same stored file."""

import uuid

import pytest

from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError
from app.ai.schemas import Classification, Summary
from app.domain.executions.schemas import ExecutionStatus
from app.models import Execution
from app.repositories.documents import ActiveExecutionError, DocumentRepository
from tests.integration.test_review import INVOICE_TEXT, invoice_extraction

pytestmark = pytest.mark.integration


def _pending(document_id: str) -> Execution:
    execution_id = uuid.uuid4()
    return Execution(
        id=execution_id,
        document_id=uuid.UUID(document_id),
        thread_id=str(execution_id),
        status=ExecutionStatus.PENDING,
    )


def use_llm(client, *responses) -> FakeLLMProvider:
    provider = FakeLLMProvider(list(responses))
    client._transport.app.state.llm_provider = provider
    return provider


async def upload(client) -> dict:
    response = await client.post(
        "/api/documents", files={"file": ("receita.txt", b"Misture farinha e ovos.", "text/plain")}
    )
    return response.json()


async def test_reprocessing_runs_a_new_execution_for_the_same_document(client):
    use_llm(client, LLMProviderError("model overloaded"))
    document = await upload(client)
    first_id = document["execution_id"]
    assert (await client.get(f"/api/executions/{first_id}")).json()["status"] == "failed"

    use_llm(client, Classification(category="unknown"), Summary(text="Receita."))
    response = await client.post(f"/api/documents/{document['id']}/executions")

    assert response.status_code == 202
    new = response.json()
    assert new["document_id"] == document["id"]
    assert new["id"] != first_id
    assert new["status"] == "pending"
    assert (await client.get(f"/api/executions/{new['id']}")).json()["status"] == "completed"
    assert (await client.get(f"/api/executions/{first_id}")).json()["status"] == "failed"
    detail = (await client.get(f"/api/documents/{document['id']}")).json()
    assert detail["status"] == "completed"
    assert detail["execution_id"] == new["id"]


async def test_reprocessing_while_an_execution_is_awaiting_review_returns_409(client):
    use_llm(
        client,
        Classification(category="invoice"),
        invoice_extraction(),
        invoice_extraction(),
        Summary(text="Nota fiscal."),
    )
    document = await client.post(
        "/api/documents", files={"file": ("nota.txt", INVOICE_TEXT.encode(), "text/plain")}
    )
    document = document.json()
    first_id = document["execution_id"]
    assert (await client.get(f"/api/executions/{first_id}")).json()["status"] == "awaiting_review"

    response = await client.post(f"/api/documents/{document['id']}/executions")

    assert response.status_code == 409
    detail = (await client.get(f"/api/documents/{document['id']}")).json()
    assert detail["execution_id"] == first_id


async def test_the_database_rejects_two_active_executions_of_one_document(client):
    use_llm(client, LLMProviderError("model overloaded"))
    document = await upload(client)
    app = client._transport.app
    async with app.state.session_factory() as session:
        repository = DocumentRepository(session)
        await repository.add_execution(_pending(document["id"]))
        with pytest.raises(ActiveExecutionError):
            await repository.add_execution(_pending(document["id"]))


async def test_reprocessing_an_unknown_document_returns_404(client):
    response = await client.post(f"/api/documents/{uuid.uuid4()}/executions")
    assert response.status_code == 404


async def test_concurrent_executions_are_limited_by_the_semaphore(client, monkeypatch):
    import asyncio

    from app.api import scheduling

    app = client._transport.app
    app.state.execution_slots = asyncio.Semaphore(1)
    running = peak = 0

    async def slow_run(execution_id, **_):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.3)
        running -= 1

    monkeypatch.setattr(scheduling, "run_execution", slow_run)

    await asyncio.gather(*(upload(client) for _ in range(3)))

    assert peak == 1


async def test_reprocessing_a_document_over_the_text_limit_is_refused_like_an_upload(client):
    use_llm(client, LLMProviderError("model overloaded"))
    document = await upload(client)  # 23 characters, accepted under the limit of the time
    client._transport.app.state.settings.max_document_chars = 10

    response = await client.post(f"/api/documents/{document['id']}/executions")

    assert response.status_code == 413
    detail = response.json()["detail"]
    assert detail["code"] == "text_too_long"
    assert detail["params"] == {"characters": 23, "max_characters": 10}
    current = (await client.get(f"/api/documents/{document['id']}")).json()
    assert current["execution_id"] == document["execution_id"]
