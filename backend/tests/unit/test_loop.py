import asyncio

import pytest

from app.main import create_app


async def test_startup_fails_right_away_on_a_loop_psycopg_cannot_use(monkeypatch):
    # Declares the running loop to be a Proactor one, so the test also runs outside Windows.
    running = type(asyncio.get_running_loop())
    monkeypatch.setattr(asyncio, "ProactorEventLoop", running, raising=False)
    app = create_app()

    with pytest.raises(RuntimeError, match="--loop app.loop:selector_loop_factory"):
        async with app.router.lifespan_context(app):
            pass
