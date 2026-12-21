import asyncio
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.middleware import RequestContextMiddleware
from app.api.routes import documents, executions, health
from app.core.config import Settings
from app.core.logging import configure_logging
from app.db.checkpointer import open_checkpointer
from app.db.session import create_engine, create_session_factory
from app.services.executions import error_log_extra, fail_interrupted_executions

logger = logging.getLogger("app.workflow")

if sys.platform == "win32":
    # psycopg's async mode cannot run on Windows' default ProactorEventLoop.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def create_app() -> FastAPI:
    settings = Settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.settings = settings
        app.state.execution_slots = asyncio.Semaphore(settings.max_concurrent_executions)
        app.state.llm_provider = None  # built from settings on first run unless injected
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        try:
            async with open_checkpointer(settings) as checkpointer:
                app.state.checkpointer = checkpointer
                try:
                    await fail_interrupted_executions(app.state.session_factory, checkpointer)
                except Exception as exc:  # housekeeping: it must never block startup
                    logger.error(
                        "startup sweep failed",
                        extra=error_log_extra(exc),
                    )
                yield
        finally:
            await engine.dispose()

    app = FastAPI(title="DocFlow AI", lifespan=lifespan)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(health.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(executions.router, prefix="/api")
    return app


app = create_app()
