"""Reprocessing a Document creates a new Execution of the same stored file."""

import uuid

import pytest

from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError
from app.ai.schemas import Classification, Summary

pytestmark = pytest.mark.integration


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


async def test_reprocessing_an_unknown_document_returns_404(client):
    response = await client.post(f"/api/documents/{uuid.uuid4()}/executions")
    assert response.status_code == 404
