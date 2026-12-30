"""Fixtures for tests that run the real app against a real local PostgreSQL.

Every test session creates its own uniquely named schema, runs the Alembic migrations inside it
and drops it afterwards. The ``public`` schema and any other schema are never touched.
"""

import asyncio
import os
import sys
import threading
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import psycopg
import pytest
from alembic.config import Config
from psycopg import sql
from sqlalchemy import text

from alembic import command
from app.ai.providers.llm import LLMProviderError
from app.core.config import Settings
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _libpq_url(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


@pytest.fixture(scope="session")
def event_loop_policy():
    # psycopg's async mode cannot run on Windows' default ProactorEventLoop.
    return (
        asyncio.DefaultEventLoopPolicy()
        if sys.platform != "win32"
        else (asyncio.WindowsSelectorEventLoopPolicy())
    )


@pytest.fixture(scope="session")
def db_schema() -> Iterator[str]:
    database_url = Settings().database_url
    if not database_url:
        # Locally the integration tests are optional; in CI a missing database must not turn
        # the check green by silently skipping them.
        if os.environ.get("CI"):
            pytest.fail("DATABASE_URL is not configured, but integration tests are required in CI")
        pytest.skip("DATABASE_URL is not configured")
    schema = f"test_{uuid.uuid4().hex[:12]}"
    previous = {k: os.environ.get(k) for k in ("DATABASE_URL", "DATABASE_SCHEMA")}
    os.environ["DATABASE_URL"] = database_url
    os.environ["DATABASE_SCHEMA"] = schema
    with psycopg.connect(_libpq_url(database_url), autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
        yield schema
    finally:
        with psycopg.connect(_libpq_url(database_url), autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@pytest.fixture
def storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    return tmp_path / "storage"


@pytest.fixture
async def client(db_schema: str, storage_dir: Path) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
        async with app.state.engine.begin() as conn:
            await conn.execute(text("TRUNCATE executions, documents CASCADE"))


@pytest.fixture
def hang_llm(client):
    """Make every LLM call block until the test ends; returns a setter for the run time limit."""
    release = threading.Event()

    class HangingProvider:
        def generate_structured(self, prompt, schema, *, system=None, max_output_tokens=None):
            release.wait(timeout=10)
            raise LLMProviderError("released")

    state = client._transport.app.state

    def _hang(timeout_seconds: float) -> None:
        state.llm_provider = HangingProvider()
        state.settings = state.settings.model_copy(
            update={"execution_timeout_seconds": timeout_seconds}
        )

    yield _hang
    release.set()
