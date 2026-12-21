"""Event loop factory for uvicorn on Windows.

psycopg's async mode cannot run on the ProactorEventLoop, which uvicorn picks by
default on Windows (and which ignores the event loop policy set in ``app.main``).
Start the API with ``uvicorn app.main:app --loop app.loop:selector_loop_factory``.
"""

import asyncio


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop()
