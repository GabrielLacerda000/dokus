from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.middleware import RequestContextMiddleware
from app.api.routes import documents, executions, health
from app.core.config import Settings
from app.core.logging import configure_logging
from app.db.session import create_engine, create_session_factory
from app.services.executions import fail_interrupted_executions


def create_app() -> FastAPI:
    settings = Settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.settings = settings
        app.state.llm_provider = None  # built from settings on first run unless injected
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        await fail_interrupted_executions(app.state.session_factory)
        try:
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
