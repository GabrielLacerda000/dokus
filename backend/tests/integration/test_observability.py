"""Startup sweep of interrupted Executions and workflow log events (PRD 11.3 / 11.4)."""

import json
import uuid

import httpx
import pytest
from sqlalchemy import text

from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError, TokenUsage
from app.ai.schemas import Classification, Summary
from app.main import create_app
from tests.integration.test_workflow import CONTRACT_TEXT, contract_extraction

pytestmark = pytest.mark.integration


async def seed_execution(engine, status: str) -> str:
    document_id, execution_id = uuid.uuid4(), uuid.uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO documents (id, filename, file_path, mime_type) "
                "VALUES (:id, 'a.txt', 'missing.txt', 'text/plain')"
            ),
            {"id": document_id},
        )
        await conn.execute(
            text(
                "INSERT INTO executions (id, document_id, thread_id, status) "
                "VALUES (:id, :doc, :thread, :status)"
            ),
            {"id": execution_id, "doc": document_id, "thread": uuid.uuid4().hex, "status": status},
        )
    return str(execution_id)


async def restart_and_read(execution_ids: list[str], provider=None) -> list[dict]:
    """Start a fresh app (the sweep runs in its lifespan) and read the given Executions."""
    app = create_app()
    async with app.router.lifespan_context(app):
        app.state.llm_provider = provider
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            return [(await http.get(f"/api/executions/{i}")).json() for i in execution_ids]


async def test_startup_marks_interrupted_executions_failed_and_spares_the_rest(client):
    engine = client._transport.app.state.engine
    pending = await seed_execution(engine, "pending")
    running = await seed_execution(engine, "running")
    awaiting = await seed_execution(engine, "awaiting_review")
    completed = await seed_execution(engine, "completed")

    pending_r, running_r, awaiting_r, completed_r = await restart_and_read(
        [pending, running, awaiting, completed]
    )

    assert pending_r["status"] == "failed"
    assert running_r["status"] == "failed"
    assert pending_r["error"].startswith("interrupted")
    assert running_r["error"].startswith("interrupted")
    assert awaiting_r["status"] == "awaiting_review"
    assert completed_r["status"] == "completed"


async def test_swept_executions_are_not_rescheduled(client):
    pending = await seed_execution(client._transport.app.state.engine, "pending")
    provider = FakeLLMProvider([Classification(category="unknown"), Summary(text="x")])

    (execution,) = await restart_and_read([pending], provider)

    assert execution["status"] == "failed"
    assert provider.calls == []


@pytest.fixture
def use_llm(client):
    def _use(*responses, usage: TokenUsage | None = None) -> FakeLLMProvider:
        provider = FakeLLMProvider(list(responses), usage=usage)
        client._transport.app.state.llm_provider = provider
        return provider

    return _use


def json_lines(out: str) -> list[dict]:
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


async def post_contract(client, request_id: str | None = None) -> dict:
    headers = {"X-Request-ID": request_id} if request_id else {}
    response = await client.post(
        "/api/documents",
        files={"file": ("c.txt", CONTRACT_TEXT.encode(), "text/plain")},
        headers=headers,
    )
    assert response.status_code == 202
    return response.json()


async def test_workflow_log_lines_carry_the_agreed_fields_and_the_request_id(
    client, use_llm, capsys
):
    use_llm(
        Classification(category="contract"),
        contract_extraction(),
        Summary(text="ok"),
        usage=TokenUsage(input_tokens=10, output_tokens=2),
    )
    settings = client._transport.app.state.settings
    capsys.readouterr()

    document = await post_contract(client, "req-obs-1")

    lines = [
        line
        for line in json_lines(capsys.readouterr().out)
        if line.get("node") or line["message"] == "execution finished"
    ]
    assert len(lines) == 5
    for line in lines:
        assert line["request_id"] == "req-obs-1"
        assert line["execution_id"] == document["execution_id"]
        assert line["document_id"] == document["id"]
        assert line["llm_provider"] == settings.llm_provider
        assert line["llm_model"] == settings.llm_model
        assert line["status"] in {"running", "completed"}
        assert "duration_ms" in line
        assert "retry_count" in line
    classify = next(line for line in lines if line.get("node") == "classify_document")
    assert (classify["input_tokens"], classify["output_tokens"]) == (10, 2)
    finished = lines[-1]
    assert finished["status"] == "completed"
    assert (finished["input_tokens"], finished["output_tokens"]) == (30, 6)


async def test_a_failed_execution_logs_error_type_and_message(client, use_llm, capsys):
    use_llm(LLMProviderError("model overloaded"))
    capsys.readouterr()

    await post_contract(client, "req-obs-2")

    lines = json_lines(capsys.readouterr().out)
    failed = next(line for line in lines if line["message"] == "execution failed")
    assert failed["status"] == "failed"
    assert failed["error_type"] == "LLMProviderError"
    assert failed["error_message"] == "model overloaded"
    assert failed["request_id"] == "req-obs-2"
    assert "retry_count" in failed


async def test_logs_never_contain_document_content_extracted_values_or_secrets(
    client, use_llm, capsys
):
    use_llm(
        Classification(category="contract"),
        contract_extraction(),
        Summary(text="Resumo confidencial Zeta"),
    )
    settings = client._transport.app.state.settings
    capsys.readouterr()

    await post_contract(client)

    out = capsys.readouterr().out
    for secret in ("Acme", "Beta SA", "software sob medida", "Zeta", settings.database_url):
        assert secret not in out


async def test_a_failing_startup_sweep_is_logged_and_does_not_block_startup(
    db_schema, storage_dir, monkeypatch, capsys
):
    import app.main as main

    secret = "secret detail postgres://user:pw@host/db"

    async def broken_sweep(_session_factory, _settings, _checkpointer):
        raise RuntimeError(secret)

    monkeypatch.setattr(main, "fail_interrupted_executions", broken_sweep)
    app = main.create_app()

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            assert (await http.get("/api/health")).status_code == 200

    out = capsys.readouterr().out
    assert "secret detail" not in out
    failed = next(
        json.loads(line)
        for line in out.splitlines()
        if line.startswith("{") and "startup sweep failed" in line
    )
    assert failed["level"] == "ERROR"
    assert failed["error_type"] == "RuntimeError"
