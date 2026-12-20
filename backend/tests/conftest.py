import json

import httpx
import pytest

from app.main import create_app


@pytest.fixture
def make_client(monkeypatch):
    def _make(log_level: str = "INFO", **routes):
        monkeypatch.setenv("LOG_LEVEL", log_level)
        app = create_app()
        for path, handler in routes.items():
            methods = ["POST"] if path.startswith("post_") else ["GET"]
            app.add_api_route("/" + path.removeprefix("post_"), handler, methods=methods)
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        return httpx.AsyncClient(transport=transport, base_url="http://test")

    return _make


@pytest.fixture
def read_logs(capsys):
    def _read() -> list[dict]:
        out = capsys.readouterr().out
        return [json.loads(line) for line in out.splitlines() if line.strip()]

    return _read
