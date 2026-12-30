"""The rule of the Usage budget: one global, approximate cap on LLM tokens (ADR 0009)."""

from datetime import timedelta
from typing import NamedTuple

WINDOW = timedelta(hours=24)
# Stands for what a pending or running Execution will spend, unknown until it stops.
# About what the longest Document accepted spends: it is read to classify it and to extract it.
RESERVED_TOKENS_PER_EXECUTION = 35_000


class WindowUsage(NamedTuple):
    """Of the Executions created within the window."""

    recorded_tokens: int
    in_progress: int  # pending or running


def is_budget_exhausted(usage: WindowUsage, limit: int) -> bool:
    """A ``limit`` of 0 turns the budget off."""
    reserved = usage.in_progress * RESERVED_TOKENS_PER_EXECUTION
    return limit > 0 and usage.recorded_tokens + reserved >= limit
