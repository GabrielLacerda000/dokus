from typing import Protocol

from pydantic import BaseModel

# Caps on the length of a model response, so abnormal behaviour cannot generate unbounded output.
# The default fits an extraction; classification and summary answers are short.
MAX_OUTPUT_TOKENS = 4096
SHORT_MAX_OUTPUT_TOKENS = 1024


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class LLMResult[T: BaseModel](BaseModel):
    parsed: T
    usage: TokenUsage


class LLMProviderError(Exception):
    """The provider could not produce a result (after any internal transient retries)."""


class LLMProvider(Protocol):
    def generate_structured[T: BaseModel](
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> LLMResult[T]:
        """Run the prompt and return the model output parsed into `schema`, plus token usage.

        A response cut off at ``max_output_tokens`` raises ``LLMProviderError``.
        """
        ...
