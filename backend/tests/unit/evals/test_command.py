import json

import pytest

from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProviderError, TokenUsage
from app.ai.schemas import Classification, Summary
from app.evals import __main__ as command

UNKNOWN = Classification(category="unknown")


def _sample(directory, name="aviso", category="unknown"):
    directory.mkdir(exist_ok=True)
    (directory / f"{name}.txt").write_text("Aviso de teste", encoding="utf-8")
    (directory / f"{name}.expected.json").write_text(
        json.dumps({"category": category}), encoding="utf-8"
    )


class _Provider(FakeLLMProvider):
    """Gives every sample the same classification and a summary, however many there are."""

    def generate_structured(self, prompt, schema, **kwargs):
        if schema is Summary and not isinstance(self._responses[0], Exception):
            return FakeLLMProvider([Summary(text="Aviso.")]).generate_structured(prompt, schema)
        return super().generate_structured(prompt, schema, **kwargs)


@pytest.fixture
def evaluate(tmp_path, monkeypatch):
    """Run the command with a fake provider; returns the exit code and the report."""
    samples, reports = tmp_path / "samples", tmp_path / "reports"
    _sample(samples)

    def _run(*flags, response=UNKNOWN, model="model-a"):
        fake = _Provider([response], usage=TokenUsage(input_tokens=100, output_tokens=20))
        monkeypatch.setattr(command, "build_llm_provider", lambda settings: fake)
        monkeypatch.setenv("LLM_MODEL", model)
        for old in reports.glob("*.md"):
            old.unlink()
        code = command.main(
            [
                "--samples-dir",
                str(samples),
                "--output-dir",
                str(reports),
                "--baseline",
                str(tmp_path / "baseline.json"),
                *flags,
            ]
        )
        written = list(reports.glob("*.md"))
        return code, written[0].read_text(encoding="utf-8") if written else ""

    _run.samples, _run.baseline = samples, tmp_path / "baseline.json"
    return _run


def test_a_missing_baseline_is_reported_and_not_created(evaluate):
    code, report = evaluate()

    assert code == 0
    assert "- Baseline: none" in report
    assert not evaluate.baseline.exists()


def test_save_baseline_records_the_metrics_the_model_the_date_and_the_sample_count(evaluate):
    code, _ = evaluate("--save-baseline")

    assert code == 0
    saved = json.loads(evaluate.baseline.read_text(encoding="utf-8"))
    assert saved["model"] == "model-a"
    assert saved["date"]
    assert (saved["evaluated"], saved["samples"]) == (1, 1)
    assert saved["metrics"]["classification_accuracy"] == 1.0
    assert saved["metrics"]["field_accuracy"] is None
    assert saved["metrics"]["total_tokens"] == 120


def test_a_drop_is_shown_against_the_baseline_without_failing_or_replacing_it(evaluate):
    evaluate("--save-baseline")
    saved = evaluate.baseline.read_text(encoding="utf-8")
    _sample(evaluate.samples, category="invoice")

    code, report = evaluate()

    assert code == 0
    assert "| Metric | Result | Change |" in report
    assert "| Classification accuracy | 0.0% (0/1) | -100.0 pp |" in report
    assert "| Field extraction accuracy | n/a (0/0) | n/a |" in report
    assert "| Total tokens | 120 (input 100, output 20) | +0 |" in report
    assert "Warning" not in report
    assert evaluate.baseline.read_text(encoding="utf-8") == saved


def test_a_different_model_or_sample_count_is_warned_about(evaluate):
    evaluate("--save-baseline")
    _sample(evaluate.samples, name="outro")

    _, report = evaluate(model="model-b")

    assert "Warning: the model differs from the baseline's (model-a)" in report
    assert "Warning: the sample count differs from the baseline's (1 of 1)" in report


def test_a_run_with_nothing_evaluated_is_not_saved_as_the_baseline(evaluate):
    code, report = evaluate("--save-baseline", response=LLMProviderError("503"))

    assert code == 1
    assert "0 of 1 evaluated" in report
    assert not evaluate.baseline.exists()


def test_an_unreadable_baseline_stops_the_command_before_the_evaluation(evaluate):
    evaluate.baseline.write_text("not json", encoding="utf-8")

    code, report = evaluate()

    assert code == 1
    assert report == ""
