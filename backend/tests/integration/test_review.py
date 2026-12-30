"""Submitting a Decision on an Execution awaiting Review, driven through the HTTP API."""

import asyncio
import uuid

import httpx
import pytest
from sqlalchemy import text

from app.ai.providers.fake import FakeLLMProvider
from app.ai.schemas import Classification, InvoiceExtraction, Summary
from app.domain.documents.schemas import Evidence, InvoiceData
from app.main import create_app

pytestmark = pytest.mark.integration

VALID_CNPJ = "11.222.333/0001-81"
BAD_CNPJ = "11.111.111/1111-11"
INVOICE_TEXT = (
    f"Nota fiscal. Emitente: Loja X, CNPJ {BAD_CNPJ}. Destinatario: Cliente Y. "
    "Data: 2026-01-10. Total: 100.00"
)


def invoice_evidence(tax_id: str) -> list[Evidence]:
    return [
        Evidence(field="issuer", quote="Emitente: Loja X", page=1),
        Evidence(field="recipient", quote="Destinatario: Cliente Y", page=1),
        Evidence(field="total_amount", quote="Total: 100.00", page=1),
        Evidence(field="issue_date", quote="Data: 2026-01-10", page=1),
        Evidence(field="issuer_tax_id", quote=tax_id, page=1),
    ]


def invoice_extraction(tax_id: str = BAD_CNPJ) -> InvoiceExtraction:
    return InvoiceExtraction(
        data=InvoiceData(
            issuer="Loja X",
            recipient="Cliente Y",
            issuer_tax_id=tax_id,
            total_amount="100.00",
            issue_date="2026-01-10",
        ),
        evidence=invoice_evidence(tax_id),
    )


@pytest.fixture
async def awaiting(client):
    """An invoice Execution paused in Review; returns (execution_id, provider)."""
    provider = FakeLLMProvider(
        [
            Classification(category="invoice"),
            invoice_extraction(),
            invoice_extraction(),
            Summary(text="Nota fiscal revisada."),
        ]
    )
    client._transport.app.state.llm_provider = provider
    response = await client.post(
        "/api/documents", files={"file": ("nota.txt", INVOICE_TEXT.encode(), "text/plain")}
    )
    execution_id = response.json()["execution_id"]
    status = (await client.get(f"/api/executions/{execution_id}")).json()["status"]
    assert status == "awaiting_review"
    return execution_id, provider


def review(client, execution_id, **body):
    return client.post(f"/api/executions/{execution_id}/review", json=body)


async def get_execution(client, execution_id) -> dict:
    return (await client.get(f"/api/executions/{execution_id}")).json()


async def test_approve_with_corrections_completes_with_the_corrected_values(client, awaiting):
    execution_id, provider = awaiting

    response = await review(
        client, execution_id, decision="approve", corrections={"issuer_tax_id": VALID_CNPJ}
    )

    assert response.status_code == 202
    execution = await get_execution(client, execution_id)
    assert execution["status"] == "completed"
    assert execution["issues"] == []
    result = (await client.get(f"/api/executions/{execution_id}/result")).json()
    assert result["fields"]["issuer_tax_id"] == VALID_CNPJ
    assert result["fields"]["issuer"] == "Loja X"
    assert result["summary"] == "Nota fiscal revisada."
    assert result["human_provided_fields"] == ["issuer_tax_id"]
    assert {item["field"] for item in result["evidence"]} == {
        "issuer",
        "recipient",
        "total_amount",
        "issue_date",
    }  # the corrected field's model quote is dropped
    document = (await client.get(f"/api/executions/{execution_id}")).json()["document_id"]
    assert (await client.get(f"/api/documents/{document}")).json()["status"] == "completed"
    # classify + extract + retry before the pause, then only the summary: no re-extraction
    assert [call[1].__name__ for call in provider.calls[3:]] == ["Summary"]
    assert VALID_CNPJ in provider.calls[3][0]  # the summary is written from the corrected data


async def test_corrections_are_stored_in_review_data(client, awaiting):
    execution_id, _ = awaiting

    await review(
        client, execution_id, decision="approve", corrections={"issuer_tax_id": VALID_CNPJ}
    )

    async with client._transport.app.state.engine.connect() as conn:
        row = await conn.execute(
            text("SELECT review_data FROM executions WHERE id = :id"), {"id": execution_id}
        )
    assert row.scalar_one() == {"decision": "approve", "corrections": {"issuer_tax_id": VALID_CNPJ}}


async def test_approve_without_corrections_completes(client, awaiting):
    execution_id, _ = awaiting

    response = await review(client, execution_id, decision="approve")

    assert response.status_code == 202
    execution = await get_execution(client, execution_id)
    assert execution["status"] == "completed"
    result = (await client.get(f"/api/executions/{execution_id}/result")).json()
    assert result["fields"]["issuer_tax_id"] == BAD_CNPJ
    assert result["human_provided_fields"] == []
    assert [issue["field"] for issue in result["issues"]] == ["issuer_tax_id"]  # accepted as is


