"""A failed Execution still records the tokens it spent (read by the Usage budget, ADR 0009)."""

import threading
import uuid

import pytest
from sqlalchemy import text

from app.ai.graph import build_graph, initial_state
from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError, TokenUsage
from app.ai.schemas import Classification
from tests.integration.test_observability import restart_and_read, seed_execution
from tests.integration.test_workflow import CONTRACT_TEXT, contract_extraction, upload

pytestmark = pytest.mark.integration

USAGE = TokenUsage(input_tokens=10, output_tokens=2)


async def stored_usage(client, execution_id: str) -> dict | None:
    async with client._transport.app.state.engine.connect() as conn:
        result = await conn.execute(
            text("SELECT model_usage FROM executions WHERE id = :id"),
            {"id": uuid.UUID(execution_id)},
        )
        return result.scalar_one()


def spent(client, input_tokens: int, output_tokens: int) -> dict:
    settings = client._transport.app.state.settings
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "provider": settings.llm_provider,
        "model": settings.llm_model,
    }


def use_llm(client, *responses) -> None:
    client._transport.app.state.llm_provider = FakeLLMProvider(list(responses), usage=USAGE)


async def upload_contract(client) -> str:
    return (await upload(client, "c.txt", CONTRACT_TEXT.encode()))["execution_id"]


async def status_of(client, execution_id: str) -> str:
    return (await client.get(f"/api/executions/{execution_id}")).json()["status"]


async def test_a_run_that_fails_after_an_llm_call_records_what_it_spent(client):
    use_llm(client, Classification(category="contract"), LLMProviderError("model overloaded"))

    execution_id = await upload_contract(client)

    assert await status_of(client, execution_id) == "failed"
    assert await stored_usage(client, execution_id) == spent(client, 10, 2)


DISCARDED = TokenUsage(input_tokens=20_000, output_tokens=4_000)


async def test_a_discarded_response_counts_along_with_the_calls_before_it(client):
    use_llm(
        client,
        Classification(category="contract"),
        LLMProviderError("truncated", usage=DISCARDED),
    )

    execution_id = await upload_contract(client)

    assert await status_of(client, execution_id) == "failed"
    assert await stored_usage(client, execution_id) == spent(client, 20_010, 4_002)


async def test_a_discarded_first_response_is_recorded(client):
    use_llm(client, LLMProviderError("truncated", usage=DISCARDED))

    execution_id = await upload_contract(client)

    assert await stored_usage(client, execution_id) == spent(client, 20_000, 4_000)


async def test_a_discarded_summary_counts_in_the_completed_execution(client):
    use_llm(
        client,
        Classification(category="contract"),
        contract_extraction(),
        LLMProviderError("truncated", usage=DISCARDED),
    )

    execution_id = await upload_contract(client)

    assert await status_of(client, execution_id) == "completed"
    assert await stored_usage(client, execution_id) == spent(client, 20_020, 4_004)


async def test_a_run_that_fails_before_any_llm_call_records_no_spend(client):
    use_llm(client, LLMProviderError("model overloaded"))

    execution_id = await upload_contract(client)

    assert await status_of(client, execution_id) == "failed"
    assert await stored_usage(client, execution_id) is None


async def test_a_run_that_times_out_records_what_the_checkpoint_holds(client):
    release = threading.Event()
    answers = FakeLLMProvider([Classification(category="contract")], usage=USAGE)

    class HangsAfterClassifying:
        def generate_structured(self, prompt, schema, *, system=None, max_output_tokens=None):
            if schema is not Classification:
                release.wait(timeout=10)
                raise LLMProviderError("released")
            return answers.generate_structured(prompt, schema, system=system)

    state = client._transport.app.state
    state.llm_provider = HangsAfterClassifying()
    state.settings = state.settings.model_copy(update={"execution_timeout_seconds": 0.5})

    try:
        execution_id = await upload_contract(client)

        assert "timed out" in (await client.get(f"/api/executions/{execution_id}")).json()["error"]
        assert await stored_usage(client, execution_id) == spent(client, 10, 2)
    finally:
        release.set()


async def abandoned_run(client, *responses) -> str:
    """An Execution as a dead process leaves it: still ``running``, with its checkpoint."""
    state = client._transport.app.state
    execution_id = await seed_execution(state.engine, "running")
    async with state.engine.connect() as conn:
        thread_id = await conn.scalar(
            text("SELECT thread_id FROM executions WHERE id = :id"),
            {"id": uuid.UUID(execution_id)},
        )
    graph = build_graph(FakeLLMProvider(list(responses), usage=USAGE), state.checkpointer)
    with pytest.raises(LLMProviderError):
        await graph.ainvoke(
            initial_state("document", [CONTRACT_TEXT]),
            {"configurable": {"thread_id": thread_id}},
        )
    return execution_id


async def test_an_interrupted_run_records_what_the_checkpoint_holds(client):
    classified = await abandoned_run(
        client, Classification(category="contract"), LLMProviderError("process died")
    )
    untouched = await seed_execution(client._transport.app.state.engine, "pending")

    swept = await restart_and_read([classified, untouched])

    assert [execution["status"] for execution in swept] == ["failed", "failed"]
    assert await stored_usage(client, classified) == spent(client, 10, 2)
    assert await stored_usage(client, untouched) is None
