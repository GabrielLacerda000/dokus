import pytest

from app.ai.providers.factory import build_llm_provider
from app.ai.providers.llm import LLMProviderError
from app.core.config import Settings


def test_the_suite_cannot_build_the_real_provider():
    """A key in ``backend/.env`` must not reach the tests: they would spend the real quota."""
    with pytest.raises(LLMProviderError, match="LLM_API_KEY"):
        build_llm_provider(Settings(llm_provider="gemini"))