async def test_a_decision_is_accepted_while_the_usage_budget_is_exhausted(client, awaiting):
    execution_id = awaiting[0]
    client._transport.app.state.settings.daily_token_budget = 1

    response = await review(client, execution_id, decision="approve")

    assert response.status_code == 202
    assert (await get_execution(client, execution_id))["status"] == "completed"


async def test_reject_ends_as_rejected_without_a_report(client, awaiting):
    execution_id, provider = awaiting

    response = await review(client, execution_id, decision="reject")

    assert response.status_code == 202
    execution = await get_execution(client, execution_id)
    assert execution["status"] == "rejected"
    assert execution["completed_at"] is not None
    assert (await client.get(f"/api/executions/{execution_id}/result")).status_code == 409
    document = execution["document_id"]
    assert (await client.get(f"/api/documents/{document}")).json()["status"] == "rejected"
    assert len(provider.calls) == 3  # no summary: a rejected run does not finalize
    async with client._transport.app.state.engine.connect() as conn:
        row = await conn.execute(
            text("SELECT final_report FROM executions WHERE id = :id"), {"id": execution_id}
        )
    assert row.scalar_one() is None


@pytest.mark.parametrize(
    "corrections",
    [
        {"issuer_tax_id": BAD_CNPJ},  # still fails the deterministic rules
        {"issuer_tax_id": VALID_CNPJ, "issue_date": "2026-13-45"},  # a new Issue
        {"nonexistent_field": "x"},  # not in the category schema
        {"total_amount": "not a number"},  # fails the category schema
    ],
)
async def test_invalid_corrections_return_422_and_keep_the_execution_in_review(
    client, awaiting, corrections
):
    execution_id, provider = awaiting

    response = await review(client, execution_id, decision="approve", corrections=corrections)

    assert response.status_code == 422
    assert response.json()["detail"]["issues"]
    assert all(issue["reason"] for issue in response.json()["detail"]["issues"])
    assert (await get_execution(client, execution_id))["status"] == "awaiting_review"
    assert len(provider.calls) == 3  # the graph was not resumed
    # still reviewable: a valid submission afterwards works
    ok = await review(
        client, execution_id, decision="approve", corrections={"issuer_tax_id": VALID_CNPJ}
    )
    assert ok.status_code == 202


async def test_reject_with_corrections_is_a_422(client, awaiting):
    execution_id, _ = awaiting

    response = await review(
        client, execution_id, decision="reject", corrections={"issuer_tax_id": VALID_CNPJ}
    )

    assert response.status_code == 422
    assert (await get_execution(client, execution_id))["status"] == "awaiting_review"


async def test_an_unknown_decision_is_a_422(client, awaiting):
    execution_id, _ = awaiting
    assert (await review(client, execution_id, decision="maybe")).status_code == 422


async def test_a_second_submission_gets_409_and_the_graph_resumes_once(client, awaiting):
    execution_id, provider = awaiting
    body = {"decision": "approve", "corrections": {"issuer_tax_id": VALID_CNPJ}}

    first = await review(client, execution_id, **body)
    second = await review(client, execution_id, **body)

    assert (first.status_code, second.status_code) == (202, 409)
    assert [call[1].__name__ for call in provider.calls].count("Summary") == 1


async def test_concurrent_submissions_resume_the_graph_only_once(client, awaiting):
    execution_id, provider = awaiting
    body = {"decision": "approve", "corrections": {"issuer_tax_id": VALID_CNPJ}}

    responses = await asyncio.gather(*(review(client, execution_id, **body) for _ in range(5)))

    assert sorted(r.status_code for r in responses) == [202, 409, 409, 409, 409]
    assert [call[1].__name__ for call in provider.calls].count("Summary") == 1
    assert (await get_execution(client, execution_id))["status"] == "completed"


async def test_reviewing_an_execution_that_is_not_awaiting_review_is_refused(client):
    provider = FakeLLMProvider([Classification(category="unknown"), Summary(text="ok")])
    client._transport.app.state.llm_provider = provider
    response = await client.post(
        "/api/documents", files={"file": ("x.txt", b"Misture farinha.", "text/plain")}
    )
    execution_id = response.json()["execution_id"]
    assert (await get_execution(client, execution_id))["status"] == "completed"

    assert (await review(client, execution_id, decision="approve")).status_code == 409
    assert (await review(client, execution_id, decision="reject")).status_code == 409
    assert (await get_execution(client, execution_id))["status"] == "completed"


