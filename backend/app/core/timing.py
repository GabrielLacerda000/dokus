import time


def elapsed_ms(started: float) -> float:
    """Milliseconds since ``started`` (a ``time.perf_counter()`` value), for log lines."""
    return round((time.perf_counter() - started) * 1000, 1)
