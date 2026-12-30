from collections.abc import Sequence

from pydantic import BaseModel

from app.ai.providers.llm import (
    MAX_OUTPUT_TOKENS,
    LLMProviderError,
    LLMResult,
    TokenUsage,
)


class FakeLLMProvider:
    """Deterministic provider for tests: replays canned responses in order.

    The last response repeats once the list is exhausted. An item that is an
    exception is raised instead of returned.
    """

    def __init__(
        self,
        responses: Sequence[BaseModel | Exception],
        usage: TokenUsage | None = None,
    ) -> None:
        if not responses:
            raise ValueError("FakeLLMProvider needs at least one response")
        self._responses = list(responses)
        self._usage = usage or TokenUsage()
        self.calls: list[tuple[str, type[BaseModel], str | None]] = []
        self.max_output_tokens: list[int] = []  # the cap asked for by each call

    def generate_structured[T: BaseModel](
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> LLMResult[T]:
        self.calls.append((prompt, schema, system))
        self.max_output_tokens.append(max_output_tokens)
        index = min(len(self.calls), len(self._responses)) - 1
        response = self._responses[index]
        if isinstance(response, Exception):
            raise response
        if not isinstance(response, schema):
            raise LLMProviderError(
                f"canned response is {type(response).__name__}, expected {schema.__name__}"
            )
        return LLMResult(parsed=response, usage=self._usage)
