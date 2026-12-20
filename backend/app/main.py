from fastapi import FastAPI

from app.api.middleware import RequestContextMiddleware
from app.api.routes import health
from app.core.config import Settings
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    settings = Settings()
    configure_logging(settings.log_level)
    app = FastAPI(title="DocFlow AI")
    app.add_middleware(RequestContextMiddleware)
    app.include_router(health.router, prefix="/api")
    return app


app = create_app()
