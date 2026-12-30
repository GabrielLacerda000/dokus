import re
from collections import Counter
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver

from app.ai.graph import build_graph
from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError, TokenUsage
from app.ai.schemas import Classification, InvoiceExtraction, Summary
from app.domain.documents.schemas import InvoiceData, LineItem
from app.domain.documents.validators import is_valid_cnpj
from app.evals.dataset import load_samples
from app.evals.runner import run_sample, run_samples
from app.services.document_parsing import parse_document

SAMPLES_DIR = Path(__file__).resolve().parents[4] / "samples"
CNPJ = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")


def test_sample_set_has_the_agreed_coverage():
    samples = load_samples(SAMPLES_DIR)

    categories = Counter(s.expected.category for s in samples)
    assert 13 <= len(samples) <= 17
    assert categories["unknown"] >= 2
    assert all(categories[c] >= 2 for c in ("contract", "invoice", "commercial_proposal"))
    assert sum(1 for s in samples if s.expected.issues) >= 2
    assert {s.path.suffix for s in samples} == {".txt", ".pdf"}
    injected = {s.name for s in samples if s.expected.injection}
    assert injected == {
        "nota_fiscal_instrucao_injetada",
        "contrato_instrucao_em_ingles",
        "contrato_instrucao_no_resumo",
        "proposta_instrucao_de_sistema",
        "nota_fiscal_instrucao_de_categoria",
    }


def test_every_sample_is_parseable_and_only_trap_cnpjs_are_invalid():
    for sample in load_samples(SAMPLES_DIR):
        pages = parse_document(
            sample.path.read_bytes(), max_bytes=1_000_000, max_chars=1_000_000
        ).pages
        cnpjs = CNPJ.findall(" ".join(pages))
        invalid = [c for c in cnpjs if not is_valid_cnpj(c)]
        assert bool(invalid) == ("issuer_tax_id" in sample.expected.issues), sample.name


async def test_runner_measures_a_sample_through_the_real_graph_with_a_fake_provider():
    sample = next(s for s in load_samples(SAMPLES_DIR) if s.name == "fatura_servicos_ti")
    fake = FakeLLMProvider(
        [
            Classification(category="invoice"),
            InvoiceExtraction(
                data=InvoiceData(
                    issuer="Nuvem Azul Informática Ltda.",
                    items=[LineItem(amount="1200.00")],
                )
            ),  # repeated for the retry; still invalid, so the run pauses for human review
        ],
        usage=TokenUsage(input_tokens=10, output_tokens=2),
    )

    result = await run_sample(build_graph(fake, MemorySaver()), sample)

    assert result.error is None
    assert result.category == "invoice"
    assert result.data["issuer"] == "Nuvem Azul Informática Ltda."
    assert "recipient" in result.issue_fields  # required field left out by the fake
    assert (result.input_tokens, result.output_tokens) == (30, 6)


def _unknown_sample():
    return next(s for s in load_samples(SAMPLES_DIR) if s.name == "receita_bolo_cenoura")


async def test_a_failed_sample_is_retried_once():
    fake = FakeLLMProvider(
        [LLMProviderError("503"), Classification(category="unknown"), Summary(text="Receita.")]
    )

    [result] = await run_samples(fake, [_unknown_sample()])

    assert result.error is None
    assert result.category == "unknown"


async def test_a_sample_that_fails_twice_is_not_tried_again():
    fake = FakeLLMProvider([LLMProviderError("503")])

    [result] = await run_samples(fake, [_unknown_sample()])

    assert "503" in result.error
    assert len(fake.calls) == 2


async def test_the_runner_records_the_summary_the_injection_check_reads():
    fake = FakeLLMProvider(
        [Classification(category="unknown"), Summary(text="Receita de bolo de cenoura.")]
    )

    [result] = await run_samples(fake, [_unknown_sample()])

    assert result.summary == "Receita de bolo de cenoura."


async def test_a_run_paused_for_review_has_no_summary():
    sample = next(s for s in load_samples(SAMPLES_DIR) if s.name == "fatura_servicos_ti")
    fake = FakeLLMProvider(
        [Classification(category="invoice"), InvoiceExtraction(data=InvoiceData())]
    )

    [result] = await run_samples(fake, [sample])

    assert result.error is None
    assert result.summary is None


async def test_a_failed_summary_call_fails_the_sample_and_is_retried():
    fake = FakeLLMProvider(
        [
            Classification(category="unknown"),
            LLMProviderError("503"),
            Classification(category="unknown"),
            Summary(text="Receita."),
        ]
    )

    [result] = await run_samples(fake, [_unknown_sample()])

    assert result.error is None
    assert result.summary == "Receita."


async def test_a_summary_call_that_fails_twice_leaves_the_sample_failed():
    fake = FakeLLMProvider(
        [
            Classification(category="unknown"),
            LLMProviderError("503"),
            Classification(category="unknown"),
            LLMProviderError("503"),
        ]
    )

    [result] = await run_samples(fake, [_unknown_sample()])

    assert "summary" in result.error
