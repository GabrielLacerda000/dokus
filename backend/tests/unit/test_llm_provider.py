from pydantic import BaseModel

from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.llm import LLMProvider, LLMResult, TokenUsage


class Invoice(BaseModel):
    total: float


def test_fake_provider_returns_canned_structured_response_and_usage():
    provider: LLMProvider = FakeLLMProvider(
        responses=[Invoice(total=12.5)],
        usage=TokenUsage(input_tokens=10, output_tokens=4),
    )

    result = provider.generate_structured("extract", Invoice)

    assert result == LLMResult(
        parsed=Invoice(total=12.5),
        usage=TokenUsage(input_tokens=10, output_tokens=4),
    )


# --- Gemini implementation, driven through a stubbed google-genai client ---

from types import SimpleNamespace  # noqa: E402

import httpx  # noqa: E402
import httpx2  # noqa: E402
import pytest  # noqa: E402
from google.genai import errors as genai_errors  # noqa: E402
from google.genai import types as genai_types  # noqa: E402

from app.ai.providers.gemini import GeminiProvider  # noqa: E402
from app.ai.providers.llm import LLMProviderError, LLMTruncatedError  # noqa: E402


class StubGenAIClient:
    """Stands in for google.genai.Client: replays outcomes, records requests."""

    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.requests = []
        self.models = SimpleNamespace(generate_content=self._generate_content)

    def _generate_content(self, *, model, contents, config):
        self.requests.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def gemini_response(parsed, prompt_tokens=7, output_tokens=3, thought_tokens=None):
    return SimpleNamespace(
        parsed=parsed,
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=output_tokens,
            thoughts_token_count=thought_tokens,
        ),
    )


def make_gemini(outcomes, sleeps=None):
    client = StubGenAIClient(outcomes)
    provider = GeminiProvider(
        model="gemini-test",
        client=client,
        sleep=(sleeps.append if sleeps is not None else lambda _s: None),
    )
    return provider, client


def test_gemini_returns_parsed_result_and_usage_and_requests_structured_output():
    provider, client = make_gemini([gemini_response(Invoice(total=3.0))])

    result = provider.generate_structured("read this", Invoice, system="be strict")

    assert result.parsed == Invoice(total=3.0)
    assert result.usage == TokenUsage(input_tokens=7, output_tokens=3)
    request = client.requests[0]
    assert request["model"] == "gemini-test"
    assert request["contents"] == "read this"
    assert request["config"].system_instruction == "be strict"
    assert request["config"].response_mime_type == "application/json"
    assert request["config"].response_schema is Invoice


def test_gemini_counts_thinking_tokens_as_output():
    provider, _ = make_gemini([gemini_response(Invoice(total=1.0), thought_tokens=40)])

    result = provider.generate_structured("p", Invoice)

    assert result.usage == TokenUsage(input_tokens=7, output_tokens=43)


def api_error(cls, code):
    return cls(code, {"error": {"code": code, "message": "boom", "status": "X"}})


@pytest.mark.parametrize(
    "transient",
    [
        api_error(genai_errors.ClientError, 429),
        api_error(genai_errors.ServerError, 503),
        httpx.ReadTimeout("slow"),
        httpx2.ConnectTimeout("handshake"),
        httpx2.ReadTimeout("slow"),
        httpx2.ConnectError("refused"),
        httpx2.RemoteProtocolError("server disconnected"),
        httpx.RemoteProtocolError("server disconnected"),
    ],
)
def test_gemini_retries_transient_failure_then_succeeds(transient):
    sleeps = []
    provider, client = make_gemini([transient, gemini_response(Invoice(total=1.0))], sleeps)

    result = provider.generate_structured("p", Invoice)

    assert result.parsed == Invoice(total=1.0)
    assert len(client.requests) == 2
    assert len(sleeps) == 1


def test_gemini_gives_up_after_two_retries_with_clear_error():
    sleeps = []
    failures = [api_error(genai_errors.ServerError, 500) for _ in range(5)]
    provider, client = make_gemini(failures, sleeps)

    with pytest.raises(LLMProviderError, match="3 attempts"):
        provider.generate_structured("p", Invoice)

    assert len(client.requests) == 3
    assert len(sleeps) == 2


