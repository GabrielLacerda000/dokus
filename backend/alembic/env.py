import asyncio

from alembic import context
from app.core.config import Settings
from app.db.base import Base
from app.db.checkpointer import CHECKPOINT_TABLES
from app.db.session import create_engine
from app.models import Document, Execution  # noqa: F401  (register tables on the metadata)

target_metadata = Base.metadata
settings = Settings()


def _include_object(obj, name, type_, reflected, compare_to) -> bool:
    # The LangGraph checkpointer owns and creates its own tables.
    return not (type_ == "table" and name in CHECKPOINT_TABLES)


def _migrate(connection) -> None:
    context.configure(
        connection=connection, target_metadata=target_metadata, include_object=_include_object
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_engine(settings)
    async with engine.connect() as connection:
        await connection.run_sync(_migrate)
        await connection.commit()
    await engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported")
# psycopg's async mode cannot run on Windows' default ProactorEventLoop.
asyncio.run(_run_online(), loop_factory=asyncio.SelectorEventLoop)
