"""Event loop requirement of the API on Windows.

psycopg's async mode cannot run on the ProactorEventLoop, which uvicorn picks on
Windows unless it runs with ``--reload`` or more than one worker. Start the API
with ``uvicorn app.main:app --loop app.loop:selector_loop_factory``.
"""

import asyncio


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop()


def require_selector_loop() -> None:
    """Fail startup with the fix, instead of letting psycopg time out on every connection."""
    proactor = getattr(asyncio, "ProactorEventLoop", None)  # only exists on Windows
    if proactor and isinstance(asyncio.get_running_loop(), proactor):
        raise RuntimeError(
            "psycopg cannot run on the ProactorEventLoop. Start the API with: "
            "uvicorn app.main:app --loop app.loop:selector_loop_factory"
        )
