from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: str = "INFO"

    llm_provider: str = "gemini"
    llm_api_key: SecretStr | None = None
    llm_model: str = "gemini-2.5-flash"
