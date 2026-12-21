"""LangGraph PostgreSQL checkpointer, in the same database as the app.

The checkpointer owns its tables (created idempotently by ``setup()``); Alembic ignores them.
When ``DATABASE_SCHEMA`` is set (isolated test runs) the pool pins the same ``search_path`` as
the SQLAlchemy engine, so the tables are created in and read from that schema.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import Settings

CHECKPOINT_TABLES = frozenset(
    {"checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}
)


@asynccontextmanager
async def open_checkpointer(settings: Settings) -> AsyncIterator[AsyncPostgresSaver]:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured")
    kwargs = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
    if settings.database_schema:
        kwargs["options"] = f"-csearch_path={settings.database_schema}"
    conninfo = settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    async with AsyncConnectionPool(conninfo, kwargs=kwargs, open=False) as pool:
        checkpointer = AsyncPostgresSaver(pool)
        await checkpointer.setup()
        yield checkpointer
