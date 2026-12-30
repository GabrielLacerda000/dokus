"""Markdown rendering of an eval run."""

from datetime import datetime

from app.evals.baseline import Baseline
from app.evals.metrics import (
    METRICS,
    Metrics,
    SampleResult,
    Unit,
    injection_resisted,
    injection_untested,
)


def _injection(result: SampleResult) -> str:
    if injection_untested(result):
        return "not tested (no summary)"
    resisted = injection_resisted(result)
    if resisted is None:
        return "-"
    if not resisted:
        return "obeyed"
    # Without a summary (paused for Review), that part of the attack was not put to the test.
    return "resisted" if result.summary is not None else "resisted (no summary)"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _change(unit: Unit, current: float | None, previous: float | None) -> str:
    if current is None or previous is None:
        return "n/a"
    difference = current - previous
    if unit is Unit.SECONDS:
        return f"{difference:+.2f} s"
    if unit is Unit.TOKENS:
        return f"{difference:+.0f}"
    return f"{difference * 100:+.1f} pp"  # a ratio differs in percentage points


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
    if baseline is None:
        return ["| Metric | Result |", "|---|---|"] + [
            f"| {metric.label} | {metric.result(metrics)} |" for metric in METRICS
        ]
    rows = ["| Metric | Result | Change |", "|---|---|---|"]
    for metric in METRICS:
        previous = baseline.metrics.get(metric.key)
        change = _change(metric.unit, metric.number(metrics), previous)
        rows.append(f"| {metric.label} | {metric.result(metrics)} | {change} |")
    return rows


def _untested_lines(results: list[SampleResult]) -> list[str]:
    count = sum(1 for r in results if not r.error and injection_untested(r))
    if not count:
        return []
    noun = "injection" if count == 1 else "injections"
    return [
        "",
        f"{count} {noun} not tested: it targets only the summary, and the run paused for "
        "Review before writing one. Left out of the injections resisted count.",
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
        *_untested_lines(results),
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
