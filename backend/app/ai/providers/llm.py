from typing import Protocol

from pydantic import BaseModel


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
        self, prompt: str, schema: type[T], *, system: str | None = None
    ) -> LLMResult[T]:
        """Run the prompt and return the model output parsed into `schema`, plus token usage."""
        ...
