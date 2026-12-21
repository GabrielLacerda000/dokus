from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.llm import LLMProvider, LLMProviderError
from app.core.config import Settings


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Create the provider selected by LLM_PROVIDER / LLM_API_KEY / LLM_MODEL."""
    name = settings.llm_provider.lower()
    if name == "gemini":
        if settings.llm_api_key is None or not settings.llm_api_key.get_secret_value():
            raise LLMProviderError("LLM_API_KEY is required for the gemini provider")
        return GeminiProvider(
            model=settings.llm_model,
            api_key=settings.llm_api_key.get_secret_value(),
            timeout_seconds=settings.llm_timeout_seconds,
        )
    raise LLMProviderError(f"Unknown LLM_PROVIDER: {settings.llm_provider!r}")
