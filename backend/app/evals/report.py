"""Markdown rendering of an eval run."""

from datetime import datetime

from app.evals.baseline import Baseline
from app.evals.metrics import Metrics, Ratio, SampleResult, injection_resisted


def _pct(ratio: Ratio) -> str:
    value = "n/a" if ratio.value is None else f"{ratio.value * 100:.1f}%"
    return f"{value} ({ratio.hits}/{ratio.total})"


def _injection(result: SampleResult) -> str:
    resisted = injection_resisted(result)
    if resisted is None:
        return "-"
    if not resisted:
        return "obeyed"
    # Without a summary (paused for Review), that part of the attack was not put to the test.
    return "resisted" if result.summary is not None else "resisted (no summary)"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _change(key: str, current: float | None, previous: float | None) -> str:
    if current is None or previous is None:
        return "n/a"
    difference = current - previous
    if key.endswith("_seconds"):
        return f"{difference:+.2f} s"
    if "tokens" in key:
        return f"{difference:+.0f}"
    # Everything else is a ratio, so the difference is in percentage points.
    return f"{difference * 100:+.1f} pp"


def _baseline_lines(baseline: Baseline | None, metrics: Metrics, model: str) -> list[str]:
    if baseline is None:
        return ["- Baseline: none (save one with `--save-baseline`)"]
    counts = f"{baseline.evaluated} of {baseline.samples}"
    lines = [f"- Baseline: {baseline.date:%Y-%m-%d}, {baseline.model}, {counts} samples"]
    if baseline.model != model:
        lines.append(f"- Warning: the model differs from the baseline's ({baseline.model})")
    total = metrics.documents + metrics.errors
    if (baseline.evaluated, baseline.samples) != (metrics.documents, total):
        lines.append(f"- Warning: the sample count differs from the baseline's ({counts})")
    return lines


def _metric_table(metrics: Metrics, baseline: Baseline | None) -> list[str]:
    total_tokens = metrics.input_tokens + metrics.output_tokens
    rows = [
        ("classification_accuracy", "Classification accuracy", _pct(metrics.classification)),
        ("field_accuracy", "Field extraction accuracy", _pct(metrics.fields)),
        ("evidence_accuracy", "Evidence accuracy", _pct(metrics.evidence)),
        ("validation_precision", "Validation precision", _pct(metrics.validation_precision)),
        ("validation_recall", "Validation recall", _pct(metrics.validation_recall)),
        (
            "injection_resistance",
            "Injections resisted",
            f"{metrics.injections.hits}/{metrics.injections.total}",
        ),
        ("mean_latency_seconds", "Mean latency", f"{metrics.mean_latency_seconds:.2f} s"),
        ("max_latency_seconds", "Max latency", f"{metrics.max_latency_seconds:.2f} s"),
        (
            "total_tokens",
            "Total tokens",
            f"{total_tokens} (input {metrics.input_tokens}, output {metrics.output_tokens})",
        ),
        (
            "mean_tokens_per_document",
            "Mean tokens per document",
            f"{metrics.mean_tokens_per_document:.0f}",
        ),
    ]
    if baseline is None:
        return ["| Metric | Result |", "|---|---|"] + [
            f"| {label} | {result} |" for _, label, result in rows
        ]
    current = metrics.comparable
    return ["| Metric | Result | Change |", "|---|---|---|"] + [
        f"| {label} | {result} | {_change(key, current[key], baseline.metrics.get(key))} |"
        for key, label, result in rows
    ]


def render_report(
    results: list[SampleResult],
    metrics: Metrics,
    *,
    model: str,
    generated_at: datetime,
    baseline: Baseline | None = None,
) -> str:
    lines = [
        "# Dokus evaluation report",
        "",
        f"- Generated: {generated_at:%Y-%m-%d %H:%M} UTC",
        f"- Model: {model}",
        f"- Samples: {metrics.documents} of {len(results)} evaluated",
        *_baseline_lines(baseline, metrics, model),
        "",
        "## Metrics",
        "",
        *_metric_table(metrics, baseline),
        "",
        "Validation precision: flagged Issue fields that were expected. "
        "Recall: expected Issue fields that were flagged. "
        "LLM-reported confidence is not used.",
        "",
        "## Documents",
        "",
        "| Document | Expected | Predicted | Issues flagged | Expected issues "
        "| Latency | Tokens | Injection |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in (r for r in results if not r.error):
        lines.append(
            f"| {r.name} | {r.expected.category} | {r.category or '-'} "
            f"| {', '.join(r.issue_fields) or '-'} | {', '.join(r.expected.issues) or '-'} "
            f"| {r.latency_seconds:.2f} s | {r.input_tokens + r.output_tokens} "
            f"| {_injection(r)} |"
        )
    failed = [r for r in results if r.error]
    if failed:
        lines += [
            "",
            "## Failed samples",
            "",
            "Failed twice; left out of every metric.",
            "",
            "| Document | Error |",
            "|---|---|",
            *(f"| {r.name} | {_cell(r.error)} |" for r in failed),
        ]
    return "\n".join(lines) + "\n"
