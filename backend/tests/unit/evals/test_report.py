from datetime import UTC, datetime

from app.evals.dataset import ExpectedSample
from app.evals.metrics import SampleResult, compute_metrics
from app.evals.report import render_report


def _results() -> list[SampleResult]:
    return [
        SampleResult(
            name="fatura_01",
            expected=ExpectedSample(
                category="invoice", fields={"issuer": "Acme"}, issues=["issuer_tax_id"]
            ),
            category="invoice",
            data={"issuer": "Acme"},
            issue_fields=["issuer_tax_id"],
            evidence=[],
            pages=["Acme"],
            latency_seconds=1.5,
            input_tokens=120,
            output_tokens=30,
            error=None,
        ),
        SampleResult(
            name="aviso_01",
            expected=ExpectedSample(category="unknown"),
            category="contract",
            data=None,
            issue_fields=[],
            evidence=[],
            pages=[""],
            latency_seconds=0.5,
            input_tokens=10,
            output_tokens=5,
            error="provider failed",
        ),
    ]


def test_report_lists_every_metric_and_each_document():
    results = _results()

    report = render_report(
        results,
        compute_metrics(results),
        model="gemini-test",
        generated_at=datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
    )

    assert report.startswith("# Dokus evaluation report")
    assert "gemini-test" in report
    assert "2026-01-02" in report
    assert "- Samples: 1 of 2 evaluated" in report
    assert "| Classification accuracy | 100.0% (1/1) |" in report
    assert "| Field extraction accuracy | 100.0% (1/1) |" in report
    assert "| Evidence accuracy | n/a (0/0) |" in report
    assert "| Validation precision | 100.0% (1/1) |" in report
    assert "| Mean latency | 1.50 s |" in report
    assert "| Total tokens | 150 (input 120, output 30) |" in report
    assert "| fatura_01 | invoice | invoice |" in report
    documents, failed = report.split("## Failed samples")
    assert "aviso_01" not in documents
    assert "| aviso_01 | provider failed |" in failed
