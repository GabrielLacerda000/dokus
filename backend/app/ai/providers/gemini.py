import time
from collections.abc import Callable
from typing import Any

import httpx
import httpx2
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.ai.providers.llm import (
    MAX_OUTPUT_TOKENS,
    LLMProviderError,
    LLMResult,
    LLMTruncatedError,
    TokenUsage,
)

MAX_RETRIES = 2
BACKOFF_SECONDS = (0.5, 1.5)
# A 503 means the model is overloaded, which takes seconds to clear.
OVERLOAD_BACKOFF_SECONDS = (5.0, 15.0)
MAX_RATE_LIMIT_WAIT_SECONDS = 60.0

# google-genai uses httpx2, whose exceptions are not subclasses of the httpx ones.
NETWORK_ERRORS = tuple(
    getattr(library, name)
    for library in (httpx, httpx2)
    for name in ("TimeoutException", "NetworkError", "RemoteProtocolError")
)


def _is_transient(exc: Exception) -> bool:
    if isinstance(exc, (genai_errors.ServerError, *NETWORK_ERRORS)):
        return True
    return isinstance(exc, genai_errors.ClientError) and exc.code == 429


def _requested_delay(exc: Exception) -> float:
    """Seconds a rate limit asks the caller to wait (google.rpc.RetryInfo), else 0."""
    if not (isinstance(exc, genai_errors.ClientError) and exc.code == 429):
        return 0.0
    try:
        for detail in exc.details["error"]["details"]:
            if detail["@type"].endswith("google.rpc.RetryInfo"):
                return float(detail["retryDelay"].removesuffix("s"))
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    return 0.0


def _backoff(exc: Exception, attempt: int) -> float:
    if isinstance(exc, genai_errors.ServerError) and exc.code == 503:
        return OVERLOAD_BACKOFF_SECONDS[attempt]
    return BACKOFF_SECONDS[attempt]


def _is_truncated(response: Any) -> bool:
    candidates = getattr(response, "candidates", None) or []
    return any(c.finish_reason == types.FinishReason.MAX_TOKENS for c in candidates)


class GeminiProvider:
    """LLMProvider backed by the official google-genai SDK (structured JSON output)."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        *,
        client: Any = None,
        timeout_seconds: float | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._model = model
        if client is None:
            http_options = None
            if timeout_seconds is not None:
                http_options = types.HttpOptions(timeout=round(timeout_seconds * 1000))
            client = genai.Client(api_key=api_key, http_options=http_options)
        self._client = client
        self._sleep = sleep

    def generate_structured[T: BaseModel](
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> LLMResult[T]:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            max_output_tokens=max_output_tokens,
        )
        response = self._call_with_retries(prompt, config)
        # Read before the response is judged: a discarded one is billed all the same.
        meta = response.usage_metadata
        # Thinking tokens are billed as output, and the Usage budget counts what is billed.
        usage = TokenUsage(
            input_tokens=getattr(meta, "prompt_token_count", None) or 0,
            output_tokens=(getattr(meta, "candidates_token_count", None) or 0)
            + (getattr(meta, "thoughts_token_count", None) or 0),
        )
        if _is_truncated(response):
            raise LLMTruncatedError(
                f"Gemini response truncated at {max_output_tokens} tokens", usage=usage
            )
        parsed = response.parsed
        if not isinstance(parsed, schema):
            raise LLMProviderError(
                f"Gemini output could not be parsed into {schema.__name__}", usage=usage
            )
        return LLMResult(parsed=parsed, usage=usage)

    def _call_with_retries(self, prompt: str, config: types.GenerateContentConfig) -> Any:
        for attempt in range(MAX_RETRIES + 1):
            try:
                return self._client.models.generate_content(
                    model=self._model, contents=prompt, config=config
                )
            except Exception as exc:
                if isinstance(exc, genai_errors.APIError) and not _is_transient(exc):
                    raise LLMProviderError(f"Gemini request failed: {exc}") from exc
                if not _is_transient(exc):
                    raise
                if attempt == MAX_RETRIES:
                    raise LLMProviderError(
                        f"Gemini request failed after {MAX_RETRIES + 1} attempts: {exc}"
                    ) from exc
                asked = min(_requested_delay(exc), MAX_RATE_LIMIT_WAIT_SECONDS)
                self._sleep(max(_backoff(exc, attempt), asked))
        raise AssertionError("unreachable")
