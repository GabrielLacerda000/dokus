from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_CHARS = 60_000
MAX_CONCURRENT_EXECUTIONS = 4
DAILY_TOKEN_BUDGET = 500_000
# Must cover 4 LLM calls, each tried 3 times at LLM_TIMEOUT_SECONDS with up to 60 s between tries
# (~5 min a call). See docs/adr/0007.
EXECUTION_TIMEOUT_SECONDS = 1200.0
LLM_TIMEOUT_SECONDS = 60.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: str = "INFO"
    database_url: str | None = None
    # Optional PostgreSQL schema pinned through ``search_path`` (used to isolate test runs).
    database_schema: str | None = None
    # A relative value is resolved against ``backend/``, never the working directory.
    storage_dir: Path = Field(Path("storage"), validate_default=True)
    max_upload_bytes: int = MAX_UPLOAD_BYTES
    # Text sent to the LLM (per classification and extraction call); longer documents are refused.
    max_document_chars: int = MAX_DOCUMENT_CHARS
    # Workflow runs in flight at once in this process; the rest wait for a slot.
    max_concurrent_executions: int = MAX_CONCURRENT_EXECUTIONS

    # LLM tokens of the last 24 hours at which new Executions are refused; 0 turns it off.
    daily_token_budget: int = Field(DAILY_TOKEN_BUDGET, ge=0)

    # Wall-clock limit for one workflow run (or resume); the Execution fails when it is exceeded.
    execution_timeout_seconds: float = EXECUTION_TIMEOUT_SECONDS

    llm_provider: str = "gemini"
    llm_api_key: SecretStr | None = None
    llm_model: str = "gemini-3.5-flash-lite"
    # HTTP timeout for a single LLM request (bounds the worker thread it occupies).
    llm_timeout_seconds: float = LLM_TIMEOUT_SECONDS

    @field_validator("storage_dir")
    @classmethod
    def _anchor_storage_dir(cls, value: Path) -> Path:
        return BACKEND_DIR / value  # an absolute value is kept as it is

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str | None) -> str | None:
        if value and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value