async def test_reviewing_an_unknown_execution_is_a_404(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert (await review(client, missing, decision="reject")).status_code == 404


async def test_a_summary_failure_after_review_does_not_discard_the_reviewers_work(client, awaiting):
    from app.ai.providers.llm import LLMProviderError

    execution_id, _ = awaiting
    client._transport.app.state.llm_provider = FakeLLMProvider([LLMProviderError("overloaded")])

    response = await review(
        client, execution_id, decision="approve", corrections={"issuer_tax_id": VALID_CNPJ}
    )

    assert response.status_code == 202
    execution = await get_execution(client, execution_id)
    assert execution["status"] == "completed"
    result = (await client.get(f"/api/executions/{execution_id}/result")).json()
    assert result["fields"]["issuer_tax_id"] == VALID_CNPJ
    assert result["human_provided_fields"] == ["issuer_tax_id"]
    assert result["summary"]  # a deterministic fallback, not the model's


async def test_corrections_never_reach_the_logs(client, awaiting, capsys):
    execution_id, _ = awaiting
    capsys.readouterr()

    await review(
        client, execution_id, decision="approve", corrections={"issuer_tax_id": VALID_CNPJ}
    )

    out = capsys.readouterr().out
    assert VALID_CNPJ not in out
    assert "Loja X" not in out


async def crash_after_claim(client, execution_id) -> None:
    """Mimic a process that died right after ``claim_for_resume``."""
    async with client._transport.app.state.engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE executions SET status = 'running', "
                "review_data = CAST(:data AS jsonb) WHERE id = :id"
            ),
            {"id": execution_id, "data": '{"decision": "approve", "corrections": {}}'},
        )


async def test_a_crash_after_the_claim_returns_the_execution_to_review(client, awaiting):
    execution_id, _ = awaiting
    await crash_after_claim(client, execution_id)

    app = create_app()  # a restart: the startup sweep runs in its lifespan
    async with app.router.lifespan_context(app):
        app.state.llm_provider = FakeLLMProvider([Summary(text="Nota fiscal revisada.")])
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            assert (await get_execution(http, execution_id))["status"] == "awaiting_review"

            response = await review(
                http, execution_id, decision="approve", corrections={"issuer_tax_id": VALID_CNPJ}
            )

            assert response.status_code == 202
            assert (await get_execution(http, execution_id))["status"] == "completed"
            result = (await http.get(f"/api/executions/{execution_id}/result")).json()
            assert result["fields"]["issuer_tax_id"] == VALID_CNPJ


async def test_a_crash_after_the_claim_without_a_resumable_checkpoint_fails(client):
    from tests.integration.test_observability import restart_and_read, seed_execution

    engine = client._transport.app.state.engine
    execution_id = await seed_execution(engine, "running")
    async with engine.begin() as conn:
        await conn.execute(
            text('UPDATE executions SET review_data = \'{"decision": "reject"}\' WHERE id = :id'),
            {"id": execution_id},
        )

    (execution,) = await restart_and_read([execution_id])

    assert execution["status"] == "failed"


async def test_a_hung_llm_call_after_review_fails_the_execution(client, awaiting, hang_llm):
    execution_id, _ = awaiting
    hang_llm(0.2)

    response = await review(client, execution_id, decision="approve", corrections={})

    assert response.status_code == 202
    execution = await get_execution(client, execution_id)
    assert execution["status"] == "failed"
    assert "timed out" in execution["error"]


async def test_review_data_carries_values_issues_evidence_and_text(client, awaiting):
    execution_id, _ = awaiting

    response = await client.get(f"/api/executions/{execution_id}/review")

    assert response.status_code == 200
    body = response.json()
    assert body["document_type"] == "invoice"
    assert body["fields"]["issuer"] == "Loja X"
    assert body["fields"]["issuer_tax_id"] == BAD_CNPJ
    assert [issue["field"] for issue in body["issues"]] == ["issuer_tax_id"]
    assert {"field": "issuer", "quote": "Emitente: Loja X", "page": 1} in body["evidence"]
    assert body["pages"] == [INVOICE_TEXT]


async def test_review_data_is_refused_once_decided(client, awaiting):
    execution_id, _ = awaiting
    await review(client, execution_id, decision="reject")

    response = await client.get(f"/api/executions/{execution_id}/review")

    assert response.status_code == 409


async def test_review_data_of_an_unknown_execution_is_not_found(client):
    response = await client.get(f"/api/executions/{uuid.uuid4()}/review")

    assert response.status_code == 404


async def test_a_rejection_reason_is_stored_and_returned(client, awaiting):
    execution_id, _ = awaiting

    await review(client, execution_id, decision="reject", reason="  Documento duplicado  ")

    execution = await get_execution(client, execution_id)
    assert execution["status"] == "rejected"
    assert execution["rejection_reason"] == "Documento duplicado"


@pytest.mark.parametrize(
    "body",
    [
        {"decision": "approve", "reason": "no"},
        {"decision": "reject", "reason": "x" * 1001},
    ],
)
async def test_a_misplaced_or_oversized_reason_is_refused(client, awaiting, body):
    execution_id, _ = awaiting

    response = await review(client, execution_id, **body)

    assert response.status_code == 422
    assert (await get_execution(client, execution_id))["status"] == "awaiting_review"
