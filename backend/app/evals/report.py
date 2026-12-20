"""Markdown rendering of an eval run."""

from datetime import datetime

from app.evals.metrics import Metrics, Ratio, SampleResult


def _pct(ratio: Ratio) -> str:
    value = "n/a" if ratio.value is None else f"{ratio.value * 100:.1f}%"
    return f"{value} ({ratio.hits}/{ratio.total})"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_report(
    results: list[SampleResult], metrics: Metrics, *, model: str, generated_at: datetime
) -> str:
    total_tokens = metrics.input_tokens + metrics.output_tokens
    lines = [
        "# DocFlow AI evaluation report",
        "",
        f"- Generated: {generated_at:%Y-%m-%d %H:%M} UTC",
        f"- Model: {model}",
        f"- Documents: {metrics.documents} ({metrics.errors} failed)",
        "",
        "## Metrics",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Classification accuracy | {_pct(metrics.classification)} |",
        f"| Field extraction accuracy | {_pct(metrics.fields)} |",
        f"| Evidence accuracy | {_pct(metrics.evidence)} |",
        f"| Validation precision | {_pct(metrics.validation_precision)} |",
        f"| Validation recall | {_pct(metrics.validation_recall)} |",
        f"| Mean latency | {metrics.mean_latency_seconds:.2f} s |",
        f"| Max latency | {metrics.max_latency_seconds:.2f} s |",
        f"| Total tokens | {total_tokens} "
        f"(input {metrics.input_tokens}, output {metrics.output_tokens}) |",
        f"| Mean tokens per document | {metrics.mean_tokens_per_document:.0f} |",
        "",
        "Validation precision: flagged Issue fields that were expected. "
        "Recall: expected Issue fields that were flagged. "
        "LLM-reported confidence is not used.",
        "",
        "## Documents",
        "",
        "| Document | Expected | Predicted | Issues flagged | Expected issues "
        "| Latency | Tokens | Error |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r.name} | {r.expected.category} | {r.category or '-'} "
            f"| {', '.join(r.issue_fields) or '-'} | {', '.join(r.expected.issues) or '-'} "
            f"| {r.latency_seconds:.2f} s | {r.input_tokens + r.output_tokens} "
            f"| {_cell(r.error) if r.error else '-'} |"
        )
    return "\n".join(lines) + "\n"
