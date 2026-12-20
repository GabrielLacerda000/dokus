"""Happy-path workflow, driven through the HTTP API with a FakeLLMProvider and real PostgreSQL."""

import json

import pytest
from sqlalchemy import text

from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError, TokenUsage
from app.ai.schemas import (
    Classification,
    ContractExtraction,
    InvoiceExtraction,
    Summary,
)
from app.domain.documents.schemas import ContractData, Evidence, InvoiceData

pytestmark = pytest.mark.integration

CONTRACT_TEXT = (
    "Contrato de prestacao de servicos entre Acme Ltda e Beta SA.\n"
    "Objeto: desenvolvimento de software sob medida.\n"
)


def contract_extraction(**overrides) -> ContractExtraction:
    data = ContractData(
        parties=["Acme Ltda", "Beta SA"],
        subject="desenvolvimento de software sob medida",
        **overrides,
    )
    return ContractExtraction(
        data=data,
        evidence=[
            Evidence(field="parties", quote="entre Acme Ltda e Beta SA", page=1),
            Evidence(field="subject", quote="desenvolvimento de software sob medida", page=1),
        ],
    )


@pytest.fixture
def use_llm(client):
    def _use(*responses, usage: TokenUsage | None = None) -> FakeLLMProvider:
        provider = FakeLLMProvider(list(responses), usage=usage)
        client._transport.app.state.llm_provider = provider
        return provider

    return _use


async def upload(client, name: str, content: bytes) -> dict:
    response = await client.post("/api/documents", files={"file": (name, content, "text/plain")})
    assert response.status_code == 202
    return response.json()


async def test_a_contract_runs_to_completed_with_fields_evidence_and_summary(client, use_llm):
    use_llm(
        Classification(category="contract"),
        contract_extraction(),
        Summary(text="Contrato de software entre Acme e Beta."),
    )

    document = await upload(client, "contrato.txt", CONTRACT_TEXT.encode())

    execution = (await client.get(f"/api/executions/{document['execution_id']}")).json()
    assert execution["status"] == "completed"
    assert execution["document_type"] == "contract"
    assert execution["issues"] == []

    result = (await client.get(f"/api/executions/{document['execution_id']}/result")).json()
    assert result["document_type"] == "contract"
    assert result["fields"]["parties"] == ["Acme Ltda", "Beta SA"]
    assert result["evidence"][0] == {
        "field": "parties",
        "quote": "entre Acme Ltda e Beta SA",
        "page": 1,
    }
    assert result["summary"] == "Contrato de software entre Acme e Beta."


async def test_document_status_reflects_the_latest_execution(client, use_llm):
    use_llm(Classification(category="contract"), contract_extraction(), Summary(text="ok"))

    document = await upload(client, "contrato.txt", CONTRACT_TEXT.encode())

    detail = (await client.get(f"/api/documents/{document['id']}")).json()
    assert detail["status"] == "completed"
    assert detail["document_type"] == "contract"


async def test_an_unknown_document_completes_without_fields_or_review(client, use_llm):
    provider = use_llm(
        Classification(category="unknown"), Summary(text="Receita de bolo, sem dados.")
    )

    document = await upload(client, "receita.txt", b"Misture farinha, ovos e acucar.")

    execution = (await client.get(f"/api/executions/{document['execution_id']}")).json()
    assert execution["status"] == "completed"
    assert execution["document_type"] == "unknown"
    result = (await client.get(f"/api/executions/{document['execution_id']}/result")).json()
    assert result["fields"] is None
    assert result["evidence"] == []
    assert result["summary"] == "Receita de bolo, sem dados."
    assert len(provider.calls) == 2  # classify + summary: no extraction call


async def test_a_provider_failure_ends_the_execution_as_failed_with_the_error(client, use_llm):
    use_llm(LLMProviderError("model overloaded"))

    document = await upload(client, "contrato.txt", CONTRACT_TEXT.encode())

    execution = (await client.get(f"/api/executions/{document['execution_id']}")).json()
    assert execution["status"] == "failed"
    assert "model overloaded" in execution["error"]
    assert (await client.get(f"/api/documents/{document['id']}")).json()["status"] == "failed"
    assert (
        await client.get(f"/api/executions/{document['execution_id']}/result")
    ).status_code == 409


async def test_a_missing_llm_configuration_also_ends_as_failed(client):
    # No provider injected and no LLM_API_KEY configured.
    document = await upload(client, "contrato.txt", CONTRACT_TEXT.encode())

    execution = (await client.get(f"/api/executions/{document['execution_id']}")).json()
    assert execution["status"] == "failed"
    assert "LLM_API_KEY" in execution["error"]


async def test_an_invoice_with_an_invalid_tax_id_reports_its_issues(client, use_llm):
    text = "Nota fiscal. Emitente: Loja X, CNPJ 11.111.111/1111-11. Total: 100.00"
    use_llm(
        Classification(category="invoice"),
        InvoiceExtraction(
            data=InvoiceData(
                issuer="Loja X",
                recipient="Cliente Y",
                issuer_tax_id="11.111.111/1111-11",
                total_amount="100.00",
                issue_date="2026-01-10",
            ),
            evidence=[Evidence(field="issuer", quote="Emitente: Loja X", page=1)],
        ),
        Summary(text="Nota fiscal com problemas."),
    )

    document = await upload(client, "nota.txt", text.encode())

    execution = (await client.get(f"/api/executions/{document['execution_id']}")).json()
    assert {issue["field"] for issue in execution["issues"]} == {"issuer_tax_id"}


async def test_token_usage_is_accumulated_over_every_llm_call(client, use_llm):
    use_llm(
        Classification(category="contract"),
        contract_extraction(),
        Summary(text="ok"),
        usage=TokenUsage(input_tokens=10, output_tokens=2),
    )

    document = await upload(client, "contrato.txt", CONTRACT_TEXT.encode())

    async with client._transport.app.state.engine.connect() as conn:
        row = await conn.execute(
            text("SELECT model_usage FROM executions WHERE id = :id"),
            {"id": document["execution_id"]},
        )
    usage = row.scalar_one()
    assert (usage["input_tokens"], usage["output_tokens"]) == (30, 6)


async def test_unknown_execution_ids_return_404(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert (await client.get(f"/api/executions/{missing}")).status_code == 404
    assert (await client.get(f"/api/executions/{missing}/result")).status_code == 404


async def test_workflow_logs_nodes_without_leaking_document_content(client, use_llm, capsys):
    use_llm(Classification(category="contract"), contract_extraction(), Summary(text="ok"))

    document = await upload(client, "contrato.txt", CONTRACT_TEXT.encode())

    out = capsys.readouterr().out
    lines = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    nodes = [line["node"] for line in lines if line.get("node")]
    assert nodes == ["classify_document", "extract_information", "validate_extraction", "finalize"]
    finished = next(line for line in lines if line["message"] == "execution finished")
    assert finished["execution_id"] == document["execution_id"]
    assert finished["status"] == "completed"
    assert "Acme" not in out