def rate_limited(retry_delay):
    details = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": []}]
    if retry_delay is not None:
        details.append(
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry_delay}
        )
    error = {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED", "details": details}
    return genai_errors.ClientError(429, {"error": error})


@pytest.mark.parametrize(
    ("retry_delay", "waited"),
    [
        ("41s", 41.0),
        ("10.4s", 10.4),
        ("3600s", 60.0),  # capped
        ("0s", 0.5),  # never shorter than the usual backoff
        (None, 0.5),
        ("soon", 0.5),
    ],
)
def test_gemini_waits_as_long_as_a_rate_limit_asks(retry_delay, waited):
    sleeps = []
    outcomes = [rate_limited(retry_delay), gemini_response(Invoice(total=1.0))]
    provider, _ = make_gemini(outcomes, sleeps)

    provider.generate_structured("p", Invoice)

    assert sleeps == [waited]


@pytest.mark.parametrize(("code", "waited"), [(503, [5.0, 15.0]), (500, [0.5, 1.5])])
def test_gemini_backs_off_longer_when_the_model_is_overloaded(code, waited):
    sleeps = []
    failures = [api_error(genai_errors.ServerError, code) for _ in range(3)]
    provider, _ = make_gemini(failures, sleeps)

    with pytest.raises(LLMProviderError):
        provider.generate_structured("p", Invoice)

    assert sleeps == waited


def test_gemini_does_not_retry_non_transient_failure():
    provider, client = make_gemini([api_error(genai_errors.ClientError, 400)])

    with pytest.raises(LLMProviderError):
        provider.generate_structured("p", Invoice)

    assert len(client.requests) == 1


def test_gemini_raises_provider_error_when_output_is_not_parseable():
    provider, _ = make_gemini([gemini_response(None)])

    with pytest.raises(LLMProviderError, match="parse"):
        provider.generate_structured("p", Invoice)


def test_gemini_caps_the_length_of_the_response():
    provider, client = make_gemini([gemini_response(Invoice(total=1.0))] * 2)

    provider.generate_structured("p", Invoice, max_output_tokens=1024)
    provider.generate_structured("p", Invoice)

    assert [r["config"].max_output_tokens for r in client.requests] == [1024, 16_384]


@pytest.mark.parametrize("parsed", [None, Invoice(total=1.0)])
def test_gemini_raises_provider_error_when_the_response_is_truncated(parsed):
    response = gemini_response(parsed)
    response.candidates = [SimpleNamespace(finish_reason=genai_types.FinishReason.MAX_TOKENS)]
    provider, client = make_gemini([response])

    with pytest.raises(LLMTruncatedError, match="truncated"):
        provider.generate_structured("p", Invoice)

    assert len(client.requests) == 1


@pytest.mark.parametrize("truncated", [True, False], ids=["truncated", "not parseable"])
def test_gemini_reports_what_a_discarded_response_spent(truncated):
    response = gemini_response(None, prompt_tokens=1000, output_tokens=90, thought_tokens=10)
    if truncated:
        response.candidates = [SimpleNamespace(finish_reason=genai_types.FinishReason.MAX_TOKENS)]
    provider, _ = make_gemini([response])

    with pytest.raises(LLMProviderError) as raised:
        provider.generate_structured("p", Invoice)

    assert raised.value.usage == TokenUsage(input_tokens=1000, output_tokens=100)


# --- Selection by configuration ---

from app.ai.providers.factory import build_llm_provider  # noqa: E402
from app.core.config import Settings  # noqa: E402


def test_settings_select_gemini_provider_with_model_and_key():
    settings = Settings(
        _env_file=None, llm_provider="gemini", llm_api_key="k", llm_model="gemini-x"
    )

    provider = build_llm_provider(settings)

    assert isinstance(provider, GeminiProvider)


def test_unknown_provider_name_is_a_clear_configuration_error():
    settings = Settings(_env_file=None, llm_provider="nope", llm_api_key="k")

    with pytest.raises(LLMProviderError, match="nope"):
        build_llm_provider(settings)


def test_missing_api_key_is_a_clear_configuration_error():
    settings = Settings(_env_file=None, llm_provider="gemini", llm_api_key=None)

    with pytest.raises(LLMProviderError, match="LLM_API_KEY"):
        build_llm_provider(settings)


def test_gemini_passes_the_request_timeout_to_the_sdk_client_in_milliseconds(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        "app.ai.providers.gemini.genai.Client", lambda **kwargs: captured.update(kwargs)
    )

    GeminiProvider(model="gemini-test", api_key="k", timeout_seconds=2.5)

    assert captured["http_options"].timeout == 2500
